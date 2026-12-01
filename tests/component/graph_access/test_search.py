"""Exercise graph search across field scope, metadata, excerpts, counts, and budgets.

Synthetic qualified-content substitutes isolate scanning from compilation and
policy qualification; public requests and real snapshots are tested in integration.
"""

from types import SimpleNamespace

import pytest

from continuous_assurance.graph_access import GraphQuery, GraphSelection
from continuous_assurance.graph_access.content import CapturedContent
from continuous_assurance.graph_access.cache import QueryEvaluation
from continuous_assurance.graph_access.index import GraphIndex
from continuous_assurance.graph_access.search import search, match_record, validate_search_fields
from continuous_assurance.graph_access.traversal import QueryWork
from continuous_assurance.source_markdown.positions import SourceCoordinates
from continuous_assurance.source_markdown.normalization import parse_document
from continuous_assurance.source_models import CapturedFile, FileSelection


def capture(text=None, *, fields=(), unrelated=0):
    text = text or "# Admission\r\n\r\n## Rules\r\nA queued batch needs admission; the worker starts after approval.\r\n"
    source = FileSelection("repo:corpus", "facet.md")
    captured = CapturedFile(source, text.encode())
    document = parse_document(captured)
    coordinates = SourceCoordinates(text)
    def location(start, end):
        return {**source.binding(), "span": {"start": coordinates.position(start), "end": coordinates.position(end)}}
    facet = {"id": "demo:facet", "node_kind": "facet", "owner": "demo:perspective", "facet_kind": "area:unit",
             "content": {"title": "Ticket"}, "heading": {"text": "Admission"}, "location": location(0, 11)}
    aspect = {"id": "demo:aspect", "node_kind": "aspect", "owner": facet["id"], "aspect_kind": "area:unit:rules",
              "content": {name: {"_location": {**source.binding(), "span": next(
                  fact["span"] for fact in document["facts"] if fact["kind"] == "heading" and fact["text"] == name)}}
                  for name in fields},
              "heading": {"text": "Rules"}, "location": location(text.index("## Rules"), text.index("## Rules") + 8)}
    perspective = {"id": "demo:perspective", "node_kind": "perspective", "content": {
        "title": "Workflow", "system": "demo:system", "semantic_area": "area:example"}, "location": location(0, 11)}
    snapshot = SimpleNamespace(graph={"nodes": [perspective, facet, aspect], "claims": [],
        "structural_edges": [], "registries": [], "content_references": []}, inputs={},
        availability=[{"perspective": perspective["id"], "available": True, "diagnostics": []}],
        content=(captured,), documents=[document],
        content_locations={facet["id"]: location(0, len(text)), aspect["id"]: location(text.index("## Rules"), len(text))})
    snapshot.graph["nodes"].extend({"id": f"unowned:{i}", "node_kind": "repository"} for i in range(unrelated))
    return GraphIndex(snapshot), CapturedContent(snapshot, nodes=snapshot.graph["nodes"]), text


def run(index, content, phrase, *, selection=None, budget=100, excerpt_limit=400, search_fields=None):
    selection = selection or {}
    work = QueryWork(budget, index)
    descriptors = search(index, content, GraphQuery("snapshot", "search", text=phrase, search_fields=search_fields), selection, work)
    return [match_record(record, index, content, selection, excerpt_limit) for record in descriptors], work


@pytest.mark.parametrize("phrase,identity,field,excerpt", [
    ("ticket", "demo:facet", "title", "Ticket"),
    ("admission", "demo:facet", "heading", "Admission"),
    ("queued batch", "demo:aspect", "markdown", "queued batch needs admission; the worker starts after approval.\r\n"),
    ("workflow", "demo:perspective", "title", "Workflow"),
])
def test_fields_use_first_match_and_preserve_source(phrase, identity, field, excerpt):
    index, content, _ = capture()
    records, work = run(index, content, phrase)
    record = next(record for record in records if record["identity"] == identity)
    assert record["field"] == field and record["excerpt"] == excerpt
    assert record["facet_id"] == ("demo:facet" if identity != "demo:perspective" else None)
    if field == "markdown":
        original, start, end = content.markdown_extent(identity)
        assert original[start + record["excerpt_offset"]:start + record["excerpt_offset"] + len(excerpt)] == excerpt
    else:
        assert record["excerpt_offset"] == 0
    assert record["excerpt_complete"] == (field != "markdown")
    assert record["perspectives"] == ["demo:perspective"]
    assert record["location"]["path"] == "facet.md"
    assert not work.reasons
    assert [record["identity"] for record in records] == sorted({record["identity"] for record in records})


def test_excerpts_can_be_shorter_than_the_phrase_and_fields_are_not_joined():
    index, content, _ = capture()
    records, _ = run(index, content, "queued batch", excerpt_limit=3)
    assert {record["identity"] for record in records} == {"demo:facet", "demo:aspect"}
    assert all(record["excerpt"] == "que" and not record["excerpt_complete"] for record in records)
    assert run(index, content, "ticket admission")[0] == []
    assert run(index, content, "unmodeled question")[0] == []


def test_selection_and_work_count_rejected_candidates_before_text_chunks():
    index, content, _ = capture()
    records, work = run(index, content, "ticket", selection={"node_kind": "facet"}, budget=1)
    assert records == [] and work.used == 1 and work.reasons == {"max-work"}
    records, work = run(index, content, "ticket", selection={"node_kind": "facet"}, budget=3)
    assert [record["identity"] for record in records] == ["demo:facet"]
    assert work.used == 3 and work.reasons == {"max-work"}
    records, work = run(index, content, "ticket", selection={"node_kind": "facet"}, budget=4)
    assert len(records) == 1 and work.used == 4 and not work.reasons
    records, work = run(index, content, "ticket", selection={"aspect_kind": "area:unit:rules"})
    assert records == [] and work.scopes == {"demo:perspective"} and not work.reasons


def test_concrete_search_budget_ignores_unrelated_nodes_but_charges_text():
    index, content, _ = capture(unrelated=100)
    options = {"selection": {"facet": "demo:facet"}, "search_fields": ("title",)}
    records, work = run(index, content, "ticket", budget=3, **options)
    assert [record["identity"] for record in records] == ["demo:facet"]
    assert work.used == 3 and not work.reasons and not work.diagnostics
    records, work = run(index, content, "ticket", budget=2, **options)
    assert records == [] and work.reasons == {"max-work"}


def test_selected_participations_exclude_unavailable_and_unrelated_scopes():
    index, content, _ = capture()
    node = "demo:perspective"
    index.axes[node] = [
        {"perspective": {"p1"}, "system": {"s1"}, "area": {"a1"}},
        {"perspective": {"p2"}, "system": {"s2"}, "area": {"a2"}},
        {"perspective": {"p3"}, "system": {"s1"}, "area": {"a1"}},
    ]
    index.available = {"p1", "p2"}
    assert index.matching_perspectives(node, {"system": "s1", "area": "a1"}) == ("p1",)
    assert not index.matching_perspectives(node, {"system": "s1", "area": "a2"})
    record = match_record({"identity": node, "field": "title", "offset": 0}, index, content, {"system": "s1"}, 400)
    assert record["perspectives"] == ["p1"]


def test_unavailable_and_unclassifiable_nodes_remain_explicit():
    index, content, _ = capture()
    index.available.clear()
    index.visible.clear()
    records, work = run(index, content, "ticket")
    assert records == [] and work.unavailable == {"demo:perspective"}
    index, content, _ = capture()
    index.owners["demo:facet"].clear()
    index.visible.remove("demo:facet")
    records, work = run(index, content, "ticket")
    assert records == []
    assert work.diagnostics["demo:facet"][0]["code"] == "corpus.graph-scope-unavailable"


def test_reading_and_search_reuse_prepared_ranges_without_rescanning(monkeypatch):
    index, content, text = capture()
    def forbidden(*args, **kwargs):
        raise AssertionError("Query execution must reuse prepared text ranges")
    monkeypatch.setattr("continuous_assurance.graph_access.content.SourceCoordinates", forbidden)
    monkeypatch.setattr(content, "_source_index", forbidden)
    assert run(index, content, "queued batch")[0]
    page, _ = content.markdown("demo:facet", 0, 1000)
    assert page["text"] == text


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
def test_named_fields_keep_nested_raw_body_and_exclude_siblings(ending, monkeypatch):
    body = "\nA Café deadline.\n#### detail\nNested timeout.\n```markdown\n### quoted-code\n```\n> ### quoted-heading\n\n"
    text = ("# Admission\n\n## Rules\n### failures\n" + body +
            "  ### qualifications\nVerification absent.\n### Evidence\nEvidence-only phrase.\n## Next\nOther Aspect.\n").replace("\n", ending)
    index, content, _ = capture(text, fields=("failures", "qualifications"))
    extent, start, end = content.field_extent("demo:aspect", "failures")
    assert extent[start:end] == body.replace("\n", ending)
    def forbidden(*args, **kwargs):
        raise AssertionError("Field search must use prepared ranges without reparsing or rescanning")
    monkeypatch.setattr("continuous_assurance.graph_access.content.SourceCoordinates", forbidden)
    monkeypatch.setattr("continuous_assurance.source_markdown.parser.MarkdownIt.parse", forbidden)
    options = {"selection": {"aspect_kind": "area:unit:rules"}, "search_fields": ({"content_field": "failures"},)}
    for phrase in ("cafe\u0301 deadline", "nested timeout", "quoted-code", "quoted-heading"):
        records, work = run(index, content, phrase, **options)
        assert len(records) == 1 and not work.reasons
        assert records[0]["field"] == "content" and records[0]["content_field"] == "failures"
        assert records[0]["excerpt"] in extent[start:end]
        offset = records[0]["excerpt_offset"]
        assert extent[start + offset:start + offset + len(records[0]["excerpt"])] == records[0]["excerpt"]
        if phrase == "cafe\u0301 deadline":
            assert offset == len(ending) + 2
    for phrase in ("failures", "Verification", "Evidence-only", "Other Aspect"):
        assert not run(index, content, phrase, **options)[0]
    options["search_fields"] = ({"content_field": "optional-absent"},)
    assert run(index, content, "deadline", **options)[0] == []
    assert content.markdown("demo:aspect", 0, 10000)[0]["text"].endswith("Other Aspect." + ending)


def test_explicit_field_order_and_work_bounds():
    index, content, _ = capture()
    records, _ = run(index, content, "Admission", search_fields=("markdown", "heading"))
    assert next(r for r in records if r["identity"] == "demo:facet")["field"] == "markdown"
    assert run(index, content, "queued batch", search_fields=("heading",))[0] == []
    records, work = run(index, content, "Ticket", search_fields=("title",), budget=3)
    assert len(records) == 1 and work.used == 3 and work.reasons == {"max-work"}


def test_declared_field_requires_a_retained_heading():
    from continuous_assurance.graph_access import GraphAccessError
    index, content, _ = capture()
    source = next(iter(content.documents))
    location = {**source.binding(), "span": {"start": {"line": 4, "column": 1}, "end": {"line": 4, "column": 2}}}
    with pytest.raises(GraphAccessError, match="declared field") as failure:
        content._prepare_fields(source, [("demo:aspect", "failures", location)], SourceCoordinates(content.documents[source]["text"]))
    assert failure.value.code == "invalid-snapshot"


@pytest.mark.parametrize("section", ["scalar", {}, {"_location": None}])
def test_field_collection_rejects_unusable_retained_sections(section):
    from continuous_assurance.graph_access import GraphAccessError

    snapshot = SimpleNamespace(content=(), documents=(), content_locations={})
    node = {"id": "demo:aspect", "node_kind": "aspect", "content": {"failures": section}}
    with pytest.raises(GraphAccessError, match="Retained Aspect field metadata") as failure:
        CapturedContent(snapshot, nodes=(node,))
    assert failure.value.code == "invalid-snapshot"


@pytest.mark.parametrize("ending", ["", "\n", "\r\n"])
def test_empty_field_at_eof_and_absent_optional_field(ending):
    index, content, _ = capture("# Admission\n## Rules\n### failures" + ending, fields=("failures",))
    text, start, end = content.field_extent("demo:aspect", "failures")
    assert start == end == len(text)
    query = GraphQuery("snapshot", "search", text="failure", search_fields=({"content_field": "optional"},),
                       selection=GraphSelection(aspect_kind="area:unit:rules"))
    validate_search_fields(query, {"area:unit:rules": [{"name": "optional"}]})
    assert not run(index, content, "failure", search_fields=query.search_fields)[0]


def test_present_field_without_captured_text_is_not_an_empty_match():
    from continuous_assurance.graph_access import GraphAccessError
    _, content, _ = capture()
    content.field_locations["demo:aspect", "failures"] = None
    with pytest.raises(GraphAccessError) as failure:
        content.field_extent("demo:aspect", "failures")
    assert failure.value.code == "content-unavailable"


@pytest.mark.parametrize("phrase,selection,nodes,facets", [
    ("queued batch", {}, 2, 1),
    ("queued batch", {"node_kind": "aspect"}, 1, 1),
    ("workflow", {}, 1, 0),
    ("absent phrase", {}, 0, 0),
])
def test_search_counts_distinct_facets_across_matching_node_kinds(phrase, selection, nodes, facets):
    index, content, _ = capture()
    work = QueryWork(100, index)
    records = search(index, content, GraphQuery("snapshot", "search", text=phrase), selection, work)
    evaluation = QueryEvaluation.capture(records, work, search=True)
    assert len(evaluation.records) == nodes and evaluation.total_facets == facets
    assert not evaluation.incomplete


@pytest.mark.parametrize("cause", ["max-work", "unavailable", "unclassified"])
def test_incomplete_search_never_publishes_a_facet_total(cause):
    index, content, _ = capture()
    if cause == "unavailable":
        index.available.clear()
        index.visible.clear()
    elif cause == "unclassified":
        index.owners["demo:facet"].clear()
        index.visible.remove("demo:facet")
    work = QueryWork(1 if cause == "max-work" else 100, index)
    records = search(index, content, GraphQuery("snapshot", "search", text="Ticket"), {}, work)
    evaluation = QueryEvaluation.capture(records, work, search=True)
    assert evaluation.incomplete and evaluation.total_facets is None
