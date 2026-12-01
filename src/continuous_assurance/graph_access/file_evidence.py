"""Derived file locators and authored evidence uses in one retained snapshot.

Only explicit local-files references supply file bindings. No URI interpretation,
filesystem lookup, or source-revision inference participates in this index.
"""

from collections import defaultdict
from dataclasses import dataclass
from heapq import merge
from itertools import chain

from ..contract_validation.schemas import schema_validator
from ..diagnostics import canonical_json


@dataclass(frozen=True)
class EvidenceLocator:
    references: tuple
    repository: str | None
    path: str | None
    problem: str | None
    alternatives: frozenset = frozenset()

    def could_match(self, source):
        if self.alternatives:
            return any(binding in self.alternatives for binding in (
                (None, None), (source.repository, None), (None, source.path),
                (source.repository, source.path)))
        return ((self.repository is None or self.repository == source.repository)
                and (self.path is None or self.path == source.path))


@dataclass(frozen=True)
class EvidenceUse:
    consumer: dict
    consumer_kind: str
    evidence: str
    position: int
    locator: EvidenceLocator
    connections: tuple
    ambiguous: bool

    @property
    def pointer(self):
        return f"/evidence/{self.position}"


class FileEvidenceIndex:
    """Retain original declarations and supports; never manufacture graph edges."""

    def __init__(self, index, *, tooling_root):
        local = schema_validator(tooling_root, "corpus-context", definition="local_source_reference")
        path = schema_validator(tooling_root, "corpus-common", definition="relativePath")
        repository = schema_validator(tooling_root, "corpus-common", definition="qualifiedId")
        declarations = index.declarations
        grounded = defaultdict(list)
        for record in index.connections:
            if record["category"] == "structural" and record["edge"]["predicate"] == "grounded-by":
                edge = record["edge"]
                grounded[edge["source"], edge["target"]].append(record)

        def locate(identity):
            refs = declarations.get(identity, ())
            if not refs:
                return EvidenceLocator((), None, None, "missing-reference")
            if len(refs) != 1 or identity in index.claims:
                alternatives = []
                for node in refs:
                    content = node["content"]
                    if node["node_kind"] != "source-reference" or content.get("source") != "local-files":
                        alternatives.append((None, None))
                    else:
                        repo, name = content.get("repository"), content.get("path")
                        alternatives.append((repo if repository.is_valid(repo) else None,
                                             name if path.is_valid(name) else None))
                return EvidenceLocator(refs, None, None, "ambiguous-reference", frozenset(alternatives))
            node = refs[0]
            if node["node_kind"] != "source-reference":
                return EvidenceLocator(refs, None, None, "invalid-reference")
            content = node["content"]
            if content.get("source") != "local-files":
                return EvidenceLocator(refs, None, None, "unsupported-locator")
            # Known axes can exclude unrelated files even when another locator
            # field is unusable. Paths remain case- and Unicode-sensitive.
            repo = content.get("repository")
            repo = repo if repository.is_valid(repo) else None
            name = content.get("path")
            name = name if path.is_valid(name) else None
            lines = content.get("lines", {})
            valid = local.is_valid({"id": identity, **content})
            if valid and lines:
                valid = lines["start"] <= lines["end"]
            return EvidenceLocator(refs, repo, name, None if valid else "invalid-locator")

        locators, uses = {}, []
        consumers = [(n, "aspect") for values in declarations.values() for n in values if n["node_kind"] == "aspect"]
        consumers.extend((c, "relationship-claim") for values in index.claims.values() for c in values)
        consumers.sort(key=lambda pair: (pair[1], pair[0]["id"], canonical_json(pair[0])))
        for consumer, kind in consumers:
            identity = consumer["id"]
            ambiguous = (identity in index.ambiguous or
                         (identity in index.claims and (kind == "aspect" or
                          len(index.claims[identity]) != 1 or identity in declarations)))
            for position, evidence in enumerate(consumer.get("evidence", ())):
                if evidence not in locators:
                    locators[evidence] = locate(evidence)
                supports = (tuple(grounded[identity, evidence]) if kind == "aspect" else
                            ({"category": "relationship-claim", "claim": consumer},))
                uses.append(EvidenceUse(consumer, kind, evidence, position, locators[evidence], supports, ambiguous))
        self.uses = tuple(uses)
        by_file, uncertain = defaultdict(list), []
        for ordinal, use in enumerate(self.uses):
            locator = use.locator
            if locator.repository is None or locator.path is None:
                uncertain.append(ordinal)
            else:
                by_file[locator.repository, locator.path].append(ordinal)
        self.by_file = {key: tuple(values) for key, values in by_file.items()}
        self.uncertain = tuple(uncertain)

    def candidates(self, sources):
        """Yield exact bindings before unresolved candidates, each in stable order.

        The query charges each candidate, including uncertain candidates later
        rejected by known locator axes or model scope.
        """
        bindings = sorted({(source.repository, source.path) for source in sources})
        streams = [self.by_file.get(binding, ()) for binding in bindings]
        for ordinal in chain(merge(*streams), self.uncertain):
            yield self.uses[ordinal]
