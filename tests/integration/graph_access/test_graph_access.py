"""Graph Access integration over real compiler snapshots and real area policies.

These tests qualify the public query/exchange boundary, scope isolation, and
captured explanations and cache retirement. Synthetic topology and bounded query cases live in tests/unit/graph_access and
tests/component/graph_access.
"""

from base64 import b64decode
from dataclasses import replace
from copy import deepcopy
from types import SimpleNamespace
from weakref import ref
import gc
import json
from continuous_assurance.graph_access.index import GraphIndex

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_markdown.positions import SourceText
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.source_models import FileSelection
from continuous_assurance.graph_access import (
    GraphAccess, GraphAccessError, GraphQuery, GraphSelection,
)
from tests.integration.corpus_cli.validation_support import filesystem_inputs, local_model

ARCHITECTURE = "perspective:architecture"
DOMAIN = "perspective:domain"
DECISION = ARCHITECTURE + ":decision/queue-capacity"
SUBSYSTEM = ARCHITECTURE + ":subsystem/queue"
CHOICE = DECISION + ":choice"
ALLOCATION = SUBSYSTEM + ":responsibility-allocation"


@pytest.fixture
def captured_access(validation_inputs):
    result = build_corpus(validation_inputs.selection, tooling_root=validation_inputs.tooling)
    assert result.validation_result["outcome"] == "pass"
    snapshot = result.snapshot
    return snapshot, GraphAccess(snapshot, tooling_root=validation_inputs.tooling)


def ask(access, operation, **kwargs):
    return access.query(GraphQuery(access.snapshot_id, operation, **kwargs))


def test_content_caches_live_only_as_long_as_the_retained_access(captured_access, repository):
    snapshot, _ = captured_access
    enabled = gc.isenabled()
    gc.disable()
    try:
        access = GraphAccess(snapshot, tooling_root=repository)
        first = ask(access, "content", identity=CHOICE)
        location = snapshot.content_locations[CHOICE]
        source = FileSelection(location["repository"], location["path"])
        retained = (ref(access._content), ref(access._content._source_index(source)[0]))
        in_flight = access
        del access
        assert all(reference() is not None for reference in retained)
        assert ask(in_flight, "content", identity=CHOICE) == first
        del in_flight
        assert all(reference() is None for reference in retained)
    finally:
        if enabled:
            gc.enable()


def test_local_source_references_remain_inspectable_from_captured_evidence(filesystem_inputs, repository):
    inputs, context = local_model(filesystem_inputs)
    built = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert built.validation_result["outcome"] == "pass"
    access = GraphAccess(built.snapshot, tooling_root=inputs.tooling)
    result = valid_result(repository, ask(access, "context", identities=(CHOICE, ALLOCATION),
                                         include_provenance=True, max_response_bytes=1048576))
    assert result.complete and result.evidence
    references = {r["id"]: {k: v for k, v in r.items() if k != "id"}
                  for r in context["source_reference"]}
    for identity, evidence in result.evidence.items():
        assert evidence["content"] == references[identity]
        assert evidence == ask(access, "lookup", identity=identity).records[0]["node"]
        assert evidence["location"]["path"] == "model/source-references.yaml"


def test_full_knowledge_context_reuses_retained_definitions_and_syntax(captured_access, monkeypatch):
    from continuous_assurance.source_markdown.parser import MarkdownIt

    snapshot, access = captured_access
    def forbidden(*args, **kwargs):
        raise AssertionError("Interpretation must reuse retained definitions and syntax")
    monkeypatch.setattr(MarkdownIt, "parse", forbidden)
    monkeypatch.setattr(MarkdownIt, "parseInline", forbidden)
    result = ask(access, "select", detail="full", limit=200, selection=GraphSelection(node_kind="aspect"))
    context = access.knowledge_context(result)
    assert context and set(context) == {r["node"]["id"] for r in result.records}
    for record in result.records:
        node = record["node"]
        assert set(context[node["id"]]) == set(node["content"])
        for name, metadata in context[node["id"]].items():
            assert metadata["type"] == node["content"][name]["_type"]
    assert access.knowledge_context(ask(access, "select", selection=GraphSelection(node_kind="aspect"))) == {}


def valid_result(repository, result):
    assert validate_payload(repository, "graph-result", result.to_payload()) == []
    return result


def test_file_evidence_uses_retained_local_references_without_source_io(filesystem_inputs, repository, monkeypatch):
    from pathlib import Path
    from continuous_assurance.graph_access import EvidenceFileSelection
    from continuous_assurance.graph_access.file_evidence_query import validate_file_evidence
    from continuous_assurance.graph_access.result_graph import core_connection

    inputs, context = local_model(filesystem_inputs)
    built = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert built.validation_result["outcome"] == "pass"
    access = GraphAccess(built.snapshot, tooling_root=inputs.tooling)
    source = EvidenceFileSelection(context["repository"][0]["id"], "src/Current ü.py", "a" * 40)
    assert not (inputs.corpus / source.path).exists()
    query = GraphQuery(access.snapshot_id, "file-evidence", source_files=(source,), limit=1)
    first = valid_result(repository, access.query(query))
    assert first.next_cursor and first.records
    expected = []
    graph = built.snapshot.graph
    for node in graph["nodes"]:
        if node["node_kind"] == "aspect":
            expected.extend(("aspect", node["id"], n, ref) for n, ref in enumerate(node["evidence"]))
    for claim in graph["claims"]:
        expected.extend(("relationship-claim", claim["id"], n, ref) for n, ref in enumerate(claim["evidence"]))

    def forbidden(*args, **kwargs):
        raise AssertionError("File evidence lookup must use only the retained snapshot")
    monkeypatch.setattr(Path, "open", forbidden)
    records, result = [], first
    while True:
        valid_result(repository, result)
        validate_file_evidence(result.records, result.source_files, connection=core_connection,
                               reference=lambda node: (node["id"], node["content"]))
        records.extend(result.records)
        if not result.next_cursor:
            break
        result = access.query(replace(query, cursor=result.next_cursor))
    assert result.complete and result.total_records == len(expected)
    assert sorted((r["consumer_kind"], r["consumer_id"], r["evidence_index"], r["source_reference"]["id"])
                  for r in records) == sorted(expected)
    assert all(r["revision_status"] == "unverified" for r in records)
    assert all(r["source_reference"]["content"]["lines"] == {"start": 2, "end": 4} for r in records)
    assert any(r["consumer_kind"] == "relationship-claim" for r in records)
    for record in records:
        support = record["support"]
        original = graph["claims"] if support["category"] == "relationship-claim" else graph["structural_edges"]
        assert core_connection(support) in original
    absent = access.query(replace(query, source_files=(replace(source, path="deleted/other.py"),)))
    assert absent.complete and not absent.records and absent.source_files == ({"repository": source.repository,
        "path": "deleted/other.py", "revision": source.revision},)


def test_context_preserves_captured_values_and_deduplicates_requested_support(captured_access, repository):
    snapshot, access = captured_access
    request = GraphQuery(snapshot.id, "context", identities=(CHOICE, ALLOCATION),
                         include_provenance=True, max_response_bytes=1048576)
    result = valid_result(repository, access.query(request))
    assert result.complete and result.requested_identities == (CHOICE, ALLOCATION)
    expected = {}
    for identity in request.identities:
        incident = ask(access, "connections", identity=identity, direction="both",
                       categories=("relationship-claim", "content-reference"), limit=200)
        assert incident.complete
        expected.update((json.dumps(record, sort_keys=True), record) for record in incident.records)
    assert {json.dumps(record, sort_keys=True) for record in result.records} == set(expected)
    for identity, node in result.nodes.items():
        if "content" in node:
            assert node == ask(access, "lookup", identity=identity).records[0]["node"]
            assert result.provenance[identity] == node["location"]
    assert result.evidence and result.predicates
    for identity, evidence in result.evidence.items():
        assert evidence == ask(access, "lookup", identity=identity).records[0]["node"]
    for identity, definition in result.predicates.items():
        assert definition == ask(access, "registry", registry_category="predicate", registry_id=identity).records[0]["definition"]
    assert set(access.knowledge_context(result)) == {
        identity for identity, node in result.nodes.items() if node["node_kind"] == "aspect"}
    paged = replace(request, limit=1)
    records, cursor = [], None
    while True:
        page = valid_result(repository, access.query(replace(paged, cursor=cursor)))
        records.extend(page.records)
        assert all(identity in page.nodes for identity in request.identities)
        cursor = page.next_cursor
        if cursor is None:
            assert page.complete
            break
    assert tuple(records) == result.records


def test_graph_pages_include_detached_endpoints_and_owners(captured_access, repository):
    snapshot, access = captured_access
    captured = {node["id"]: node for node in snapshot.graph["nodes"]}
    claim = snapshot.graph["claims"][0]
    requests = [
        GraphQuery(snapshot.id, "lookup", identity=claim["id"]),
        GraphQuery(snapshot.id, "connections", identity=claim["source"], limit=1),
        GraphQuery(snapshot.id, "paths", identity=claim["target"], target=claim["source"], direction="incoming", limit=1),
        GraphQuery(snapshot.id, "summaries", identity=DECISION, categories=("relationship-claim",), support_limit=1),
        GraphQuery(snapshot.id, "dependencies", identity=ARCHITECTURE),
    ]
    for request in requests:
        result = valid_result(repository, access.query(request))
        assert result.records and result.nodes
        for identity, node in result.nodes.items():
            original = captured[identity]
            expected = original.get("heading", {}).get("text") or original["content"].get("title") or identity
            assert node["label"] == expected
            assert node["location"] == original["location"]
            assert "content" not in node and "evidence" not in node
            if node["node_kind"] == "aspect":
                assert result.nodes[node["owner"]]["node_kind"] == "facet"
        result.nodes.clear()
        assert access.query(request).nodes
    for operation, options in (("select", {}), ("registry", {}),
                               ("lookup", {"identity": CHOICE}), ("markdown", {"identity": CHOICE})):
        assert valid_result(repository, ask(access, operation, **options)).nodes == {}


def test_registry_retrieval_filtering_pages_and_rejections(captured_access, repository, monkeypatch):
    snapshot, access = captured_access
    request = GraphQuery(snapshot.id, "registry", limit=2)
    records, cursor = [], None
    while True:
        result = valid_result(repository, access.query(replace(request, cursor=cursor)))
        assert result.offset == len(records)
        assert result.to_payload()["returned_count"] == len(result.records)
        assert result.total_records == len(snapshot.graph["registries"])
        records.extend(result.records)
        cursor = result.next_cursor
        if cursor is None:
            assert result.complete
            break
    keys = [(r["definition"]["category"], r["definition"]["id"]) for r in records]
    assert keys == sorted(set(keys))
    assert len(keys) == len(snapshot.graph["registries"])
    for record in records:
        definition = record["definition"]
        focused = ask(access, "registry", registry_category=definition["category"], registry_id=definition["id"])
        assert focused.records == (record,)
        assert focused.complete and focused.perspectives == ()
    area = GraphSelection(area="area:architecture")
    selected = ask(access, "registry", selection=area)
    assert selected.records and all(r["definition"]["area"] == area.area for r in selected.records)
    assert not ask(access, "registry", selection=area, registry_category="node-kind").records
    cutoff = ask(access, "registry", max_work=3, limit=1)
    assert cutoff.total_records is None
    assert cutoff.truncated and cutoff.limit_reasons == ("max-work",) and cutoff.next_cursor
    pages = list(cutoff.records)
    while cutoff.next_cursor:
        cutoff = ask(access, "registry", max_work=3, limit=1, cursor=cutoff.next_cursor)
        assert cutoff.total_records is None
        pages.extend(cutoff.records)
    assert len(pages) == 3 and not cutoff.complete and cutoff.truncated
    for change, code in [
        ({"registry_category": "predicate", "registry_id": "missing"}, "identity-not-found"),
        ({"registry_category": "node-kind", "registry_id": "contains"}, "invalid-selection"),
        ({"registry_category": "predicate", "registry_id": "contains", "selection": area}, "invalid-selection"),
        ({"selection": GraphSelection(area="area:missing")}, "invalid-selection"),
        ({"selection": GraphSelection(perspective=ARCHITECTURE)}, "invalid-query"),
        ({"registry_id": "contains"}, "invalid-query"),
        ({"detail": "full"}, "invalid-query"),
        ({"identity": CHOICE}, "invalid-query"),
        ({"predicates": ("contains",)}, "invalid-query"),
    ]:
        with pytest.raises(GraphAccessError) as error:
            ask(access, "registry", **change)
        assert error.value.code == code
    # An area's captured definitions remain queryable without instance visibility.
    monkeypatch.setattr(access._index, "validate_selection", lambda *_: pytest.fail("registry used corpus selection"))
    assert ask(access, "registry", selection=area).records == selected.records


def test_definition_context_uses_capture_and_bound_continuation(captured_access, repository, validation_inputs, monkeypatch):
    snapshot, access = captured_access
    request = GraphQuery(snapshot.id, "registry", registry_category="facet-kind",
                         registry_id="architecture:decision", detail="full", markdown_limit=31)
    first = valid_result(repository, access.query(request))
    definition = first.records[0]["definition"]
    expected = access._content.excerpt(definition["context_location"])
    assert "## Decisions" in expected and "architecture:decision:choice" in expected
    for change in ({"registry_id": "architecture:subsystem"}, {"detail": "summary"},
                   {"markdown_limit": 32}, {"selection": GraphSelection(area="area:architecture")}):
        with pytest.raises(GraphAccessError) as error:
            access.query(replace(request, cursor=first.next_cursor, **change))
        assert error.value.code == "invalid-cursor"
    from continuous_assurance.source_markdown import parser
    monkeypatch.setattr(parser.MarkdownIt, "parse", lambda *_: pytest.fail("definition read reparsed source"))
    # The disposable tooling copy can change after capture without changing pages.
    source = validation_inputs.selection.area_root / definition["location"]["path"]
    source.write_text("Changed after capture\n")
    chunks, page = [], first
    while True:
        context = page.records[0]["context"]
        assert context["offset"] == sum(map(len, chunks))
        assert context["total_characters"] == len(expected)
        chunks.append(context["text"])
        if not page.next_cursor:
            break
        page = valid_result(repository, access.query(replace(request, cursor=page.next_cursor)))
    assert "".join(chunks) == expected and page.complete
    first.records[0]["definition"]["boundary"] = "Caller mutation"
    assert access.query(request).records[0]["definition"]["boundary"] != "Caller mutation"
    assert "context" not in access.query(replace(request, detail="summary")).records[0]
    for operation in ("content", "document"):
        with pytest.raises(GraphAccessError) as error:
            ask(access, operation, source=FileSelection(definition["location"]["repository"], definition["location"]["path"]),
                selection=GraphSelection(perspective=ARCHITECTURE))
        assert error.value.code == "scope-unavailable"
    # Missing retained context is different from an unknown definition.
    retained = access._registry.by_key["facet-kind", "architecture:decision"][0]
    del retained["context_location"]
    with pytest.raises(GraphAccessError) as error:
        access.query(request)
    assert error.value.code == "content-unavailable"


def test_search_uses_one_capture_with_deterministic_bounded_continuation(captured_access, repository, monkeypatch):
    from continuous_assurance.graph_access.pagination import encode_cursor

    snapshot, access = captured_access
    request = GraphQuery(snapshot.id, "search", text=" QUEUE ", limit=1, excerpt_limit=12)
    def forbidden(*args, **kwargs):
        raise AssertionError("Search must not read, parse, or prepare live sources")
    from continuous_assurance.corpus_snapshots import build as builder
    from continuous_assurance.source_markdown import parser
    monkeypatch.setattr(builder, "load_sources", forbidden)
    monkeypatch.setattr(parser.MarkdownIt, "parse", forbidden)
    monkeypatch.setattr("continuous_assurance.graph_access.content.SourceCoordinates", forbidden)
    first = valid_result(repository, access.query(request))
    assert first.records and first.next_cursor and not first.truncated
    records, page = [], first
    while True:
        assert page.offset == len(records)
        assert page.total_records == first.total_records
        assert page.total_facets == first.total_facets
        assert page.to_payload()["returned_count"] == len(page.records)
        records.extend(page.records)
        if page.next_cursor is None:
            break
        # Replaying after cache eviction must preserve the same bounded result.
        access._results = type(access._results)(max_entries=0)
        page = valid_result(repository, access.query(replace(request, cursor=page.next_cursor)))
    identities = [record["identity"] for record in records]
    assert identities == sorted(set(identities)) and page.complete
    assert first.total_records == len(records)
    assert first.total_facets == len({record["facet_id"] for record in records if record["facet_id"] is not None})
    assert 0 < first.total_facets < first.total_records
    assert all(0 < len(record["excerpt"]) <= 12 for record in records)
    for record in records:
        if record["field"] == "markdown":
            reading = ask(access, "markdown", identity=record["identity"])
            assert record["excerpt"] in reading.records[0]["text"]
    assert records == list(access.query(replace(request, limit=200)).records)
    first.records[0]["location"].clear()
    assert access.query(request).records[0]["location"]
    for change in ({"text": "queue"}, {"excerpt_limit": 13}, {"limit": 2}, {"max_work": 5000},
                   {"selection": GraphSelection(node_kind="aspect")}, {"search_fields": ("markdown",)}):
        with pytest.raises(GraphAccessError) as failure:
            access.query(replace(request, cursor=first.next_cursor, **change))
        assert failure.value.code == "invalid-cursor"
    cutoff = valid_result(repository, access.query(replace(request, max_work=1)))
    assert cutoff.truncated and cutoff.limit_reasons == ("max-work",) and not cutoff.next_cursor
    bounded = replace(request, max_work=12)
    bounded_page = valid_result(repository, access.query(bounded))
    assert bounded_page.truncated and bounded_page.next_cursor
    bounded_records = []
    while True:
        bounded_records.extend(bounded_page.records)
        assert bounded_page.truncated and not bounded_page.complete
        assert bounded_page.total_records is None and bounded_page.total_facets is None
        assert bounded_page.limit_reasons == ("max-work",)
        if bounded_page.next_cursor is None:
            break
        access._results = type(access._results)(max_entries=0)
        bounded_page = valid_result(repository, access.query(replace(bounded, cursor=bounded_page.next_cursor)))
    assert bounded_records == list(access.query(replace(bounded, limit=200)).records)
    assert len(bounded_records) < len(records)
    empty = valid_result(repository, access.query(replace(request, text="absent lexical phrase")))
    assert not empty.records and empty.complete
    assert empty.total_records == empty.total_facets == 0
    for changes, code in [
        ({"text": "\t "}, "invalid-query"), ({"text": "x" * 513}, "invalid-query"),
        ({"text": "\ud800"}, "invalid-query"), ({"excerpt_limit": True}, "invalid-query"),
        ({"excerpt_limit": 1.0}, "invalid-query"), ({"identity": CHOICE}, "invalid-query"),
        ({"detail": "full"}, "invalid-query"), ({"predicates": ("depends-on",)}, "invalid-query"),
        ({"selection": GraphSelection(node_kind="unknown")}, "invalid-selection"),
        ({"selection": GraphSelection(perspective="perspective:missing")}, "identity-not-found"),
        ({"snapshot_id": "11111111-1111-4111-8111-111111111111"}, "snapshot-mismatch"),
        ({"cursor": "not-a-cursor"}, "invalid-cursor"),
        ({"cursor": encode_cursor(request.to_payload(), len(records))}, "invalid-cursor"),
    ]:
        with pytest.raises(GraphAccessError) as failure:
            access.query(replace(request, **changes))
        assert failure.value.code == code


def test_search_reuses_descriptors_across_excerpt_sizes_but_binds_cursors(captured_access, repository, monkeypatch):
    snapshot, access = captured_access
    request = GraphQuery(snapshot.id, "search", text="queue", excerpt_limit=1, limit=1)
    first = valid_result(repository, access.query(request))
    assert first.next_cursor

    def forbidden(*args, **kwargs):
        raise AssertionError("Changing excerpt size must reuse the retained search descriptors")

    monkeypatch.setattr(access, "_execute", forbidden)
    larger_request = replace(request, excerpt_limit=12)
    larger = valid_result(repository, access.query(larger_request))
    assert larger.records[0]["identity"] == first.records[0]["identity"]
    assert larger.total_records == first.total_records and larger.total_facets == first.total_facets
    assert larger.records[0]["excerpt_offset"] == first.records[0]["excerpt_offset"]
    assert larger.records[0]["excerpt"].startswith(first.records[0]["excerpt"])
    assert len(larger.records[0]["excerpt"]) > len(first.records[0]["excerpt"])
    assert larger.next_cursor != first.next_cursor
    assert access.query(replace(larger_request, cursor=larger.next_cursor)).records
    with pytest.raises(GraphAccessError) as failure:
        access.query(replace(larger_request, cursor=first.next_cursor))
    assert failure.value.code == "invalid-cursor"


def test_search_fields_resolve_declared_names_and_preserve_scope(captured_access, repository):
    snapshot, access = captured_access
    kind = "architecture:decision:choice"
    node = ask(access, "lookup", identity=CHOICE).records[0]["node"]
    names = list(ask(access, "registry", registry_category="aspect-kind",
                     registry_id=kind).records[0]["definition"]["field_types"])
    assert set(node["content"]) <= set(names)
    request = GraphQuery(snapshot.id, "search", text="queue", selection=GraphSelection(aspect_kind=kind))
    default = valid_result(repository, access.query(request))
    assert default.search_fields == ("title", "heading", "markdown")
    found = []
    for name in names:
        fields = ({"content_field": name},)
        page = valid_result(repository, access.query(replace(request, search_fields=fields)))
        assert page.to_payload()["search_fields"] == list(fields)
        assert all(record["field"] == "content" and record["content_field"] == name for record in page.records)
        found.extend(page.records)
        if page.records:
            page.search_fields[0]["content_field"] = "caller-mutated"
            assert access.query(replace(request, search_fields=fields)).search_fields[0]["content_field"] == name
    assert found
    for change, code, argument in (
        ({"search_fields": ({"content_field": "undeclared"},)}, "invalid-selection", "/search_fields/0/content_field"),
        ({"search_fields": ({"content_field": names[0]},), "selection": GraphSelection()}, "invalid-query", "/selection/aspect_kind"),
        ({"search_fields": ("unknown",)}, "invalid-query", "/search_fields/0"),
        ({"search_fields": ()}, "invalid-query", "/search_fields"),
        ({"search_fields": ("heading", "heading")}, "invalid-query", "/search_fields"),
    ):
        with pytest.raises(GraphAccessError) as failure:
            access.query(replace(request, **change))
        assert failure.value.code == code and failure.value.argument == argument
        if code == "invalid-selection":
            assert "field_types inventory (fields in MCP)" in str(failure.value)


def test_search_rejects_a_registered_kind_without_retained_field_definitions(captured_access):
    snapshot, access = captured_access
    kind = "architecture:decision:choice"
    assert ("aspect-kind", kind) in access._index.registries
    # Keep the registered kind but remove its prepared interpretation metadata.
    # This inconsistent retained state must not look like an unknown field.
    name = access._knowledge.fields.pop(kind)[0]["name"]
    request = GraphQuery(snapshot.id, "search", text="queue",
                         selection=GraphSelection(aspect_kind=kind),
                         search_fields=({"content_field": name},))
    with pytest.raises(GraphAccessError, match="Retained field definitions are missing") as failure:
        access.query(request)
    assert failure.value.code == "invalid-snapshot"
    assert kind in str(failure.value)


def test_identity_selection_and_containment_retain_typed_records(captured_access, repository):
    snapshot, access = captured_access
    for node in snapshot.graph["nodes"]:
        result = valid_result(repository, ask(access, "lookup", identity=node["id"]))
        assert result.records == ({"category": "node", "node": node},)
        assert "inputs" not in result.to_payload()
    claim = snapshot.graph["claims"][0]
    assert ask(access, "lookup", identity=claim["id"]).records[0]["claim"] == claim
    selected = valid_result(repository, ask(access, "select", selection=GraphSelection(
        repository="repo:corpus", system="model:system", area="area:architecture",
        perspective=ARCHITECTURE, facet_kind="architecture:decision", facet=DECISION,
        aspect_kind="architecture:decision:choice", aspect=CHOICE, node_kind="aspect",
    )))
    assert [r["node"]["id"] for r in selected.records] == [CHOICE]
    empty = ask(access, "select", selection=GraphSelection(
        perspective=DOMAIN, facet_kind="architecture:decision",
    ))
    assert empty.records == () and empty.complete
    assert empty.perspectives == (DOMAIN,)
    children = valid_result(repository, ask(access, "containment", identity=ARCHITECTURE))
    assert {r["node"]["id"] for r in children.records} == {DECISION, SUBSYSTEM}
    owner = ask(access, "containment", identity=CHOICE, direction="incoming")
    assert owner.records[0]["node"]["id"] == DECISION
    both = ask(access, "containment", identity=DECISION, direction="both")
    assert {r["node"]["id"] for r in both.records} == {ARCHITECTURE, CHOICE}


def test_discovery_is_compact_and_full_pages_preserve_structured_knowledge(captured_access, repository, monkeypatch):
    snapshot, access = captured_access
    execute, calls = access._execute, []

    def counted(*args, **kwargs):
        calls.append(args[0].operation)
        return execute(*args, **kwargs)

    monkeypatch.setattr(access, "_execute", counted)
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    request = GraphQuery(snapshot.id, "select", selection=GraphSelection(node_kind="aspect"), limit=1)
    page = valid_result(repository, access.query(request))
    summary = page.records[0]["node"]
    original = nodes[summary["id"]]
    assert "content" not in summary and "evidence" not in summary
    for key in ("id", "node_kind", "owner", "aspect_kind", "heading", "location"):
        assert summary[key] == original[key]
    assert summary["label"] == original["heading"]["text"]
    with pytest.raises(GraphAccessError) as error:
        access.query(replace(request, detail="full", cursor=page.next_cursor))
    assert error.value.code == "invalid-cursor"
    full_request = replace(request, detail="full")
    found = []
    while True:
        full = valid_result(repository, access.query(full_request))
        found.extend(full.records)
        if full.next_cursor is None:
            break
        full_request = replace(full_request, cursor=full.next_cursor)
    assert access.query(replace(request, detail="summary")).records == page.records
    assert calls == ["select"]
    assert [record["node"] for record in found] == sorted(
        (node for node in nodes.values() if node["node_kind"] == "aspect"), key=lambda node: node["id"])
    children = valid_result(repository, ask(access, "containment", identity=DECISION, detail="full"))
    assert children.records[0]["node"] == nodes[CHOICE]
    compact_children = valid_result(repository, ask(access, "containment", identity=DECISION))
    assert "content" not in compact_children.records[0]["node"]
    assert calls == ["select", "containment"]
    found[0]["node"]["content"].clear()
    assert ask(access, "lookup", identity=found[0]["node"]["id"]).records[0]["node"] == nodes[found[0]["node"]["id"]]
    for operation, detail in (("select", "unknown"), ("lookup", "full"), ("connections", "summary")):
        with pytest.raises(GraphAccessError) as error:
            ask(access, operation, identity=CHOICE if operation != "select" else None, detail=detail)
        assert error.value.code == "invalid-query"


def test_snapshot_description_retains_provenance_and_scope_without_file_inventories(captured_access, repository):
    snapshot, access = captured_access
    description = access.describe()
    assert validate_payload(repository, "snapshot-description", description) == []
    assert description["snapshot_id"] == snapshot.id and description["build_id"] == snapshot.build_id
    assert description["provenance"]["repositories"] == snapshot.inputs["repositories"]
    assert description["provenance"]["areas"] == [
        {"id": area["id"], "version": area["version"]} for area in snapshot.inputs["areas"]]
    assert {scope["perspective"] for scope in description["perspectives"]} == {ARCHITECTURE, DOMAIN}
    assert all("scope" not in scope and scope["available"] for scope in description["perspectives"])
    assert all(scope["system"] == "model:system" and scope["repositories"] == ["repo:corpus"]
               for scope in description["perspectives"])
    description["provenance"]["repositories"].clear()
    description["perspectives"][0]["dependencies"].clear()
    assert access.describe()["provenance"]["repositories"] == snapshot.inputs["repositories"]
    evidence = ask(access, "lookup", identity="demo:evidence/design").records[0]["node"]
    assert evidence["content"]["revision"] == "example-1"


def test_small_answers_do_not_scale_with_unrelated_captured_files(validation_inputs, repository):
    validation_inputs.nest_model()
    build = build_corpus(validation_inputs.selection, tooling_root=validation_inputs.tooling)
    snapshot = build.snapshot
    access = GraphAccess(snapshot, tooling_root=repository)
    requests = {
        "discovery": GraphQuery(snapshot.id, "select", selection=GraphSelection(node_kind="aspect")),
        "lookup": GraphQuery(snapshot.id, "lookup", identity=CHOICE),
        "connections": GraphQuery(snapshot.id, "connections", identity=CHOICE),
        "paths": GraphQuery(snapshot.id, "paths", identity=CHOICE, target=ALLOCATION),
    }
    size = lambda value: len(json.dumps(value, separators=(",", ":")).encode())
    answers = {name: access.query(query).to_payload() for name, query in requests.items()}
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    for name, answer in answers.items():
        # Reconstruct the previous exchange from this same captured knowledge,
        # avoiding fixed byte thresholds tied to incidental fixture wording.
        previous = {**answer, "inputs": snapshot.inputs}
        if name == "discovery":
            previous["records"] = [{"category": "node", "node": nodes[r["node"]["id"]]}
                                   for r in answer["records"]]
        assert size(answer) < size(previous)
        assert "inputs" not in answer
        if name != "discovery":
            assert previous["records"] == answer["records"]

    sources = []
    for number in range(30):
        source = FileSelection("repo:corpus", f"supporting-{number}.txt")
        (validation_inputs.corpus / source.path).write_text("Unrelated captured material\n")
        sources.append(source)
    validation_inputs.commit()
    expanded = build_corpus(replace(validation_inputs.selection, supporting=tuple(sources)),
                            tooling_root=validation_inputs.tooling)
    other = GraphAccess(expanded.snapshot, tooling_root=repository)
    assert len(expanded.snapshot.inputs["files"]) > len(snapshot.inputs["files"])
    for name, query in requests.items():
        result = valid_result(repository, other.query(replace(query, snapshot_id=other.snapshot_id))).to_payload()
        assert result["records"] == answers[name]["records"]
        assert size(result) == size(answers[name])
        assert {key: value for key, value in result.items() if key != "snapshot_id"} == {
            key: value for key, value in answers[name].items() if key != "snapshot_id"}


def test_connections_paths_dependencies_and_rollups_preserve_evidence(captured_access, repository):
    snapshot, access = captured_access
    claim = snapshot.graph["claims"][0]
    result = valid_result(repository, ask(access, "connections", identity=DECISION))
    assert {r["category"] for r in result.records} == {"structural", "relationship-claim"}
    incoming = ask(access, "connections", identity=ALLOCATION, direction="incoming",
                   categories=("relationship-claim",), predicates=("architecture:governs",))
    assert incoming.records == ({"category": "relationship-claim", "claim": claim},)
    scoped = valid_result(repository, ask(access, "connections", identity=ALLOCATION, direction="incoming",
        source_perspective=ARCHITECTURE, target_perspective=ARCHITECTURE,
        categories=("relationship-claim",), predicates=("architecture:governs",)))
    assert scoped.complete and scoped.records == incoming.records and scoped.nodes == incoming.nodes
    paths = valid_result(repository, ask(access, "paths", identity=ALLOCATION, target=CHOICE,
        direction="incoming", categories=("relationship-claim",)))
    path = paths.records[0]
    assert path["nodes"] == [ALLOCATION, CHOICE]
    assert path["directions"] == ["incoming"]
    assert path["connections"][0]["claim"] == claim
    dependencies = valid_result(repository, ask(access, "dependencies", identity=ARCHITECTURE))
    assert [(r["edge"]["source"], r["edge"]["target"]) for r in dependencies.records] == [(ARCHITECTURE, DOMAIN)]
    scoped_dependency = valid_result(repository, ask(access, "connections", identity=DOMAIN, direction="incoming",
        source_perspective=ARCHITECTURE, target_perspective=DOMAIN,
        categories=("structural",), predicates=("depends-on",)))
    assert scoped_dependency.complete and scoped_dependency.records == dependencies.records
    reverse = ask(access, "dependencies", identity=DOMAIN, direction="incoming")
    assert reverse.records == dependencies.records
    summary = valid_result(repository, ask(access, "summaries", identity=DECISION,
        categories=("relationship-claim",))).records[0]
    assert summary["category"] == "derived" and summary["count"] == 1
    assert (summary["source"], summary["target"]) == (DECISION, SUBSYSTEM)
    assert summary["supports"] == [{"category": "relationship-claim", "claim": claim}]


def test_reference_context_and_identity_excerpts_use_the_capture(captured_access, repository, validation_inputs):
    snapshot, access = captured_access
    references = snapshot.graph["content_references"]
    assert references
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    documents = {FileSelection(**d["source"]): d["text"] for d in snapshot.documents}
    for reference in references:
        result = valid_result(repository, ask(access, "connections", identity=reference["source"],
            categories=("content-reference",)))
        record = next(r for r in result.records if r["reference"] == reference)
        location = reference["location"]
        text = documents[FileSelection(location["repository"], location["path"])]
        assert record["context"] == SourceText(text).slice(location["span"])
        source = nodes[reference["source"]]
        facet = nodes[source["owner"]] if source["node_kind"] == "aspect" else source
        scoped = valid_result(repository, ask(access, "connections", identity=reference["source"],
            source_perspective=facet["owner"], categories=("content-reference",)))
        assert scoped.complete and record in scoped.records
        valid_result(repository, ask(access, "summaries", identity=reference["source"],
            categories=("content-reference",)))
        path = valid_result(repository, ask(access, "paths", identity=reference["source"],
            target=reference["target"], categories=("content-reference",)))
        assert any(record in p["connections"] for p in path.records)
    for record in (snapshot.graph["claims"][0], next(n for n in snapshot.graph["nodes"] if n["id"] == CHOICE)):
        location = record["location"]
        result = valid_result(repository, ask(access, "content", identity=record["id"]))
        expected = SourceText(documents[FileSelection(location["repository"], location["path"])]).slice(location["span"])
        assert b64decode(result.records[0]["bytes"]).decode() == expected
        provenance = valid_result(repository, ask(access, "provenance", identity=record["id"]))
        assert provenance.records[0]["location"] == location
        assert provenance.records[0]["evidence"] == record["evidence"]
    before = ask(access, "content", identity=CHOICE).to_payload()
    validation_inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    assert ask(access, "content", identity=CHOICE).to_payload() == before


def test_pagination_order_and_detachment_survive_reconstructed_access(captured_access, repository, monkeypatch):
    snapshot, access = captured_access
    execute, calls = access._execute, []

    def counted(*args, **kwargs):
        calls.append(args[0].operation)
        return execute(*args, **kwargs)

    monkeypatch.setattr(access, "_execute", counted)
    query = GraphQuery(snapshot.id, "select", limit=2)
    records, cursors = [], set()
    while True:
        result = valid_result(repository, access.query(query))
        assert result.offset == len(records)
        assert result.total_records == 15
        assert result.to_payload()["returned_count"] == len(result.records)
        records.extend(result.records)
        assert not result.truncated
        if result.next_cursor is None:
            assert result.complete
            break
        assert not result.complete and result.next_cursor not in cursors
        cursors.add(result.next_cursor)
        query = replace(query, cursor=result.next_cursor)
    assert calls == ["select"]
    assert tuple(records) == ask(access, "select", limit=200).records
    graph = snapshot.graph
    for field in ("nodes", "claims", "content_references", "structural_edges", "registries"):
        graph[field].reverse()
    rebuilt = GraphAccess(snapshot, tooling_root=repository)
    rebuilt._index = GraphIndex(SimpleNamespace(graph=graph, inputs=snapshot.inputs, availability=snapshot.availability))
    assert rebuilt.query(query) == access.query(query)
    snapshot.graph["nodes"].clear()
    records[0]["node"]["location"].clear()
    detached = access.query(query).to_payload()
    detached["records"].clear()
    assert access.query(query).records
    assert len(ask(access, "select", limit=200).records) == 15
    truncated = valid_result(repository, ask(access, "select", max_work=1))
    assert truncated.total_records is None
    assert truncated.truncated and not truncated.complete
    assert truncated.limit_reasons == ("max-work",) and truncated.next_cursor is None


def test_query_keys_and_continuations_reuse_bounded_results(captured_access, repository, monkeypatch):
    from continuous_assurance.graph_access import index as module
    from continuous_assurance.graph_access.cache import QueryCache

    snapshot, access = captured_access

    def forbidden(*args, **kwargs):
        raise AssertionError("Query sorting must reuse connection keys instead of serializing records")

    monkeypatch.setattr(module, "canonical_json", forbidden)
    for operation, arguments in (
        ("paths", {"identity": ALLOCATION, "target": CHOICE, "direction": "incoming"}),
        ("summaries", {"identity": DECISION}), ("select", {}),
        ("content", {"identity": CHOICE}),
    ):
        valid_result(repository, ask(access, operation, **arguments))
    access._results = QueryCache(max_entries=1)
    request = GraphQuery(snapshot.id, "select", limit=2)
    first = access.query(request)
    continuation = replace(request, cursor=first.next_cursor)
    expected = access.query(continuation)
    ask(access, "lookup", identity=CHOICE)  # Evict the selection result.
    assert access.query(continuation) == expected
    # Every hit still validates the complete request before using cached records.
    with pytest.raises(GraphAccessError) as error:
        access.query(replace(continuation, support_limit=1))
    assert error.value.code == "invalid-cursor"


def test_summary_support_pages_cover_all_authored_claims(validation_inputs, repository):
    inputs = validation_inputs
    path = inputs.corpus / "architecture/decision/queue-capacity.md"
    text = path.read_text()
    row = next(line for line in text.splitlines() if line.startswith("| governs-admission |"))
    rows = [row.replace("governs-admission", f"governs-admission-{i}")
            for i in range(7)]
    path.write_text(text.replace(row, "\n".join(rows)))
    inputs.commit()
    build = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert build.validation_result["outcome"] == "pass", build.validation_result["diagnostics"]
    access = GraphAccess(build.snapshot, tooling_root=inputs.tooling)
    query = GraphQuery(access.snapshot_id, "summaries", identity=DECISION,
                       categories=("relationship-claim",), limit=1, support_limit=2)
    supports, offsets = [], []
    while True:
        result = valid_result(repository, access.query(query))
        assert not result.truncated and len(result.records) == 1
        summary = result.records[0]
        assert summary["count"] == len(summary["supports"]) <= 2
        assert summary["total_supports"] == 7
        supports.extend(summary["supports"])
        offsets.append(summary["support_offset"])
        if result.next_cursor is None:
            assert result.complete
            break
        assert not result.complete
        query = replace(query, cursor=result.next_cursor)
    assert offsets == [0, 2, 4, 6]
    assert {r["claim"]["id"] for r in supports} == {c["id"] for c in build.snapshot.graph["claims"]}


def test_supporting_bytes_are_bounded_and_never_reloaded(validation_inputs, repository):
    inputs = validation_inputs
    inputs.nest_model()
    source = FileSelection("repo:corpus", "notes.bin")
    expected = b"\xff\x00" + "Caf\u00e9\r\n".encode()
    (inputs.corpus / source.path).write_bytes(expected)
    inputs.commit()
    inputs.selection = replace(inputs.selection, supporting=(source,))
    snapshot = build_corpus(inputs.selection, tooling_root=inputs.tooling).snapshot
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)
    (inputs.corpus / source.path).write_bytes(b"Later live bytes")
    query = GraphQuery(snapshot.id, "content", source=source,
                       selection=GraphSelection(perspective=DOMAIN), content_limit=3)
    chunks = []
    while True:
        result = valid_result(repository, access.query(query))
        content = result.records[0]
        assert content["offset"] == sum(map(len, chunks))
        assert content["total_bytes"] == len(expected)
        chunk = b64decode(content["bytes"])
        assert len(chunk) <= 3
        chunks.append(chunk)
        if result.next_cursor is None:
            break
        query = replace(query, cursor=result.next_cursor)
    assert b"".join(chunks) == expected


def test_supporting_role_does_not_expand_a_corpus_files_semantic_scope(validation_inputs, repository):
    inputs = validation_inputs
    source = FileSelection("repo:corpus", "architecture/decision/queue-capacity.md")
    inputs.selection = replace(inputs.selection, supporting=(source,))
    snapshot = build_corpus(inputs.selection, tooling_root=inputs.tooling).snapshot
    capture = next(c for c in snapshot.content if c.source == source)
    assert capture.roles == {"corpus", "supporting"}
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)
    with pytest.raises(GraphAccessError) as error:
        ask(access, "content", source=source, selection=GraphSelection(perspective=DOMAIN))
    assert error.value.code == "scope-unavailable"
    result = valid_result(repository, ask(access, "content", source=source,
                          selection=GraphSelection(perspective=ARCHITECTURE)))
    assert b64decode(result.records[0]["bytes"]) == capture.content


def test_semantic_area_content_reads_the_captured_manifest(captured_access, repository, validation_inputs):
    snapshot, access = captured_access
    for node in snapshot.graph["nodes"]:
        if node["node_kind"] != "semantic-area":
            continue
        location = node["location"]
        source = FileSelection(location["repository"], location["path"])
        capture = next(c for c in snapshot.content if c.source == source)
        # Changing a local manifest after capture must not change the returned bytes.
        (validation_inputs.selection.area_root / source.path).write_text("changed: true\n")
        result = valid_result(repository, ask(access, "content", identity=node["id"]))
        assert b64decode(result.records[0]["bytes"]) == capture.content


@pytest.mark.parametrize("upstream", [False, True])
def test_unavailable_scopes_cannot_masquerade_as_empty_results(validation_inputs, repository, upstream):
    inputs = validation_inputs
    if upstream:
        inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\ninvalid\n")
    else:
        inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    snapshot = result.snapshot
    if upstream:
        assert snapshot is None and result.graph_facts is not None
        assert not any(p["available"] for p in result.validation_result["perspectives"])
        return
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)
    description = access.describe()
    assert validate_payload(repository, "snapshot-description", description) == []
    scopes = {scope["perspective"]: scope for scope in description["perspectives"]}
    assert not scopes[ARCHITECTURE]["available"] and scopes[ARCHITECTURE]["diagnostics"]
    assert scopes[DOMAIN]["available"]
    for operation, arguments in (("select", {}), ("search", {"text": "queue"})):
        with pytest.raises(GraphAccessError) as error:
            ask(access, operation, selection=GraphSelection(perspective=ARCHITECTURE), **arguments)
        assert error.value.code == "scope-unavailable" and error.value.diagnostics
    with pytest.raises(GraphAccessError) as error:
        ask(access, "markdown", identity=DECISION)
    assert error.value.code == "scope-unavailable"
    all_scopes = valid_result(repository, ask(access, "select"))
    assert all_scopes.total_records is None
    assert not all_scopes.complete
    assert set(all_scopes.unavailable_perspectives) == ({ARCHITECTURE, DOMAIN} if upstream else {ARCHITECTURE})
    partial_search = valid_result(repository, ask(access, "search", text="absent lexical phrase"))
    assert not partial_search.complete and not partial_search.records
    assert partial_search.unavailable_perspectives == (ARCHITECTURE,)
    assert partial_search.total_records is None and partial_search.total_facets is None
    if upstream:
        assert all_scopes.records == ()
    else:
        independent = ask(access, "select", selection=GraphSelection(perspective=DOMAIN))
        assert independent.complete and independent.records
        facet = ask(access, "select", selection=GraphSelection(facet=DOMAIN + ":lifecycle/work-retry"))
        assert facet.complete and facet.perspectives == (DOMAIN,)
        assert facet.records
        impact = valid_result(repository, ask(access, "dependencies", identity=DOMAIN, direction="incoming"))
        assert impact.records == () and not impact.complete
        assert impact.unavailable_perspectives == (ARCHITECTURE,)


def test_rejected_queries_use_stable_error_codes(captured_access, repository):
    snapshot, access = captured_access
    first = ask(access, "select", limit=1)
    cases = [
        (GraphQuery(snapshot.id, "unknown"), "invalid-query"),
        (GraphQuery(snapshot.id, "select", max_depth=9), "invalid-query"),
        (GraphQuery(snapshot.id, "select", limit=1.0), "invalid-query"),
        (GraphQuery(snapshot.id, "paths", identity=CHOICE), "invalid-query"),
        (GraphQuery("00000000-0000-4000-8000-000000000000", "select"), "snapshot-mismatch"),
        (GraphQuery(snapshot.id, "lookup", identity="perspective:missing"), "identity-not-found"),
        (GraphQuery(snapshot.id, "lookup"), "invalid-selection"),
        (GraphQuery(snapshot.id, "lookup", identity=CHOICE, selection=GraphSelection(perspective=DOMAIN)), "invalid-selection"),
        (GraphQuery(snapshot.id, "select", selection=GraphSelection(facet=CHOICE)), "invalid-selection"),
        (GraphQuery(snapshot.id, "select", selection=GraphSelection(facet_kind="architecture:missing")), "invalid-selection"),
        (GraphQuery(snapshot.id, "connections", identity=CHOICE, predicates=("architecture:missing",)), "invalid-selection"),
        (GraphQuery(snapshot.id, "containment", identity="repo:corpus"), "invalid-selection"),
        (GraphQuery(snapshot.id, "dependencies", identity=CHOICE), "invalid-selection"),
        (GraphQuery(snapshot.id, "dependencies", identity=ARCHITECTURE, categories=("relationship-claim",)), "invalid-query"),
        (GraphQuery(snapshot.id, "dependencies", identity=ARCHITECTURE, predicates=("architecture:governs",)), "invalid-query"),
        (GraphQuery(snapshot.id, "paths", identity=snapshot.graph["claims"][0]["id"], target=CHOICE), "invalid-selection"),
        (GraphQuery(snapshot.id, "content", source=FileSelection("repo:corpus", "missing.txt")), "invalid-selection"),
        (GraphQuery(snapshot.id, "content", source={"repository": "repo:corpus", "path": "notes.txt"}), "invalid-query"),
        (GraphQuery(snapshot.id, "content", source=FileSelection("repo:corpus", "missing.txt"), selection=GraphSelection(perspective=DOMAIN)), "content-unavailable"),
        (GraphQuery(snapshot.id, "select", cursor="!malformed!"), "invalid-cursor"),
        (GraphQuery(snapshot.id, "select", limit=2, cursor=first.next_cursor), "invalid-cursor"),
    ]
    for query, code in cases:
        with pytest.raises(GraphAccessError) as error:
            access.query(query)
        assert error.value.code == code, query
        assert validate_payload(repository, "graph-query", error.value.to_payload(), definition="error") == []
    with pytest.raises(GraphAccessError) as error:
        GraphAccess(snapshot.to_payload(), tooling_root=repository)
    assert error.value.code == "invalid-snapshot"


def test_uncited_context_reference_is_available_without_inventing_ownership(validation_inputs, repository):
    import yaml
    from tools.yaml_loader import load_yaml

    inputs = validation_inputs
    path = inputs.corpus / "source-references.yaml"
    context = load_yaml(path)
    reference = {**context["source_reference"][0], "id": "demo:evidence/spare"}
    context["source_reference"].append(reference)
    path.write_text(yaml.safe_dump(context, sort_keys=False))
    inputs.commit()
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass"
    snapshot = result.snapshot
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)
    selected = valid_result(repository, ask(access, "select", limit=200))
    assert selected.complete and len(selected.records) == len(snapshot.graph["nodes"])
    lookup = ask(access, "lookup", identity=reference["id"])
    assert "owner" not in lookup.records[0]["node"]
    assert set(lookup.perspectives) == {ARCHITECTURE, DOMAIN}
    for operation in ("content", "provenance"):
        assert valid_result(repository, ask(access, operation, identity=reference["id"])).complete


def test_absent_availability_uses_the_declared_error_boundary(captured_access, repository):
    snapshot, access = captured_access
    # Inject an unusable index at its owning layer. Qualified snapshots cannot
    # be mutated to remove the evidence that permitted their construction.
    access._index = GraphIndex(SimpleNamespace(graph=snapshot.graph, inputs=snapshot.inputs, availability=[]))
    for query in (GraphQuery(snapshot.id, "select"), GraphQuery(snapshot.id, "content", identity=CHOICE)):
        with pytest.raises(GraphAccessError) as error:
            access.query(query)
        assert error.value.code == "scope-unavailable"
        assert error.value.diagnostics[0]["code"] == "corpus.graph-scope-unavailable"
    # A missing entry cannot grant access when another scope remains available.
    access._index = GraphIndex(SimpleNamespace(graph=snapshot.graph, inputs=snapshot.inputs,
        availability=[p for p in snapshot.availability if p["perspective"] == ARCHITECTURE]))
    with pytest.raises(GraphAccessError) as error:
        ask(access, "content", source=FileSelection("repo:corpus", "corpus-context.yaml"),
            selection=GraphSelection(perspective=DOMAIN))
    assert error.value.code == "scope-unavailable" and error.value.diagnostics


def test_unknown_scope_in_selection_returns_an_explanation(captured_access, repository):
    snapshot, access = captured_access
    graph = snapshot.graph
    # A retained repository without a models/provides-source-for path has no
    # browsing participation. This constructed snapshot tests the query boundary.
    node = deepcopy(next(n for n in snapshot.graph["nodes"] if n["node_kind"] == "repository"))
    node["id"] = "repo:unclassified"
    graph["nodes"].append(node)
    access._index = GraphIndex(SimpleNamespace(graph=graph, inputs=snapshot.inputs, availability=snapshot.availability))
    result = valid_result(repository, ask(access, "select", limit=200))
    assert result.records and not result.complete and not result.truncated
    assert result.total_records is None
    assert any(d["subject"] == node["id"] and d["code"] == "corpus.graph-scope-unavailable" for d in result.diagnostics)


def test_ambiguous_children_remain_visible_as_query_diagnostics(captured_access, repository):
    snapshot, access = captured_access
    graph = snapshot.graph
    node = deepcopy(next(n for n in snapshot.graph["nodes"] if n["id"] == CHOICE))
    graph["nodes"].append(node)
    access._index = GraphIndex(SimpleNamespace(graph=graph, inputs=snapshot.inputs, availability=snapshot.availability))
    for operation in ("containment", "connections"):
        result = valid_result(repository, ask(access, operation, identity=DECISION))
        assert not result.complete and not result.truncated
        assert any(d["subject"] == CHOICE and d["code"] == "corpus.graph-identity-conflict" for d in result.diagnostics)


def test_markdown_reads_and_continuations_use_only_prepared_content(captured_access, repository, validation_inputs, monkeypatch):
    from continuous_assurance.corpus_snapshots import build as build_module, preparation
    from continuous_assurance.graph_access.pagination import encode_cursor
    from continuous_assurance.source_markdown import parser

    snapshot, access = captured_access
    documents = {FileSelection(**d["source"]): d["text"] for d in snapshot.documents}
    facet_text = documents[FileSelection("repo:corpus", "architecture/decision/queue-capacity.md")]
    aspect_text = facet_text[facet_text.index("## Choice"):facet_text.index("## Relationships")]
    def forbidden(*args, **kwargs):
        raise AssertionError("Reading must not capture, parse, prepare, compile, or evaluate policies")
    for name in ("load_sources", "prepare_loaded_graph", "evaluate_source", "evaluate_graph"):
        monkeypatch.setattr(build_module, name, forbidden)
    for name in ("load_sources", "parse_sources", "prepare_corpus", "compile_sources"):
        monkeypatch.setattr(preparation, name, forbidden)
    monkeypatch.setattr(parser.MarkdownIt, "parse", forbidden)
    validation_inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    for identity, expected, kind in ((DECISION, facet_text, "facet"), (CHOICE, aspect_text, "aspect")):
        full = valid_result(repository, ask(access, "markdown", identity=identity))
        assert full.complete and full.next_cursor is None and not full.truncated
        assert full.records[0]["text"] == expected
        assert full.records[0]["location"] == snapshot.content_locations[identity]
        assert "inputs" not in full.to_payload()
        request = GraphQuery(snapshot.id, "markdown", identity=identity, markdown_limit=17,
                             selection=GraphSelection(node_kind=kind))
        chunks, first_cursor = [], None
        while True:
            page = valid_result(repository, access.query(request))
            chunks.append(page.records[0]["text"])
            assert not page.truncated and page.limit_reasons == ()
            assert page.complete == (page.next_cursor is None)
            if page.next_cursor is None:
                break
            first_cursor = first_cursor or page.next_cursor
            request = replace(request, cursor=page.next_cursor)
        assert "".join(chunks) == expected
        for change in ({"identity": SUBSYSTEM}, {"operation": "content"}, {"markdown_limit": 18},
                       {"selection": GraphSelection(node_kind="aspect" if kind == "facet" else "facet")}):
            with pytest.raises(GraphAccessError) as failure:
                access.query(replace(request, cursor=first_cursor, **change))
            assert failure.value.code == "invalid-cursor"
        with pytest.raises(GraphAccessError) as failure:
            access.query(replace(request, cursor=encode_cursor(request.to_payload(), len(expected))))
        assert failure.value.code == "invalid-cursor"
        # A reconstructed adapter serves the same captured section and detaches its location.
        full.records[0]["location"].clear()
        assert GraphAccess(snapshot, tooling_root=repository).query(replace(request, cursor=None)).records[0]["location"]
    for query, code in (
        (GraphQuery(snapshot.id, "markdown", identity="demo:absent"), "identity-not-found"),
        (GraphQuery(snapshot.id, "markdown", identity=ARCHITECTURE), "invalid-selection"),
        (GraphQuery(snapshot.id, "markdown", identity=snapshot.graph["claims"][0]["id"]), "invalid-selection"),
        (GraphQuery(snapshot.id, "markdown", identity=CHOICE, selection=GraphSelection(node_kind="facet")), "invalid-selection"),
        (GraphQuery(snapshot.id, "markdown", identity=DECISION, selection=GraphSelection(node_kind="aspect")), "invalid-selection"),
        (GraphQuery(snapshot.id, "markdown"), "invalid-query"),
        (GraphQuery(snapshot.id, "markdown", identity=CHOICE, markdown_limit=True), "invalid-query"),
        (GraphQuery("00000000-0000-4000-8000-000000000000", "markdown", identity=CHOICE), "snapshot-mismatch"),
    ):
        with pytest.raises(GraphAccessError) as failure:
            access.query(query)
        assert failure.value.code == code
        if query.selection.node_kind in {"facet", "aspect"}:
            actual = "aspect" if query.selection.node_kind == "facet" else "facet"
            assert str(failure.value) == (
                f"Markdown reading expected a {query.selection.node_kind.title()} identity; "
                f"{query.identity} has kind {actual!r}."
            )


def test_compact_investigation_retrieves_support_without_claiming_unmodeled_absence(repository):
    from continuous_assurance.corpus_sources import FilesystemRepositorySelection, SourceSelection

    package = repository / "modelers/compact"
    fixture = package / "qualification/fixtures/parcel-desk/model"
    selection = SourceSelection(
        (FilesystemRepositorySelection("repo:fixture", fixture),),
        area_root=package / "semantic-areas", modeler_root=package,
        systems=(FileSelection("repo:fixture", "corpus-context.yaml"),),
    )
    build = build_corpus(selection, tooling_root=repository)
    assert build.validation_result["outcome"] == "pass"
    access = GraphAccess(build.snapshot, tooling_root=repository)
    described = access.describe()
    assert described["snapshot_id"] == access.snapshot_id
    aspects = ask(access, "select", selection=GraphSelection(node_kind="aspect"), detail="full", limit=200)
    assert aspects.complete
    intention = next(r["node"] for r in aspects.records
                     if r["node"]["aspect_kind"].endswith(":intentions:intended-outcome"))
    assert "knowledge-state" not in intention["content"]
    assert "entry-points" not in intention["content"]
    context = ask(access, "context", identities=(intention["id"],), include_provenance=True)
    assert context.complete and context.evidence and context.predicates and context.provenance
    assert all(r["content"]["revision"] == "1" * 40 for r in context.evidence.values())
    absent = ask(access, "search", text="unmodeled notification consumer")
    assert absent.complete and absent.records == ()
    assert absent.snapshot_id == context.snapshot_id
    # No retained match says nothing about source consumers outside this fixture account.
    with pytest.raises(GraphAccessError) as caught:
        access.query(GraphQuery("00000000-0000-4000-8000-000000000000", "lookup", identity=intention["id"]))
    assert caught.value.code == "snapshot-mismatch"
