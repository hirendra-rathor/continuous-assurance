"""Exercise retained file evidence indexing and bounded graph lookup.

Synthetic graph declarations isolate locator, evidence-use, and paging behavior.
Compiler and real-policy qualification belongs to graph-access integration tests.
"""

from copy import deepcopy
from dataclasses import replace

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import EvidenceFileSelection, GraphAccessError, GraphQuery, GraphSelection
from continuous_assurance.graph_access.cache import QueryCache, QueryEvaluation
from continuous_assurance.graph_access.file_evidence import FileEvidenceIndex
from continuous_assurance.graph_access.file_evidence_query import validate_file_evidence
from continuous_assurance.graph_access.index import GraphIndex
from continuous_assurance.graph_access.result_graph import core_connection
from continuous_assurance.source_models import FileSelection
from tests.component.graph_access.context_support import A, B, E, F, P, LOCATION, ROOT, SNAPSHOT, access_fixture


SOURCE = FileSelection("repo:source", "src/Current ü.py")


def indexed(change=None):
    snapshot = access_fixture()._snapshot
    graph = snapshot.graph
    reference = next(n for n in graph["nodes"] if n["id"] == E)
    reference["content"] = {"title": "Implementation", "source": "local-files",
                            **SOURCE.binding(), "lines": {"start": 2, "end": 4}}
    graph["structural_edges"] = [
        {"source": n["id"], "target": E, "predicate": "grounded-by", "origin": LOCATION}
        for n in graph["nodes"] if n["node_kind"] == "aspect"]
    graph["nodes"].extend([
        {"id": SOURCE.repository, "node_kind": "repository", "content": {"title": "Source", "url": "https://example.test/source"}, "location": LOCATION},
        {"id": "model:system", "node_kind": "modeled-system", "content": {"repositories": [SOURCE.repository]}, "location": LOCATION},
    ])
    next(n for n in graph["nodes"] if n["id"] == P)["content"] = {"system": "model:system"}
    graph["structural_edges"].extend([
        {"source": P, "target": "model:system", "predicate": "models", "origin": LOCATION},
        {"source": SOURCE.repository, "target": "model:system", "predicate": "provides-source-for", "origin": LOCATION},
    ])
    if change:
        change(graph, reference)
    index = GraphIndex(snapshot)
    return FileEvidenceIndex(index, tooling_root=ROOT), snapshot, index


def test_local_locator_retains_separate_aspect_and_claim_uses():
    index, snapshot, _ = indexed()
    uses = list(index.candidates([SOURCE]))
    assert len(uses) == 7
    assert {use.consumer_kind for use in uses} == {"aspect", "relationship-claim"}
    for use in uses:
        assert use.locator.problem is None and use.pointer == "/evidence/0"
        assert use.locator.references[0]["content"]["lines"] == {"start": 2, "end": 4}
        support = use.connections[0]
        if use.consumer_kind == "aspect":
            assert support["edge"] in snapshot.graph["structural_edges"]
            assert support["edge"]["source"] == use.consumer["id"]
        else:
            assert support["claim"] is use.consumer


def test_file_bindings_preserve_repository_case_and_unicode_and_ignore_ordinary_links():
    def change(graph, reference):
        graph["content_references"] = [{"source": A, "target": E, "pointer": "/content/source", "location": LOCATION}]
    index, _, _ = indexed(change)
    assert len(list(index.candidates([SOURCE, SOURCE]))) == 7
    for source in (FileSelection("repo:other", SOURCE.path), FileSelection(SOURCE.repository, "src/current ü.py"),
                   FileSelection(SOURCE.repository, "src/Current u\u0308.py")):
        assert list(index.candidates([source])) == []


def test_uri_references_are_unsupported_including_full_commit_github_urls():
    for uri in ("https://example.test/source", "https://github.com/org/repo/blob/" + "a" * 40 + "/src/Current%20ü.py"):
        def change(graph, reference):
            reference["content"] = {"title": "Remote evidence", "uri": uri, "revision": "a" * 40}
        index, _, _ = indexed(change)
        uses = list(index.candidates([SOURCE]))
        assert len(uses) == 7
        assert all(use.locator.problem == "unsupported-locator" for use in uses)
        assert all(use.locator.repository is None and use.locator.path is None for use in uses)


def test_missing_ambiguous_and_wrong_kind_references_remain_candidates():
    for change, problem in (
        (lambda g, r: g["nodes"].remove(r), "missing-reference"),
        (lambda g, r: g["nodes"].append(deepcopy(r)), "ambiguous-reference"),
        (lambda g, r: r.update(node_kind="repository"), "invalid-reference"),
    ):
        index, _, _ = indexed(change)
        assert {use.locator.problem for use in index.candidates([SOURCE])} == {problem}


def test_malformed_local_locator_keeps_usable_axes_without_resolving_aliases():
    for path in ("../source.py", "/source.py", "src//source.py", "src\\source.py", "C:/source.py"):
        index, _, _ = indexed(lambda g, r: r["content"].update(path=path))
        use = next(index.candidates([SOURCE]))
        assert use.locator.problem == "invalid-locator"
        assert use.locator.repository == SOURCE.repository and use.locator.path is None
        assert not use.locator.could_match(FileSelection("repo:other", SOURCE.path))


def test_index_does_not_choose_duplicate_consumers_or_synthesize_missing_supports():
    def change(graph, reference):
        graph["nodes"].append(deepcopy(next(n for n in graph["nodes"] if n["id"] == A)))
        graph["claims"].append(deepcopy(graph["claims"][0]))
        graph["structural_edges"] = []
    index, _, _ = indexed(change)
    uses = list(index.candidates([SOURCE]))
    assert all(use.ambiguous for use in uses if use.consumer["id"] == A)
    assert sum(use.ambiguous for use in uses) == 4
    assert all(not use.connections for use in uses if use.consumer_kind == "aspect")


def test_index_order_does_not_depend_on_compiler_record_order():
    index, _, _ = indexed()
    reordered, _, _ = indexed(lambda g, r: (g["nodes"].reverse(), g["claims"].reverse(), g["structural_edges"].reverse()))
    assert list(index.candidates([SOURCE])) == list(reordered.candidates([SOURCE]))


def queried(change=None):
    access = access_fixture()
    access._file_evidence, access._snapshot, access._index = indexed(change)
    access._results = QueryCache()
    return access


def request(**options):
    return GraphQuery(SNAPSHOT, "file-evidence", **{
        "source_files": (EvidenceFileSelection(SOURCE.repository, SOURCE.path),), **options})


def collect(access, query):
    records = []
    while True:
        result = access.query(query)
        assert validate_payload(ROOT, "graph-result", result.to_payload()) == []
        validate_file_evidence(result.records, result.source_files, connection=core_connection,
                               reference=lambda node: (node["id"], node["content"]))
        records.extend(result.records)
        if not result.next_cursor:
            return records, result
        query = replace(query, cursor=result.next_cursor)


def test_lookup_retains_requests_support_and_page_local_endpoints():
    access, query = queried(), request(limit=1)
    records, last = collect(access, query)
    assert len(records) == last.total_records == 7 and last.complete
    assert last.source_files == (SOURCE.binding(),)
    assert all(r["revision_status"] == "not-requested" for r in records)
    for record in records:
        assert record["source_file"] == record["locator"] == SOURCE.binding()
        assert record["source_reference"]["id"] == E
    first = access.query(query)
    assert set(first.nodes) == {A, E, F}
    assert first.next_cursor


def test_multiple_files_ranges_and_requested_revisions_do_not_filter_evidence():
    def change(graph, reference):
        second = deepcopy(reference)
        second["id"] = E + "/later"
        second["content"]["lines"] = {"start": 20, "end": 40}
        graph["nodes"].append(second)
        aspect = next(n for n in graph["nodes"] if n["id"] == A)
        aspect["evidence"].append(second["id"])
        graph["structural_edges"].append({"source": A, "target": second["id"], "predicate": "grounded-by", "origin": LOCATION})
    access = queried(change)
    files = tuple(EvidenceFileSelection(SOURCE.repository, SOURCE.path, revision) for revision in ("a" * 40, "b" * 64))
    records, last = collect(access, request(source_files=files, limit=3))
    assert len(records) == 16 and last.complete
    assert {r["revision_status"] for r in records} == {"unverified"}
    assert {r["source_file"]["revision"] for r in records} == {"a" * 40, "b" * 64}
    assert any(r["evidence_index"] == 1 and r["evidence_pointer"] == "/evidence/1" for r in records)
    empty = access.query(request(source_files=(replace(files[0], path="deleted.py"),)))
    assert empty.records == () and empty.complete and empty.total_records == 0
    assert empty.source_files[0]["path"] == "deleted.py"


@pytest.mark.parametrize("change,problem", [
    (lambda g, r: r["content"].update(path="../escape.py"), "invalid-locator"),
    (lambda g, r: r["content"].update(lines={"start": 4, "end": 2}), "invalid-locator"),
    (lambda g, r: g["nodes"].remove(r), "missing-reference"),
    (lambda g, r: g["nodes"].append(deepcopy(r)), "ambiguous-reference"),
    (lambda g, r: r.update(node_kind="repository"), "invalid-reference"),
    (lambda g, r: g["nodes"].append(deepcopy(next(n for n in g["nodes"] if n["id"] == A))), "ambiguous-consumer"),
    (lambda g, r: g["claims"].append(deepcopy(g["claims"][0])), "ambiguous-consumer"),
    (lambda g, r: g["structural_edges"].pop(0), "missing-support"),
    (lambda g, r: g["structural_edges"].append(deepcopy(g["structural_edges"][0])), "ambiguous-support"),
    (lambda g, r: g["structural_edges"][0].update(origin={**LOCATION, "path": "other.md"}), "inconsistent-support"),
])
def test_uncertain_evidence_is_disclosed_without_certifying_empty_results(change, problem):
    result = queried(change).query(request())
    assert not result.complete and result.total_records is None and not result.truncated
    findings = [d for d in result.diagnostics if d["code"] == "corpus.graph-file-evidence-incomplete"]
    assert findings and any(problem in d["message"] for d in findings)
    assert all(d["pointer"].startswith("/evidence/") and d["subject"] for d in findings)


def test_unsupported_uri_stays_incomplete_and_known_unrelated_uses_are_excluded():
    def unsupported(graph, reference):
        reference["content"] = {"title": "Remote", "uri": "https://github.com/o/r/blob/" + "a" * 40 + "/src/x.py", "revision": "a" * 40}
    result = queried(unsupported).query(request())
    assert not result.records and not result.complete
    assert {d["code"] for d in result.diagnostics} == {"corpus.graph-file-evidence-unsupported"}
    def unrelated(graph, reference):
        reference["content"]["path"] = "unrelated.py"
        graph["nodes"].append(deepcopy(reference))
    result = queried(unrelated).query(request())
    assert not result.records and result.complete and not result.diagnostics
    def scoped(graph, reference):
        unsupported(graph, reference)
        next(n for n in graph["nodes"] if n["id"] == B)["evidence"] = []
        graph["claims"] = []
    result = queried(scoped).query(request(selection=GraphSelection(aspect=B)))
    assert result.complete and not result.records and not result.diagnostics


def test_unavailable_and_unknown_participation_prevent_complete_lookup():
    access = queried()
    access._index.availability["model:unavailable"] = {"perspective": "model:unavailable", "available": False, "diagnostics": []}
    result = access.query(request())
    assert result.unavailable_perspectives == ("model:unavailable",) and not result.complete
    access = queried(lambda g, r: next(n for n in g["nodes"] if n["id"] == A).update(owner="model:unknown"))
    result = access.query(request(selection=GraphSelection(perspective=P)))
    assert not result.complete and result.diagnostics


def test_work_bound_survives_final_page_and_charges_rejected_scope_candidates():
    access = queried()
    records, last = collect(access, request(max_work=5, limit=1))
    assert len(records) == 2 and last.truncated and not last.complete and last.total_records is None
    assert last.limit_reasons == ("max-work",)
    result = access.query(request(max_work=1, selection=GraphSelection(aspect=B)))
    assert not result.records and result.truncated


def mixed_evidence(graph, reference, unknown_count):
    """Place unresolved uses before the exact binding in consumer identity order."""
    template = deepcopy(next(n for n in graph["nodes"] if n["id"] == A))
    facet = deepcopy(next(n for n in graph["nodes"] if n["id"] == F))
    facet["id"] = "perspective:p:kind/early"
    graph["nodes"].append(facet)
    unknown = deepcopy(reference)
    unknown.update(id=E + "/uri", content={"title": "Remote", "uri": "https://example.test/source"})
    graph["nodes"].append(unknown)
    for position in range(unknown_count):
        identity = f"perspective:p:kind/early:unknown-{position:04}"
        graph["nodes"].append({**deepcopy(template), "id": identity, "owner": facet["id"],
                               "evidence": [unknown["id"]]})
        graph["structural_edges"].append({"source": identity, "target": unknown["id"],
                                           "predicate": "grounded-by", "origin": LOCATION})


def test_exact_bindings_precede_unresolved_uses_within_the_work_budget():
    access = queried(lambda g, r: mixed_evidence(g, r, 30))
    result = access.query(request(max_work=2))
    assert len(result.records) == 1 and result.records[0]["consumer_id"] == A
    assert result.truncated and result.limit_reasons == ("max-work",)
    assert not result.complete and not result.diagnostics
    assert not access.query(request(max_work=1)).records  # One match needs two units.


def test_diagnostic_samples_and_omission_counts_survive_paging_and_cache_eviction():
    access = queried(lambda g, r: mixed_evidence(g, r, 30))
    query = request(limit=1)
    first = access.query(query)
    assert len(first.diagnostics) == 21 and not first.complete and not first.truncated
    located = [d for d in first.diagnostics if d.get("subject")]
    assert len(located) == 20 and all(d["pointer"] == "/evidence/0" for d in located)
    assert any(d["message"].startswith("10 additional inspected evidence uses") for d in first.diagnostics)
    access._results = QueryCache(max_entries=0)
    records, last = collect(access, query)
    assert len(records) == 7 and last.diagnostics == first.diagnostics
    assert not last.complete and last.total_records is None
    bounded = access.query(replace(query, max_work=39))  # 14 match units, then 25 unresolved uses.
    assert bounded.truncated and len(bounded.diagnostics) == 21
    assert any(d["message"].startswith("5 additional inspected evidence uses") for d in bounded.diagnostics)


def test_file_match_owned_containers_participate_in_cache_eviction():
    record = queried().query(request(limit=1)).records[0]
    evaluation = QueryEvaluation((record,), (), (), (), (), False)
    small = QueryCache(max_weight=4)
    small.put("file", evaluation)
    assert small.get("file") is None
    fitting = QueryCache(max_weight=5)
    fitting.put("file", evaluation)
    assert fitting.get("file") is evaluation


def test_omission_counts_keep_independent_problem_codes():
    def change(graph, reference):
        mixed_evidence(graph, reference, 50)
        for node in graph["nodes"]:
            if node["id"].startswith("perspective:p:kind/early:unknown-") and int(node["id"].rsplit("-", 1)[1]) >= 30:
                node["evidence"] = ["model:missing-reference"]
    result = queried(change).query(request())
    summaries = {d["code"]: d["message"] for d in result.diagnostics if not d.get("subject")}
    assert len(result.diagnostics) == 22 and not result.complete
    assert summaries["corpus.graph-file-evidence-unsupported"].startswith("10 additional")
    assert summaries["corpus.graph-file-evidence-incomplete"].startswith("20 additional")


def test_cache_eviction_replay_and_mutation_preserve_snapshot_results():
    access, query = queried(), request(limit=1)
    first = access.query(query)
    following = replace(query, cursor=first.next_cursor)
    expected = access.query(following).to_payload()
    first.source_files[0].clear()
    first.records[0]["source_reference"]["content"].clear()
    first.records[0]["support"].clear()
    access._results = QueryCache(max_entries=0)
    assert access.query(following).to_payload() == expected
    for change in ({"source_files": (EvidenceFileSelection(SOURCE.repository, SOURCE.path, "a" * 40),)},
                   {"source_files": (EvidenceFileSelection(SOURCE.repository, "other.py"),)},
                   {"selection": GraphSelection(aspect=A)}, {"max_work": 20}):
        with pytest.raises(GraphAccessError) as failure:
            access.query(replace(following, **change))
        assert failure.value.code == "invalid-cursor"


@pytest.mark.parametrize("options", [
    {"source_files": None}, {"source_files": ()}, {"source_files": (SOURCE,)},
    {"source_files": (EvidenceFileSelection(SOURCE.repository, "../x"),)},
    {"source_files": (EvidenceFileSelection(SOURCE.repository, "x", "main"),)},
    {"source_files": (EvidenceFileSelection(SOURCE.repository, "x"),) * 2},
    {"source_files": tuple(EvidenceFileSelection(SOURCE.repository, str(n)) for n in range(201))},
    {"identity": A}, {"direction": "outgoing"}, {"categories": ("structural",)}, {"predicates": ()},
    {"operation": "select"},
])
def test_invalid_requests_fail_before_discovery(options):
    with pytest.raises(GraphAccessError) as failure:
        queried().query(replace(request(), **options))
    assert failure.value.code == "invalid-query"


@pytest.mark.parametrize("repository,code", [(A, "invalid-selection"), ("repo:unknown", "identity-not-found")])
def test_requested_repository_must_be_an_available_modeled_repository(repository, code):
    with pytest.raises(GraphAccessError) as failure:
        queried().query(request(source_files=(EvidenceFileSelection(repository, SOURCE.path),)))
    assert failure.value.code == code and failure.value.argument == "/source_files/0/repository"


@pytest.mark.parametrize("hazard", ["unavailable", "ambiguous", "claim-collision"])
def test_requested_repository_rejects_unavailable_or_conflicting_declarations(hazard):
    def change(graph, reference):
        if hazard == "ambiguous":
            graph["nodes"].append(deepcopy(next(n for n in graph["nodes"] if n["id"] == SOURCE.repository)))
        elif hazard == "claim-collision":
            graph["claims"].append({**graph["claims"][0], "id": SOURCE.repository})
    access = queried(change)
    if hazard == "unavailable":
        access._snapshot.availability[0]["available"] = False
        access._index = GraphIndex(access._snapshot)
    with pytest.raises(GraphAccessError) as failure:
        access.query(request())
    assert failure.value.code == "scope-unavailable" and failure.value.argument == "/source_files/0/repository"


@pytest.mark.parametrize("field,value,message", [("path", "../escape", "repository-relative path"),
                                               ("revision", "main", "Git commit ID")])
def test_invalid_locator_diagnostics_identify_the_request_field(field, value, message):
    source = replace(request().source_files[0], **{field: value})
    with pytest.raises(GraphAccessError, match=message) as failure:
        queried().query(request(source_files=(source,)))
    assert failure.value.argument == f"/source_files/0/{field}"


def test_same_path_in_two_repositories_matches_each_requested_binding_separately():
    other = EvidenceFileSelection("repo:second", SOURCE.path)
    def change(graph, reference):
        graph["nodes"].append({"id": other.repository, "node_kind": "repository", "content": {}, "location": LOCATION})
        next(n for n in graph["nodes"] if n["id"] == "model:system")["content"]["repositories"].append(other.repository)
        second = deepcopy(reference)
        second["id"] = E + "/second"
        second["content"]["repository"] = other.repository
        graph["nodes"].append(second)
        next(n for n in graph["nodes"] if n["id"] == A)["evidence"].append(second["id"])
        graph["structural_edges"].extend([
            {"source": other.repository, "target": "model:system", "predicate": "provides-source-for", "origin": LOCATION},
            {"source": A, "target": second["id"], "predicate": "grounded-by", "origin": LOCATION},
        ])
    access = queried(change)
    assert len(access.query(request()).records) == 7
    records, last = collect(access, request(source_files=(*request().source_files, other), limit=2))
    assert len(records) == 8 and last.complete
    assert sum(r["source_file"]["repository"] == other.repository for r in records) == 1


def test_claim_match_validation_checks_original_evidence_position():
    result = queried().query(request())
    record = next(r for r in result.records if r["consumer_kind"] == "relationship-claim")
    record.update(evidence_index=10, evidence_pointer="/evidence/10")
    with pytest.raises(ValueError, match="original evidence-list position"):
        validate_file_evidence([record], result.source_files, connection=core_connection,
                               reference=lambda node: (node["id"], node["content"]))


def test_inconsistent_cached_file_support_reports_invalid_snapshot(monkeypatch):
    access, query = queried(), request()
    evaluation, _ = access._execute(query, {})
    evaluation.records[0]["evidence_pointer"] = "/evidence/99"
    monkeypatch.setattr(access._results, "get", lambda key: evaluation)
    with pytest.raises(GraphAccessError, match="inconsistent support") as failure:
        access.query(query)
    assert failure.value.code == "invalid-snapshot"


@pytest.mark.parametrize("field,value", [("consumer_id", B), ("evidence_pointer", "/evidence/10"),
                                         ("locator", {"repository": SOURCE.repository, "path": "other.py"})])
def test_page_validation_rejects_inconsistent_match_support(field, value):
    result = queried().query(request())
    result.records[0][field] = value
    with pytest.raises(ValueError):
        validate_file_evidence(result.records, result.source_files, connection=core_connection,
                               reference=lambda node: (node["id"], node["content"]))
