"""Bounded file-to-evidence lookup over derived snapshot indices."""

from collections import Counter

from ..diagnostics import diagnostic
from .index import endpoints
from .models import GraphAccessError


def validate_source_files(index, sources):
    for position, source in enumerate(sources):
        try:
            if source.repository in index.claims:
                raise GraphAccessError("scope-unavailable", "The source Repository identity has conflicting declarations.")
            node = index.require_node(source.repository)
            if node["node_kind"] != "repository":
                raise GraphAccessError("invalid-selection", "A source file requires a modeled Repository identity.")
        except GraphAccessError as exc:
            exc.argument = f"/source_files/{position}/repository"
            raise


def _selected(index, use, selection):
    identities = ([use.consumer["id"]] if use.consumer_kind == "aspect" else
                  [use.consumer["source"], use.consumer["target"]])
    # A known mismatch can be excluded. Unknown participation remains relevant
    # because it cannot establish that the evidence use is outside the scope.
    return any(not index.owners.get(identity) or identity in index.ambiguous or
               index.matches(identity, selection, available_only=False) for identity in identities)


class _EvidenceProblems:
    """Keep located examples and omission counts without retaining every failure."""

    limit = 20

    def __init__(self, work):
        self.work, self.retained, self.omitted = work, set(), Counter()

    def add(self, use, problem):
        code = ("corpus.graph-file-evidence-unsupported" if problem == "unsupported-locator" else
                "corpus.graph-file-evidence-incomplete")
        key = (use.consumer_kind, use.consumer["id"], use.position, problem)
        if key in self.retained:
            return
        if len(self.retained) >= self.limit:
            self.omitted[code] += 1
            return
        self.retained.add(key)
        self.work.diagnostics[key] = [diagnostic(
            code, f"Source Reference {use.evidence} cannot establish this file evidence use: {problem}.",
            subject=use.consumer["id"], location=use.consumer["location"], pointer=use.pointer)]

    def finish(self):
        for code, count in self.omitted.items():
            self.work.diagnostics["file-evidence-omitted", code] = [diagnostic(
                code, f"{count} additional inspected evidence uses reported {code}; "
                f"their diagnostics were omitted after retaining {self.limit} located examples. "
                "Narrow the file or consumer selection to investigate them.")]


def file_evidence(evidence_index, index, sources, selection, work):
    problems = _EvidenceProblems(work)
    scopes = index.selected_scopes(selection)
    work.scopes.update(scopes & index.available)
    work.unavailable.update(scopes - index.available)
    requests = {}
    for source in sources:
        requests.setdefault((source.repository, source.path), []).append(source)
    result = []
    for use in evidence_index.candidates(sources):
        if not work.spend():
            break
        locator = use.locator
        selected_files = requests.get((locator.repository, locator.path))
        if selected_files is None:
            selected_files = [source for source in sources if locator.could_match(source)]
        if not selected_files or not _selected(index, use, selection):
            continue
        if use.ambiguous:
            problems.add(use, "ambiguous-consumer")
            continue
        if locator.problem is not None:
            problems.add(use, locator.problem)
            continue
        if len(use.connections) != 1:
            problems.add(use, "missing-support" if not use.connections else "ambiguous-support")
            continue
        support = use.connections[0]
        if use.consumer_kind == "aspect" and support["edge"]["origin"] != use.consumer["location"]:
            problems.add(use, "inconsistent-support")
            continue
        admitted = [work.admit(identity) for identity in {*endpoints(support), use.evidence}]
        if not all(admitted):
            continue
        for source in selected_files:
            # Each output is charged as well as each inspected use, so a request
            # naming several revisions of one path cannot multiply an unbounded
            # result under a single candidate charge.
            if not work.spend():
                problems.finish()
                return result
            result.append({
                "category": "file-evidence", "source_file": source.to_payload(),
                "locator": {"repository": locator.repository, "path": locator.path},
                "revision_status": "unverified" if source.revision is not None else "not-requested",
                "source_reference": locator.references[0],
                "consumer_kind": use.consumer_kind, "consumer_id": use.consumer["id"],
                "evidence_index": use.position, "evidence_pointer": use.pointer,
                "support": support,
            })
    problems.finish()
    return result


def validate_file_evidence(records, source_files, *, connection, reference):
    """Fail fast on match/support agreement after representation shape checks.

    Accessors account for core and MCP representations without resolving another
    graph identity. This validates the returned evidence, not a source revision.
    """
    for record in records:
        source = record["source_file"]
        ref_id, content = reference(record["source_reference"])
        locator = record["locator"]
        position, consumer = record["evidence_index"], record["consumer_id"]
        if (source not in source_files or locator != {key: source[key] for key in ("repository", "path")}
                or content.get("source") != "local-files"
                or locator != {key: content.get(key) for key in ("repository", "path")}
                or record["evidence_pointer"] != f"/evidence/{position}"
                or record["revision_status"] != ("unverified" if "revision" in source else "not-requested")):
            raise ValueError("A file match must agree with its requested file and original local evidence.")
        support = record["support"]
        value = connection(support)
        if record["consumer_kind"] == "aspect":
            if (support["category"] != "structural" or value["predicate"] != "grounded-by"
                    or (value["source"], value["target"]) != (consumer, ref_id)):
                raise ValueError("An Aspect file match requires its original grounded-by edge.")
        elif (support["category"] != "relationship-claim" or value["id"] != consumer
              or position >= len(value["evidence"]) or value["evidence"][position] != ref_id):
            raise ValueError("A claim file match must identify its original evidence-list position.")
