"""Real-capture query assertions for stdio qualification, migrated from HTTP.

These helpers compare transported projections with direct Graph Access and
verify independent content, topology, paging, search and measurement invariants.
The caller supplies a retained snapshot; no helper prepares or validates a model.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import runpy

import pytest
from jsonschema import Draft202012Validator
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.graph_access.cache import QueryCache
from continuous_assurance.source_markdown.structure import column_name
from continuous_assurance.source_markdown.positions import SourceCoordinates
from continuous_assurance.semantic_areas.names import VARIABLE_TITLE
from corpus_mcp.queries import decode_query
from corpus_mcp.mcp_projection import project_graph_result


async def assert_file_evidence(client, direct, snapshot):
    """Preserve local evidence, both consumer kinds, and bounded continuation."""
    reference = next(node for node in snapshot.graph["nodes"] if node["node_kind"] == "source-reference")
    source = {key: reference["content"][key] for key in ("repository", "path")}
    source["revision"] = "a" * 40
    base = {"snapshot_id": snapshot.id, "operation": "file-evidence", "source_files": [source], "limit": 1}
    request, kinds, first_cursor = base, set(), None
    while True:
        core = direct.query(decode_query(request))
        answer = await client.call_tool("graph_query", {"request": request})
        assert not answer.is_error, answer
        page = answer.structured_content
        assert page == project_graph_result(core.to_payload(), {})
        assert json.loads(answer.content[0].text) == page
        assert page["source_files"] == [source]
        for record in page["records"]:
            kinds.add(record["consumer_kind"])
            assert record["revision_status"] == "unverified"
            assert record["source_reference"]["content"]["lines"]["fields"]["start"]["value"] == 2
        if not page["next_cursor"]:
            assert page["complete"] and kinds == {"aspect", "relationship-claim"}
            break
        first_cursor = first_cursor or page["next_cursor"]
        request = {**base, "cursor": page["next_cursor"]}
    for request, expected in (
        ({**base, "max_work": 1}, False),
        ({**base, "source_files": [{**source, "path": "deleted/unmodeled.py"}]}, True),
    ):
        answer = await client.call_tool("graph_query", {"request": request})
        assert not answer.is_error and answer.structured_content["complete"] is expected
        assert answer.structured_content["records"] == []
        assert answer.structured_content["source_files"] == request["source_files"]
    changed = {**base, "cursor": first_cursor, "source_files": [{**source, "revision": "b" * 40}]}
    rejected = await client.call_tool("graph_query", {"request": changed})
    assert rejected.is_error and rejected.structured_content["error"]["code"] == "invalid-cursor"


async def assert_runnable_example(client, tools, direct):
    """Run the documented exchange route; every supplied identity comes from MCP."""
    path = Path(__file__).resolve().parents[3] / "contracts/continuous-assurance/examples/mcp-investigation.py"
    investigate = runpy.run_path(str(path))["investigate"]
    report = await investigate(client, snapshot_id=direct.snapshot_id)
    assert "stopped" not in report and not report["gaps"]
    assert report["chosen_aspect"] and report["reading"]
    discovered, cursors, operations = set(), {}, set()

    def remember(value):
        if isinstance(value, str):
            discovered.add(value)
        elif isinstance(value, dict):
            for child in value.values():
                remember(child)
        elif isinstance(value, list):
            for child in value:
                remember(child)

    for exchange in report["exchanges"]:
        name, arguments, result = (exchange[key] for key in ("tool", "arguments", "result"))
        Draft202012Validator(tools[name].input_schema).validate(arguments)
        Draft202012Validator(tools[name].output_schema).validate(result)
        request = arguments.get("request", arguments)
        for field in ("identity", "target", "registry_id", "facet_id", "aspect_id", "source_perspective", "target_perspective"):
            if field in request:
                assert request[field] in discovered
        assert set(request.get("identities", ())) <= discovered
        if "snapshot_id" in request:
            assert request["snapshot_id"] == report["snapshot"]["snapshot_id"]
        if "cursor" in request:
            assert {key: value for key, value in request.items() if key != "cursor"} == cursors[request["cursor"]]
        if result.get("next_cursor"):
            cursors[result["next_cursor"]] = {key: value for key, value in request.items() if key != "cursor"}
        if name == "graph_query":
            operations.add(request["operation"])
        remember(result)
    assert cursors and operations == {"registry", "select", "search", "containment", "context", "connections", "paths", "report", "summaries"}
    report_pages = [e["result"] for e in report["exchanges"] if e["arguments"].get("request", {}).get("operation") == "report"]
    assert {p["report_scope"]["report_kind"] for p in report_pages} == {"kinds", "connections", "unconnected-facets"}
    assert all(p["measurement_complete"] for p in report_pages)
    searches = [entry for entry in report["exchanges"] if entry["arguments"].get("request", {}).get("operation") == "search"]
    scoped = next(entry for entry in searches if "search_fields" in entry["arguments"]["request"])
    assert scoped["result"]["search_fields"] == scoped["arguments"]["request"]["search_fields"]
    assert scoped["arguments"]["request"]["selection"]["aspect"] == report["chosen_aspect"]
    context_pages = [e["result"] for e in report["exchanges"] if e["arguments"].get("request", {}).get("operation") == "context"]
    assert all(p["evidence"] and p["predicates"] and p["provenance"] for p in context_pages)
    for identity, text in report["reading"].items():
        expected = direct.query(decode_query({"snapshot_id": report["snapshot"]["snapshot_id"],
                                             "operation": "markdown", "identity": identity})).to_payload()
        assert expected["complete"] and text == expected["records"][0]["text"]
    empty = await investigate(client, "phrase with no captured match")
    assert "chosen_aspect" not in empty and "No matching Facet" in empty["gaps"][-1]["reason"]
    class RetiredContinuation:
        async def call_tool(self, name, arguments):
            if arguments.get("request", {}).get("cursor"):
                arguments = {"request": {**arguments["request"], "snapshot_id": "retired"}}
            return await client.call_tool(name, arguments)
    rejected = await investigate(RetiredContinuation())
    assert rejected["stopped"] == "tool-rejection"
    assert rejected["exchanges"][-1]["result"]["error"]["code"] == "snapshot-mismatch"
    assert sum(exchange["tool"] == "corpus_snapshot" for exchange in rejected["exchanges"]) == 1


async def assert_actionable_rejections(client, snapshot_id):
    """Check real core/adaptor errors as received by the supported MCP client."""
    for options, pointer, phrase in (
        ({"selection": {"repository": "https://example.test/private"}}, "/request/selection/repository", "canonical identity"),
        ({"operation": "registry", "identity": "demo:unsupported"}, "/request/identity", "not accepted"),
        ({"operation": "lookup"}, "/request", "concrete selection"),
        ({"operation": "paths", "identity": "demo:unused"}, "/request/target", "required target"),
        ({"limit": 0}, "/request/limit", "at least 1"),
    ):
        answer = await client.call_tool("graph_query", {"request": {"snapshot_id": snapshot_id, "operation": "select", **options}})
        error = answer.structured_content["error"]
        assert answer.is_error and error["code"] == "invalid-query"
        assert error["argument"] == pointer and phrase in error["message"]
        assert error["recovery"]["action"] == "revise-query"
        assert "private" not in answer.content[0].text


async def assert_focused_context(client, direct, snapshot, tooling_root):
    """Qualify complete support and compare useful existing retrieval sequences.

    Counts exclude discovery common to every route and count response text once.
    The batched route reads all required Facets' Aspects and all Source References;
    it may bring extra knowledge, so it is compared separately from focused lookups.
    """
    choice = "queue-system:architecture:decision/queue-capacity:choice"
    allocation = "queue-system:architecture:subsystem/queue:responsibility-allocation"

    async def ask(**options):
        request = {"snapshot_id": snapshot.id, **options}
        answer = await client.call_tool("graph_query", {"request": request})
        assert not answer.is_error, answer
        assert answer.structured_content["complete"]
        return answer.structured_content, len(answer.content[0].text.encode("utf-8"))

    measurements = {}
    for name, identities in (("one-aspect", [choice]), ("two-aspects", [choice, allocation])):
        page, size = await ask(operation="context", identities=identities)
        request = {"snapshot_id": snapshot.id, "operation": "context", "identities": identities}
        core = direct.query(decode_query(request)).to_payload()
        _assert_projection(core, page, tooling_root, snapshot)
        assert len(json.dumps(page).encode("utf-8")) == size <= 65536

        # The existing focused route discovers direct connections, then resolves
        # only distinct endpoints, definitions and evidence once each.
        focused_calls, focused_bytes, connection_bytes = 0, 0, 0
        for identity in identities:
            _, used = await ask(operation="connections", identity=identity, direction="both",
                                categories=["relationship-claim", "content-reference"])
            connection_bytes += used
            focused_calls += 1
        focused_bytes += connection_bytes
        full = {identity: node for identity, node in page["nodes"].items() if "content" in node}
        for identity, expected in full.items():
            existing, used = await ask(operation="lookup", identity=identity)
            node = existing["records"][0]
            assert node["content"] == expected["content"]
            assert node.get("evidence") == expected.get("evidence")
            focused_calls += 1
            focused_bytes += used
        support_calls, support_bytes, definitions_bytes = 0, 0, 0
        for identity, expected in page["predicates"].items():
            existing, used = await ask(operation="registry", registry_category="predicate", registry_id=identity)
            assert existing["records"] == [expected]
            support_calls += 1
            support_bytes += used
            definitions_bytes += used
        for identity, expected in page["evidence"].items():
            existing, used = await ask(operation="lookup", identity=identity)
            assert existing["records"] == [expected]
            support_calls += 1
            support_bytes += used
        focused_calls += support_calls
        focused_bytes += support_bytes

        facets = {node["owner"] for node in full.values() if node["node_kind"] == "aspect"}
        batched_calls, batched_bytes = len(identities), connection_bytes
        whole_calls, whole_bytes = len(identities), connection_bytes
        for facet in sorted(facets):
            _, used = await ask(operation="containment", identity=facet, detail="full", limit=200)
            batched_calls += 1
            batched_bytes += used
            read = await client.call_tool("read_facet", {"snapshot_id": snapshot.id, "facet_id": facet})
            assert not read.is_error and read.structured_content["complete"]
            whole_calls += 1
            whole_bytes += sum(len(block.text.encode("utf-8")) for block in read.content)
        for identity, node in full.items():
            if node["node_kind"] != "aspect":
                _, used = await ask(operation="lookup", identity=identity)
                batched_calls += 1
                batched_bytes += used
                if node["node_kind"] != "facet" or identity not in facets:
                    whole_calls += 1
                    whole_bytes += used
        # Source References have one kind, so batch them for a lower-call route.
        evidence_page, evidence_bytes = await ask(operation="select", selection={"node_kind": "source-reference"}, detail="full", limit=200)
        assert set(page["evidence"]) <= {node["id"] for node in evidence_page["records"]}
        batched_calls += 1 + len(page["predicates"])
        batched_bytes += evidence_bytes + definitions_bytes
        whole_calls += support_calls
        whole_bytes += support_bytes
        measurements[name] = {"context": {"calls": 1, "bytes": size},
            "focused": {"calls": focused_calls, "bytes": focused_bytes},
            "batched": {"calls": batched_calls, "bytes": batched_bytes},
            "whole_facet": {"calls": whole_calls, "bytes": whole_bytes}}
        assert size < min(focused_bytes, batched_bytes, whole_bytes)
        label = "One Aspect" if len(identities) == 1 else "Two Aspects"
        row = "| " + label + " | " + " | ".join(
            f"{value['calls']} / {value['bytes']:,}" for value in measurements[name].values()) + " |"
        documented = (Path(__file__).resolve().parents[3] / "contracts/continuous-assurance/corpus-mcp-query.md").read_text()
        assert row in documented.splitlines(), f"Document the measured comparison: {row}"

        continuation = {**request, "include_provenance": True, "limit": 1}
        combined = []
        while True:
            answer = await client.call_tool("graph_query", {"request": continuation})
            assert not answer.is_error, answer
            current = answer.structured_content
            expected = direct.query(decode_query(continuation)).to_payload()
            _assert_projection(expected, current, tooling_root, snapshot)
            combined.extend(current["records"])
            assert all(current["nodes"][identity]["content"] == page["nodes"][identity]["content"] for identity in identities)
            if not current["next_cursor"]:
                assert current["complete"]
                break
            continuation = {**continuation, "cursor": current["next_cursor"]}
        assert combined == page["records"]
        claim = next(record["id"] for record in page["records"] if record["category"] == "relationship-claim")
        exact, _ = await ask(operation="context", identities=[claim])
        assert [record["id"] for record in exact["records"]] == [claim]
    print("Focused context response measurements: " + json.dumps(measurements, sort_keys=True))


def _plain(field):
    """Recover ordinary JSON from typed context content for independent comparison."""
    if field["type"] == "object":
        return {key: _plain(value) for key, value in field["fields"].items()}
    if field["type"] == "list":
        return [_plain(item) if isinstance(item, dict) and "type" in item else item for item in field["items"]]
    return field["value"]


def _collection_meaning(core, projected, declared_type, documents):
    if "_items" in core:
        assert projected["type"] == "list"
        assert projected["item_type"] == {"strings": "string", "booleans": "boolean", "references": "reference"}[declared_type]
        assert projected["items"] == core["_items"]
    else:
        assert projected["type"] == "table"
        assert projected["rows"] == core["_rows"]
        location = core["_location"]
        document = documents[location["repository"], location["path"]]
        heading = next(fact for fact in document["facts"] if fact["kind"] == "heading"
                       and fact["span"]["start"] == location["span"]["start"])
        table = next(fact for fact in document["facts"] if fact["kind"] == "table"
                     and fact["heading_path"][-1] == heading["id"])
        assert projected["columns"] == [column_name(cell["text"]) for cell in table["columns"]]
        assert all(list(row) == projected["columns"] for row in projected["rows"])


def _section_meaning(core, projected, definition, documents):
    kind = core["_type"]
    assert projected.get("label", core["_name"]) == core["_heading"]
    if kind == "object":
        assert projected["type"] == "object"
        assert projected.get("text") == core.get("_text")
        assert set(projected["fields"]) == set(core["_sections"])
        fields = {field["name"]: field for field in definition["fields"]}
        for name, child in core["_sections"].items():
            _section_meaning(child, projected["fields"][name],
                             fields[name] if name in fields else fields[VARIABLE_TITLE], documents)
        if "_items" in core or "_rows" in core:
            _collection_meaning(core, projected["collection"], definition["content_type"], documents)
        else:
            assert "collection" not in projected
    elif "_items" in core or "_rows" in core:
        _collection_meaning(core, projected, kind, documents)
    else:
        assert projected["type"] == kind
        original, output = {"string": ("_text", "value"), "boolean": ("_value", "value"),
            "reference": ("_value", "value")}[kind]
        assert projected[output] == core[original]


def _assert_projection(core, projected, tooling_root, snapshot):
    """Compare direct and projected semantics independently of production converters."""
    definitions = {aspect["id"]: {field["name"]: field for field in aspect["fields"]}
                   for area in snapshot.definitions["definitions"]
                   for facet in area["facet_kinds"] for aspect in facet["aspects"]}
    documents = {(document["source"]["repository"], document["source"]["path"]): document
                 for document in snapshot.documents}

    def node_meaning(node, record):
        for name in ("node_kind", "owner", "facet_kind", "aspect_kind", "evidence"):
            assert record.get(name) == node.get(name)
        assert ("content" in record) == ("content" in node)
        if "content" in node:
            assert set(record["content"]) == set(node["content"])
            if node["node_kind"] == "aspect":
                fields = definitions[node["aspect_kind"]]
                for name, section in node["content"].items():
                    _section_meaning(section, record["content"][name],
                                     fields[name] if name in fields else fields[VARIABLE_TITLE], documents)
            else:
                assert {key: _plain(value) for key, value in record["content"].items()} == node["content"]
            assert not validate_payload(tooling_root, "mcp-knowledge", record["content"])

    for key in ("snapshot_id", "operation", "selection", "perspectives", "unavailable_perspectives",
                "complete", "truncated", "limit_reasons", "has_more", "next_cursor"):
        assert projected[key] == core[key]
    for key in ("offset", "returned_count", "total_records", "connection_scope", "report_scope", "denominators", "measurement_complete"):
        assert (key in projected) == (key in core)
        if key in core:
            assert projected[key] == core[key]
    assert len(projected["records"]) == len(core["records"])
    assert len(projected["diagnostics"]) == len(core["diagnostics"])
    assert set(projected["nodes"]) == set(core["nodes"])
    for identity, node in core["nodes"].items():
        if core["operation"] == "context":
            node_meaning(node, projected["nodes"][identity])
            if node["node_kind"] == "aspect":
                assert projected["nodes"][identity]["owner_label"] == projected["nodes"][node["owner"]]["label"]
            continue
        expected = {key: node[key] for key in ("label", "node_kind", "owner", "facet_kind", "aspect_kind") if key in node}
        if node["node_kind"] == "aspect":
            expected["owner_label"] = core["nodes"][node["owner"]]["label"]
        assert projected["nodes"][identity] == expected
    if core["operation"] == "context":
        assert projected["requested_identities"] == core["requested_identities"]
        assert set(projected["evidence"]) == set(core["evidence"])
        for identity, node in core["evidence"].items():
            node_meaning(node, projected["evidence"][identity])
        assert set(projected["predicates"]) == set(core["predicates"])
        for identity, definition in core["predicates"].items():
            assert projected["predicates"][identity]["description"] == definition["description"]
        assert ("provenance" in projected) == ("provenance" in core)
        if "provenance" in core:
            assert projected["provenance"] == {identity: {key: value[key] for key in ("repository", "path")}
                                               for identity, value in core["provenance"].items()}
    for original, record in zip(core["records"], projected["records"], strict=True):
        if original["category"] == "node":
            node = original["node"]
            assert record["id"] == node["id"]
            assert "citation" not in record
            node_meaning(node, record)
        elif original["category"] == "registry":
            assert record["id"] == original["definition"]["id"]
            assert record["registry_category"] == original["definition"]["category"]
            assert record.get("facet_kind") == original["definition"].get("facet_kind")
            assert ("citation" in record) == ("context" in original)
            assert not validate_payload(tooling_root, "mcp-graph-result", record, definition="registry")
        elif original["category"] == "match":
            assert record == {**{key: value for key, value in original.items() if key != "location"},
                              "citation": {key: original["location"][key] for key in ("repository", "path")}}
        elif original["category"] in {"kind-count", "connection-count", "unconnected-facet"}:
            assert record == original
        elif original["category"] in {"content", "markdown", "provenance"}:
            expected = {key: value for key, value in original.items() if key not in {"source", "location"}}
            if original["category"] == "provenance":
                expected["citation"] = {key: original["location"][key] for key in ("repository", "path")}
            assert record == expected
        elif original["category"] in {"relationship-claim", "structural", "content-reference", "path", "derived"}:
            _assert_graph_record(original, record)
    if core["operation"] == "search":
        assert projected["nodes"] == {}
        assert projected["total_facets"] == core["total_facets"]
        assert projected["search_fields"] == core["search_fields"]
        assert not validate_payload(tooling_root, "mcp-graph-result", projected)
    # These example inputs contain no authored coordinate-shaped content. Every
    # captured source position must therefore disappear from this response.
    def coordinate_count(value):
        if isinstance(value, dict):
            return int(set(value) == {"start", "end"} and isinstance(value["start"], dict)
                       and "line" in value["start"]) + sum(coordinate_count(v) for v in value.values())
        return sum(map(coordinate_count, value)) if isinstance(value, list) else 0
    assert coordinate_count(projected) == 0
    assert "schema" not in projected and "inputs" not in projected


def _assert_graph_record(core, projected):
    category = core["category"]
    assert projected["category"] == category
    if category in {"path", "derived"}:
        nested = "connections" if category == "path" else "supports"
        assert {key: value for key, value in projected.items() if key != nested} == {
            key: value for key, value in core.items() if key != nested}
        for original, compact in zip(core[nested], projected[nested], strict=True):
            _assert_graph_record(original, compact)
    else:
        wrapper = {"relationship-claim": "claim", "structural": "edge", "content-reference": "reference"}[category]
        value = core[wrapper]
        location_key = "origin" if category == "structural" else "location"
        expected = {key: item for key, item in value.items() if key != location_key}
        expected.update(category=category)
        if category == "content-reference":
            expected["context"] = core["context"]
        assert projected == expected


async def assert_graph_support(client, direct, snapshot, tooling_root):
    """Follow paged graph support and evidence through the same retained capture."""
    claim = snapshot.graph["claims"][0]
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    query = {"snapshot_id": snapshot.id, "operation": "summaries", "identity": nodes[claim["source"]]["owner"],
             "categories": ["relationship-claim"], "support_limit": 1}
    support_ids, offsets = [], []
    while True:
        core = direct.query(decode_query(query)).to_payload()
        answer = await client.call_tool("graph_query", {"request": query})
        assert not answer.is_error
        page = answer.structured_content
        _assert_projection(core, page, tooling_root, snapshot)
        for group in page["records"]:
            assert group["count"] == len(group["supports"]) == 1
            offsets.append(group["support_offset"])
            for support in group["supports"]:
                support_ids.append(support["id"])
                lookup = {"snapshot_id": snapshot.id, "operation": "lookup", "identity": support["id"]}
                expanded = await client.call_tool("graph_query", {"request": lookup})
                assert not expanded.is_error and expanded.structured_content["records"] == [support]
                for evidence in support["evidence"]:
                    evidence_read = await client.call_tool("graph_query", {"request": {**lookup, "identity": evidence}})
                    assert not evidence_read.is_error
                    assert evidence_read.structured_content["records"][0]["node_kind"] == "source-reference"
        if page["next_cursor"] is None:
            assert page["complete"]
            break
        assert not page["complete"] and not page["truncated"]
        query["cursor"] = page["next_cursor"]
    assert len(support_ids) == len(set(support_ids)) == 3 and offsets == [0, 1, 2]
    changed = await client.call_tool("graph_query", {"request": {**query, "support_limit": 2}})
    assert changed.is_error and changed.structured_content["error"]["code"] == "invalid-cursor"
    assert changed.structured_content["error"]["argument"] == "/request/cursor"
    assert changed.structured_content["error"]["recovery"]["action"] == "revise-query"


async def assert_scoped_connections(client, direct, snapshot, tooling_root):
    """Qualify filtering, paging, and stored direction through stdio and direct access."""
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    claim = snapshot.graph["claims"][0]
    perspective = nodes[nodes[claim["source"]]["owner"]]["owner"]
    other = next(node["id"] for node in nodes.values() if node["node_kind"] == "perspective" and node["id"] != perspective)
    base = {"snapshot_id": snapshot.id, "operation": "connections", "identity": claim["target"],
            "direction": "incoming", "categories": ["relationship-claim"], "limit": 1,
            "source_perspective": perspective, "target_perspective": perspective}

    async def check(request):
        core = direct.query(decode_query(request)).to_payload()
        answer = await client.call_tool("graph_query", {"request": request})
        assert not answer.is_error, answer
        _assert_projection(core, answer.structured_content, tooling_root, snapshot)
        assert json.loads(answer.content[0].text) == answer.structured_content
        return answer.structured_content

    first_cursor = None
    for options in ({}, {"target_perspective": other}, {"source_perspective": other}, {"max_work": 1}):
        request, records = {**base, **options}, []
        while True:
            page = await check(request)
            records.extend(page["records"])
            if not page["next_cursor"]:
                assert page["complete"] is ("max_work" not in options)
                break
            first_cursor = first_cursor or page["next_cursor"]
            request = {**request, "cursor": page["next_cursor"]}
        if not options:
            inventory = direct.query(decode_query({key: value for key, value in {**base, "limit": 200}.items()
                                                   if key not in {"source_perspective", "target_perspective"}}))
            assert inventory.complete
            assert [record["id"] for record in records] == [record["claim"]["id"] for record in inventory.records]
        else:
            assert not records
        assert page["total_records"] == (None if "max_work" in options else len(records))

    dependency = next(edge for edge in snapshot.graph["structural_edges"]
                      if edge["predicate"] == "depends-on" and nodes[edge["source"]]["node_kind"] == "perspective")
    cross = await check({**base, "identity": dependency["target"], "source_perspective": dependency["source"],
                        "target_perspective": dependency["target"], "categories": ["structural"], "predicates": ["depends-on"]})
    assert cross["complete"] and cross["records"] == [{"category": "structural", **{
        key: value for key, value in dependency.items() if key != "origin"}}]
    assert first_cursor
    for changes, code in (({"cursor": first_cursor, "target_perspective": other}, "invalid-cursor"),
                          ({"source_perspective": "model:unknown"}, "identity-not-found"),
                          ({"target_perspective": claim["target"]}, "invalid-selection")):
        request = {**base, **changes}
        with pytest.raises(GraphAccessError) as failure:
            direct.query(decode_query(request))
        rejected = await client.call_tool("graph_query", {"request": request})
        assert failure.value.code == code
        assert rejected.is_error and rejected.structured_content["error"]["code"] == code


async def assert_inventory_reports(client, direct, snapshot, tooling_root):
    """Reconcile compact reports with full inventories from one compiled capture."""
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    claim = snapshot.graph["claims"][0]

    def facet(identity):
        node = nodes[identity]
        return identity if node["node_kind"] == "facet" else node.get("owner") if node["node_kind"] == "aspect" else None

    perspective = nodes[facet(claim["source"])]["owner"]
    measurements = {}

    async def collect(**options):
        request = {"snapshot_id": snapshot.id, "limit": 200, **options}
        records, calls, size = [], 0, 0
        while True:
            core = direct.query(decode_query(request)).to_payload()
            answer = await client.call_tool("graph_query", {"request": request})
            assert not answer.is_error, answer
            page = answer.structured_content
            _assert_projection(core, page, tooling_root, snapshot)
            assert json.loads(answer.content[0].text) == page
            records.extend(page["records"])
            calls += 1
            size += len(answer.content[0].text.encode("utf-8"))
            if not page["next_cursor"]:
                return records, page, {"calls": calls, "bytes": size}
            assert not page["complete"]
            request = {**request, "cursor": page["next_cursor"]}

    selection = {"perspective": perspective}
    inventory, full, inventory_cost = await collect(operation="select", selection=selection)
    rows, measured, report_cost = await collect(operation="report", report_kind="kinds", selection=selection)
    assert full["complete"] and measured["measurement_complete"] and measured["complete"]
    expected = Counter()
    for node in inventory:
        expected["node-kind", node["node_kind"]] += 1
        for field in ("facet_kind", "aspect_kind"):
            if field in node:
                expected[field.replace("_", "-"), node[field]] += 1
    assert {(row["kind_category"], row["kind"]): row["count"] for row in rows} == expected
    assert measured["denominators"] == {"nodes": len(inventory),
        "facets": sum(n["node_kind"] == "facet" for n in inventory),
        "aspects": sum(n["node_kind"] == "aspect" for n in inventory)}
    measurements["kinds"] = {"inventory": inventory_cost, "report": report_cost}
    paged, last, _ = await collect(operation="report", report_kind="kinds", selection=selection, limit=1)
    assert paged == rows and last["measurement_complete"] and last["complete"]

    filters = {"identity": perspective, "direction": "outgoing"}
    inventory, full, inventory_cost = await collect(operation="connections", **filters)
    rows, measured, report_cost = await collect(operation="report", report_kind="connections", **filters)
    assert full["complete"] and measured["measurement_complete"] and measured["complete"]
    groups = defaultdict(list)
    for record in inventory:
        groups[record["category"], record.get("predicate")].append((record["source"], record["target"]))
    for row in rows:
        pairs = groups.pop((row["connection_category"], row["predicate"]))
        aspects = [pair for pair in pairs if all(nodes[n]["node_kind"] == "aspect" for n in pair)]
        facets = [(facet(s), facet(t)) for s, t in pairs if facet(s) and facet(t)]
        assert (row["occurrences"], row["distinct_aspect_pairs"], row["distinct_facet_pairs"]) == (
            len(pairs), len(set(aspects)), len(set(facets)))
        assert row["non_aspect_occurrences"] == len(pairs) - len(aspects)
        assert row["non_facet_occurrences"] == len(pairs) - len(facets)
    assert not groups
    assert measured["denominators"] == {"connections": len(inventory),
        "aspect_pair_connections": sum(r["occurrences"] - r["non_aspect_occurrences"] for r in rows),
        "facet_pair_connections": sum(r["occurrences"] - r["non_facet_occurrences"] for r in rows)}
    measurements["connections"] = {"inventory": inventory_cost, "report": report_cost}
    assert all(case["report"]["bytes"] < case["inventory"]["bytes"] for case in measurements.values())
    documented = (Path(__file__).resolve().parents[3] / "contracts/continuous-assurance/corpus-mcp-query.md").read_text()
    for label, key in (("Populated kinds", "kinds"), ("Connection counts", "connections")):
        costs = measurements[key]
        row = (f"| {label} | {costs['inventory']['calls']} / {costs['inventory']['bytes']:,} | "
               f"{costs['report']['calls']} / {costs['report']['bytes']:,} |")
        assert row in documented.splitlines(), f"Document the measured comparison: {row}"
    print("Inventory report response measurements: " + json.dumps(measurements, sort_keys=True))

    # Verify stored endpoint scoping and incoming direction at all boundaries.
    dependency = next(edge for edge in snapshot.graph["structural_edges"]
                      if edge["predicate"] == "depends-on" and nodes[edge["source"]]["node_kind"] == "perspective")
    cross, page, _ = await collect(operation="report", report_kind="connections", identity=dependency["target"],
        direction="incoming", source_perspective=dependency["source"], target_perspective=dependency["target"],
        categories=["structural"], predicates=["depends-on"])
    assert page["measurement_complete"] and len(cross) == 1
    assert (cross[0]["occurrences"], cross[0]["distinct_aspect_pairs"], cross[0]["distinct_facet_pairs"]) == (1, 0, 0)
    assert cross[0]["non_aspect_occurrences"] == cross[0]["non_facet_occurrences"] == 1

    filters.update(categories=["relationship-claim"], predicates=[claim["predicate"]],
                   source_perspective=perspective, target_perspective=perspective)
    inventory, full, _ = await collect(operation="connections", **filters)
    rows, page, _ = await collect(operation="report", report_kind="unconnected-facets", limit=1, **filters)
    population = {n["id"] for n in nodes.values() if n["node_kind"] == "facet" and n["owner"] == perspective}
    covered = {facet(record["source"]) for record in inventory}
    assert full["complete"] and page["measurement_complete"] and page["complete"]
    assert {r["facet_id"] for r in rows} == population - covered
    assert page["denominators"] == {"facets": len(population)}
    assert rows
    # The report offers a Facet identity; only authored reading supplies its
    # applicability or outstanding work. No disposition is derived from text.
    identity = rows[0]["facet_id"]
    read = await client.call_tool("read_facet", {"snapshot_id": snapshot.id, "facet_id": identity})
    expected = direct.query(decode_query({"snapshot_id": snapshot.id, "operation": "markdown", "identity": identity}))
    assert not read.is_error and read.structured_content["complete"]
    assert read.content[0].text == expected.records[0]["text"]

    for kind in ("kinds", "connections", "unconnected-facets"):
        options = {"selection": selection} if kind == "kinds" else filters
        rows, page, _ = await collect(operation="report", report_kind=kind, max_work=1, **options)
        assert not page["measurement_complete"] and not page["complete"] and page["truncated"]
        assert all(value is None for value in page["denominators"].values()) and page["total_records"] is None
        if kind == "unconnected-facets":
            assert rows == []


async def assert_registry_queries(client, direct, snapshot, tooling_root):
    """Reuse the active real build for registry meaning and text pages."""
    async def check(request):
        expected = direct.query(decode_query(request)).to_payload()
        response = await client.call_tool("graph_query", {"request": request})
        assert not response.is_error, response
        compact = response.structured_content
        assert compact == project_graph_result(expected, {})
        assert json.loads(response.content[0].text) == compact
        assert not validate_payload(tooling_root, "mcp-graph-result", compact)
        return compact

    base = {"snapshot_id": snapshot.id, "operation": "registry"}
    async def inventory(**filters):
        request = {**base, **filters, "limit": 2}
        records, cursors = [], set()
        while True:
            page = await check(request)
            assert page["nodes"] == {} and not page["truncated"]
            assert len(page["records"]) <= request["limit"]
            assert page["offset"] == len(records) and page["returned_count"] == len(page["records"])
            assert all("citation" not in record for record in page["records"])
            records.extend(page["records"])
            cursor = page["next_cursor"]
            if cursor is None:
                assert page["complete"] and not page["has_more"]
                assert page["total_records"] == len(records)
                return records
            assert not page["complete"] and page["has_more"]
            assert cursor not in cursors
            cursors.add(cursor)
            request["cursor"] = cursor

    discovered = await inventory()
    assert len(discovered) > 2  # Exercise discovery continuation on this build.
    retained = {(r["category"], r["id"]): r for r in snapshot.graph["registries"]}
    assert [(r["registry_category"], r["id"]) for r in discovered] == sorted(retained)
    area = snapshot.inputs["areas"][0]["id"]
    selected = await inventory(selection={"area": area})
    assert selected and all(r["area"] == area for r in selected)
    assert [(r["registry_category"], r["id"]) for r in selected] == sorted(
        key for key, definition in retained.items() if definition.get("area") == area)
    for category in ("node-kind", "facet-kind", "aspect-kind", "predicate", "value-set"):
        definition = next(r for r in discovered if r["registry_category"] == category)
        request = {**base, "registry_category": category, "registry_id": definition["id"], "detail": "full"}
        focused = await check(request)
        assert focused["complete"] and len(focused["records"]) == 1
        assert focused["records"][0]["context"]["text"]
        assert focused["records"][0]["citation"] == {
            key: retained[category, definition["id"]]["location"][key] for key in ("repository", "path")}
        if category == "aspect-kind":
            assert definition["facet_kind"] == retained[category, definition["id"]]["facet_kind"]
        for field in ("description", "concern", "boundary", "outgoing_count"):
            if field in definition:
                assert definition[field] == retained[category, definition["id"]][field]
    definition = next(r for r in discovered if r["registry_category"] == "facet-kind")
    request = {**base, "registry_category": "facet-kind", "registry_id": definition["id"], "detail": "full", "markdown_limit": 97}
    chunks = []
    while True:
        page = await check(request)
        chunks.append(page["records"][0]["context"]["text"])
        if page["next_cursor"] is None:
            break
        request["cursor"] = page["next_cursor"]
    full_request = {key: value for key, value in request.items() if key not in {"cursor", "markdown_limit"}}
    assert "".join(chunks) == direct.query(decode_query(full_request)).records[0]["context"]["text"]
    cutoff = await check({**base, "max_work": 3, "limit": 1})
    assert cutoff["truncated"] and cutoff["limit_reasons"] == ["max-work"] and cutoff["has_more"]
    assert cutoff["total_records"] is None


async def assert_file_navigation_is_excluded_from_mcp(client, direct, snapshot):
    """Qualify the narrower MCP input contract while preserving direct core file reads."""
    facet = next(node for node in snapshot.graph["nodes"] if node["node_kind"] == "facet")
    source = {key: facet["location"][key] for key in ("repository", "path")}
    for options, argument in (
        ({"operation": "document", "identity": facet["id"]}, "/request/operation"),
        ({"operation": "content", "source": source, "selection": {"perspective": facet["owner"]}}, "/request/source"),
    ):
        query = {"snapshot_id": snapshot.id, **options}
        rejected = await client.call_tool("graph_query", {"request": query})
        assert rejected.is_error and rejected.structured_content["error"]["code"] == "invalid-query"
        assert rejected.structured_content["error"]["argument"] == argument
        expected = direct.query(decode_query(query)).to_payload()
        assert expected["records"]


async def assert_empty_path_queries(client, direct, snapshot, tooling_root):
    """Keep a depth cutoff distinct from a complete answer to a narrower question."""
    perspective = "queue-system:architecture"
    facet = perspective + ":decision/queue-capacity"
    choice = facet + ":choice"
    base = {"snapshot_id": snapshot.id, "operation": "paths", "identity": perspective,
            "target": choice, "selection": {"perspective": perspective}, "direction": "outgoing",
            "max_depth": 1, "max_work": 1000}
    for options, empty, complete in (
        ({}, True, False),
        ({"predicates": ["architecture:governs"]}, True, True),
        ({"categories": ["structural"], "predicates": ["contains"], "max_depth": 2}, False, True),
    ):
        request = {**base, **options}
        core = direct.query(decode_query(request)).to_payload()
        assert (not core["records"]) is empty
        assert core["complete"] is complete and core["truncated"] is (not complete)
        assert core["limit_reasons"] == ([] if complete else ["max-depth"])
        assert not core["has_more"] and core["next_cursor"] is None
        assert core["total_records"] == (int(not empty) if complete else None)
        if not empty:
            # The narrower governance miss leaves this structural path unanswered.
            assert core["records"][0]["nodes"] == [perspective, facet, choice]
        answer = await client.call_tool("graph_query", {"request": request})
        assert not answer.is_error, answer
        _assert_projection(core, answer.structured_content, tooling_root, snapshot)
        assert json.loads(answer.content[0].text) == answer.structured_content


async def assert_search_queries(client, direct, snapshot, tooling_root):
    """Compare search across transports, including replay of a bounded computation."""
    base = {"snapshot_id": snapshot.id, "operation": "search", "text": " QUEUE ", "limit": 1, "excerpt_limit": 12}
    nodes = {node["id"]: node for node in snapshot.graph["nodes"]}
    first_cursor, all_records = None, []
    for options in ({}, {"selection": {"node_kind": "aspect"}},
                    {"selection": {"aspect_kind": "architecture:decision:choice"}, "search_fields": [{"content_field": "choice"}]},
                    {"max_work": 12},
                    {"max_work": 1}, {"text": "absent lexical phrase"}):
        request, records, seen_cursors = {**base, **options}, [], set()
        while True:
            core = direct.query(decode_query(request))
            assert direct.knowledge_context(core) == {}
            expected = core.to_payload()
            answer = await client.call_tool("graph_query", {"request": request})
            assert not answer.is_error, answer
            _assert_projection(expected, answer.structured_content, tooling_root, snapshot)
            assert json.loads(answer.content[0].text) == answer.structured_content
            records.extend(expected["records"])
            for record in expected["records"]:
                node = nodes[record["identity"]]
                if record["field"] == "markdown":
                    reading = direct.query(decode_query({"snapshot_id": snapshot.id, "operation": "markdown",
                                                        "identity": record["identity"]}))
                    assert reading.complete
                    original = reading.records[0]["text"]
                elif record["field"] == "content":
                    location = record["location"]
                    document = next(doc for doc in snapshot.documents if doc["source"] == {
                        key: location[key] for key in ("repository", "path")})
                    original = SourceCoordinates(document["text"]).slice(location["span"])
                    assert record["content_field"] == "choice" and "###" not in original
                else:
                    original = node["content"]["title"] if record["field"] == "title" else node["heading"]["text"]
                assert 0 < len(record["excerpt"]) <= 12 and record["excerpt"] in original
                start = record["excerpt_offset"]
                assert original[start:start + len(record["excerpt"])] == record["excerpt"]
                assert record["facet_id"] == (node["id"] if node["node_kind"] == "facet" else
                                               node["owner"] if node["node_kind"] == "aspect" else None)
            if "max_work" in options:
                assert expected["truncated"] and not expected["complete"]
                assert expected["limit_reasons"] == ["max-work"]
                assert expected["total_records"] is None and expected["total_facets"] is None
            if not expected["next_cursor"]:
                break
            assert expected["next_cursor"] not in seen_cursors
            seen_cursors.add(expected["next_cursor"])
            if not options and first_cursor is None:
                first_cursor = expected["next_cursor"]
            # Neither consumer may extend the scan when its cached result is evicted.
            direct._results = QueryCache(max_entries=0)
            request = {**request, "cursor": expected["next_cursor"]}
        identities = [record["identity"] for record in records]
        assert identities == sorted(set(identities))
        if expected["complete"]:
            assert expected["total_records"] == len(records)
            assert expected["total_facets"] == len({r["facet_id"] for r in records if r["facet_id"] is not None})
        if not options:
            assert expected["complete"] and first_cursor and len(records) > 1
            all_records = records
        elif options.get("max_work") == 12:
            assert 1 < len(records) < len(all_records)
            assert seen_cursors and not expected["has_more"] and not expected["complete"]
        elif options.get("max_work") == 1 or "text" in options:
            assert records == []
            if "text" in options:
                assert expected["complete"]
        else:
            assert records and all(record["node_kind"] == "aspect" for record in records)
    for changes, code in (
        ({"text": " "}, "invalid-query"), ({"excerpt_limit": 0}, "invalid-query"),
        ({"selection": {"node_kind": "unknown"}}, "invalid-selection"),
        ({"snapshot_id": "11111111-1111-4111-8111-111111111111"}, "snapshot-mismatch"),
        ({"cursor": "invalid"}, "invalid-cursor"),
        ({"cursor": first_cursor, "text": "queue"}, "invalid-cursor"),
        ({"cursor": first_cursor, "excerpt_limit": 13}, "invalid-cursor"),
        ({"cursor": first_cursor, "search_fields": ["markdown"]}, "invalid-cursor"),
        ({"search_fields": []}, "invalid-query"),
        ({"search_fields": [{"content_field": "choice"}]}, "invalid-query"),
        ({"search_fields": [{"content_field": "undeclared"}], "selection": {"aspect_kind": "architecture:decision:choice"}}, "invalid-selection"),
    ):
        request = {**base, **changes}
        with pytest.raises(GraphAccessError) as rejected:
            direct.query(decode_query(request))
        assert rejected.value.code == code
        answer = await client.call_tool("graph_query", {"request": request})
        assert answer.is_error and answer.structured_content["error"]["code"] == code




async def assert_reading(client, direct, snapshot, tooling_root):
    """Keep raw authored text, metadata, kind errors and retired handles intact."""
    nodes = snapshot.graph["nodes"]
    for kind, name, parameter in (("facet", "read_facet", "facet_id"), ("aspect", "read_aspect", "aspect_id")):
        identity = next(n["id"] for n in nodes if n["node_kind"] == kind)
        reading = {"snapshot_id": snapshot.id, "operation": "markdown", "identity": identity,
                   "selection": {"node_kind": kind}}
        expected = direct.query(decode_query(reading)).to_payload()
        read = await client.call_tool(name, {"snapshot_id": snapshot.id, parameter: identity})
        assert not read.is_error and read.structured_content["complete"]
        assert read.content[0].text == expected["records"][0]["text"]
        assert "location" in expected["records"][0]
        assert not {"location", "citation"} & read.structured_content.keys()
        assert read.structured_content["text"] == read.content[0].text
        assert read.content[1].text == "Corpus read metadata: " + json.dumps({key: value for key, value in read.structured_content.items() if key != "text"})
        assert not validate_payload(tooling_root, "graph-result", read.structured_content,
                                    definition="markdownReadResult")
        wrong = next(n["id"] for n in nodes if n["node_kind"] == ("aspect" if kind == "facet" else "facet"))
        rejected_read = await client.call_tool(name, {"snapshot_id": snapshot.id, parameter: wrong})
        assert rejected_read.is_error and rejected_read.structured_content["error"]["code"] == "invalid-selection"
        assert rejected_read.structured_content["error"]["argument"] == "/" + parameter
        assert rejected_read.structured_content["error"]["recovery"]["action"] == "discover-identity"
        actual = "aspect" if kind == "facet" else "facet"
        assert rejected_read.structured_content["error"]["message"] == (
            f"Markdown reading expected a {kind.title()} identity; {wrong} has kind {actual!r}."
        )
        retired_read = await client.call_tool(name, {"snapshot_id": "retired", parameter: identity})
        assert retired_read.is_error and retired_read.structured_content["error"]["code"] == "snapshot-mismatch"
        assert retired_read.structured_content["error"]["argument"] == "/snapshot_id"
        assert retired_read.structured_content["error"]["recovery"]["action"] == "restart-investigation"


async def assert_graph_queries(client, direct, snapshot, tooling_root):
    """Keep transport projection, continuation, and additional operation coverage."""
    async def check(options):
        request = {"snapshot_id": snapshot.id, **options}
        answer = await client.call_tool("graph_query", {"request": request})
        assert not answer.is_error, answer
        core = direct.query(decode_query(request)).to_payload()
        _assert_projection(core, answer.structured_content, tooling_root, snapshot)
        assert json.loads(answer.content[0].text) == answer.structured_content
        return core, answer

    request = {"operation": "select", "limit": 1}
    for _ in range(2):
        core, answer = await check(request)
        assert "inputs" not in core
        assert all("content" not in record["node"] for record in core["records"])
        assert core["next_cursor"]
        request["cursor"] = core["next_cursor"]
    changed = await client.call_tool("graph_query", {"request": {
        "snapshot_id": snapshot.id, **request, "detail": "full"}})
    assert changed.is_error and changed.structured_content["error"]["code"] == "invalid-cursor"
    _, full = await check({"operation": "select", "limit": 1, "detail": "full"})
    assert "content" in full.structured_content["records"][0]
    nodes = snapshot.graph["nodes"]
    facet = next(n["id"] for n in nodes if n["node_kind"] == "facet")
    aspect = next(n["id"] for n in nodes if n["node_kind"] == "aspect")
    claim = snapshot.graph["claims"][0]
    for options in (
        {"operation": "registry", "limit": 200},
        {"operation": "lookup", "identity": aspect},
        {"operation": "select", "selection": {"node_kind": "aspect"}, "detail": "full", "limit": 200},
        {"operation": "containment", "identity": facet, "detail": "full"},
        {"operation": "provenance", "identity": aspect},
        {"operation": "content", "identity": facet, "content_limit": 17},
        {"operation": "content", "selection": {"facet": facet}, "content_limit": 17},
        {"operation": "connections", "identity": claim["source"], "direction": "both"},
        {"operation": "paths", "identity": claim["target"], "target": claim["source"], "direction": "incoming"},
        {"operation": "summaries", "identity": facet, "support_limit": 1},
    ):
        await check(options)
    counts = {}
    for name, options in (
        ("facet-navigation", {"operation": "select", "selection": {"node_kind": "facet"}, "limit": 10}),
        ("full-aspect", {"operation": "lookup", "identity": aspect}),
        ("three-full-aspects", {"operation": "select", "selection": {"node_kind": "aspect"}, "detail": "full", "limit": 3}),
        ("connections", {"operation": "connections", "identity": claim["source"], "categories": ["relationship-claim"]}),
        ("incoming-path", {"operation": "paths", "identity": claim["target"], "target": claim["source"], "direction": "incoming", "limit": 1}),
        ("rollup", {"operation": "summaries", "identity": claim["source"], "categories": ["relationship-claim"], "support_limit": 3}),
    ):
        core, answer = await check(options)
        before, after = len(json.dumps(core)), len(answer.content[0].text)
        assert after < before
        counts[name] = {"records": len(core["records"]), "core_characters": before, "mcp_characters": after}
    print("MCP response character counts: " + json.dumps(counts, sort_keys=True))
