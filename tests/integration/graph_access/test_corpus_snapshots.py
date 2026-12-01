"""Qualify consumer snapshots and retained evidence with real compiler/policy inputs.

This suite owns exchange consistency, build association and consumer isolation.
Compiler and policy suites own semantic rules; hazards reuse one completed build.
Release-independence checks substitute distribution metadata and retain real policies.
"""

from copy import deepcopy

import pytest

from continuous_assurance.corpus_snapshots import (
    CorpusBuildResult, SnapshotQualificationError, build_corpus, build_loaded_sources,
    validate_build_result, validate_snapshot,
)
from continuous_assurance.corpus_snapshots import build, preparation
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.graph_access import GraphAccess, GraphQuery
from continuous_assurance.corpus_sources.git import SourceChangedError


@pytest.mark.parametrize("release", ["99.0.0", "99.0.0.dev1"])
def test_software_release_changes_only_execution_provenance(validation_inputs, monkeypatch, release):
    from continuous_assurance import repository_files

    inputs = validation_inputs
    original = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert original.validation_result["outcome"] == "pass"
    installed_version = repository_files.metadata.version
    monkeypatch.setattr(repository_files.metadata, "version", lambda name:
                        release if name == "continuous-assurance" else installed_version(name))

    # Reuse unchanged source and area files with real compiler and OPA policies.
    rebuilt = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    expected = original.validation_result
    expected["execution"]["software_release"] = release
    for policy in expected["execution"]["policies"]:
        if policy["owner"] == "corpus":
            policy["version"] = release
    assert rebuilt.validation_result == expected
    assert rebuilt.graph_facts == original.graph_facts
    before, after = original.snapshot.to_payload(), rebuilt.snapshot.to_payload()
    for key in ("id", "build_id"):
        before.pop(key)
        after.pop(key)
    assert after == before  # Includes captured metadata, area definitions and availability.

    # A new installation can consume retained evidence from the prior release.
    restored = CorpusBuildResult.from_payload(original.to_payload(), tooling_root=inputs.tooling)
    answer = GraphAccess(restored.snapshot, tooling_root=inputs.tooling).query(
        GraphQuery(restored.snapshot.id, "select"),
    )
    assert answer.records


def test_snapshot_retains_one_compile_and_matching_capture(validation_inputs, monkeypatch):
    inputs = validation_inputs
    compile_sources = preparation.compile_sources
    calls = []

    def compile_once(*args, **kwargs):
        result = compile_sources(*args, **kwargs)
        calls.append(result)
        return result

    monkeypatch.setattr(preparation, "compile_sources", compile_once)
    stages = []
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling, on_stage=stages.append)
    assert stages == ["loading", "validating"] and len(calls) == 1
    snapshot = result.snapshot
    assert result.loading == result.compilation == "complete"
    assert result.validation_result["outcome"] == "pass"
    assert result.graph_facts == calls[0].graph_facts
    assert snapshot.graph == {key: result.graph_facts[key] for key in snapshot.graph}
    assert snapshot.inputs == result.validation_result["inputs"]
    assert snapshot.build_id == result.id and snapshot.id != result.id
    assert not any(hasattr(snapshot, name) for name in ("sources", "source_facts", "validation_result"))
    assert all("graph" not in item and "source" not in item for item in snapshot.availability)
    payload = result.to_payload()
    assert validate_payload(inputs.tooling, "corpus-build-result", payload) == []
    assert validate_build_result(payload, tooling_root=inputs.tooling) == []
    assert validate_snapshot(snapshot.to_payload(), tooling_root=inputs.tooling) == []
    restored = CorpusBuildResult.from_payload(payload, tooling_root=inputs.tooling)
    assert restored.to_payload() == payload

    # Mutation through every public mutable surface leaves both retained values
    # and later query construction unchanged. Immutable captures may be shared.
    snapshot.graph["nodes"].clear()
    snapshot.inputs["files"].clear()
    snapshot.documents.clear()
    snapshot.content_locations.clear()
    snapshot.definitions["definitions"].clear()
    snapshot.availability[0]["available"] = False
    result.validation_result["perspectives"].clear()
    result.graph_facts["nodes"].clear()
    payload["snapshot"]["content"].clear()
    assert result.to_payload() == restored.to_payload()

    def forbidden(*args, **kwargs):
        raise AssertionError("Qualified consumers must not revalidate or serialize the build")

    monkeypatch.setattr(type(snapshot), "to_payload", forbidden)
    monkeypatch.setattr(preparation, "compile_sources", forbidden)
    access = GraphAccess(snapshot, tooling_root=inputs.tooling)
    query = GraphQuery(snapshot.id, "select")
    answer = access.query(query).to_payload()
    answer["records"].clear()
    assert access.query(query).records


def test_build_exchange_rejects_mixed_evidence_and_unusable_prerequisites(validation_inputs):
    inputs = validation_inputs
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    for hazard, pointer in (
        ("build", "/snapshot/build_id"), ("inputs", "/snapshot/inputs"),
        ("area-layout", "/snapshot/inputs/areas/0"),
        ("area-members", "/validation_result/inputs/areas/0"),
        ("count", "/validation_result/execution/projection"), ("graph", "/snapshot/graph"),
        ("scope", "/validation_result/perspectives"),
        ("checks", "/validation_result/perspectives/0/graph/completed"),
        ("scope-members", "/validation_result/perspectives/0/scope/perspectives"),
        ("scope-files", "/validation_result/perspectives/0/scope/files"),
        ("blockers", "/validation_result/perspectives/0/blocked_dependencies"),
    ):
        altered = result.to_payload()
        report, snapshot = altered["validation_result"], altered["snapshot"]
        item = report["perspectives"][0]
        if hazard == "build": snapshot["build_id"] = snapshot["id"]
        elif hazard == "inputs": snapshot["inputs"]["repositories"][0]["revision"] = "a" * 40
        elif hazard == "area-layout": del snapshot["inputs"]["areas"][0]["layout_version"]
        elif hazard == "area-members": del report["inputs"]["areas"][0]["members"]
        elif hazard == "count": report["execution"]["projection"]["nodes"] += 1
        elif hazard == "graph": snapshot["graph"]["claims"].clear()
        elif hazard == "scope": report["perspectives"].pop()
        elif hazard == "checks": item["graph"]["completed"].clear()
        elif hazard == "scope-members": item["scope"]["perspectives"].clear()
        elif hazard == "scope-files": item["scope"]["files"].append({"repository": "repo:corpus", "path": "missing.md"})
        elif hazard == "blockers":
            item["available"] = False
            item["blocked_dependencies"] = item["dependencies"]
        faults = validate_build_result(altered, tooling_root=inputs.tooling)
        assert any(fault.get("pointer", "").startswith(pointer) for fault in faults), (hazard, faults)
        with pytest.raises(SnapshotQualificationError):
            CorpusBuildResult.from_payload(altered, tooling_root=inputs.tooling)
    altered = result.to_payload()
    altered["snapshot"]["build_id"] = altered["snapshot"]["id"]
    altered["snapshot"]["content"][0]["bytes"] = "not base64"
    altered["validation_result"]["execution"]["projection"]["nodes"] += 1
    assert {fault.get("pointer") for fault in validate_build_result(altered, tooling_root=inputs.tooling)} >= {
        "/snapshot/build_id", "/content/0/bytes", "/validation_result/execution/projection",
    }
    # Invalid schema prerequisites stop consistency checks, without cascading
    # missing-key failures or fabricated semantic diagnostics.
    assert {d["code"] for d in validate_build_result({}, tooling_root=inputs.tooling)} == {"corpus.schema-invalid"}


def test_snapshot_requires_authored_registry_meaning_but_keeps_optional_fields_optional(validation_inputs):
    inputs = validation_inputs
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    for category, field, area_owned in (
        ("facet-kind", "label", True), ("facet-kind", "concern", True), ("facet-kind", "boundary", True),
        ("node-kind", "description", False), ("aspect-kind", "description", True),
        ("predicate", "description", True), ("predicate", "pair-description", False),
    ):
        payload = result.to_payload()
        records = payload["snapshot"]["graph"]["registries"]
        index, record = next((i, r) for i, r in enumerate(records)
                             if r["category"] == category and ("area" in r) == area_owned)
        if field == "pair-description": del record["endpoint_pairs"][0]["description"]
        else: del record[field]
        # Partial graph evidence remains representable; it is not a qualified
        # definition inventory for an operational snapshot.
        assert not validate_payload(inputs.tooling, "graph-facts", record, definition="registryRecord")
        faults = validate_snapshot(payload["snapshot"], tooling_root=inputs.tooling)
        assert faults and all(d["code"] == "corpus.schema-invalid" for d in faults)
        assert all(d["pointer"].startswith(f"/graph/registries/{index}") for d in faults)
        payload["graph_facts"]["registries"][index] = deepcopy(record)
        with pytest.raises(SnapshotQualificationError):
            CorpusBuildResult.from_payload(payload, tooling_root=inputs.tooling)
    payload = result.snapshot.to_payload()
    for record in payload["graph"]["registries"]:
        if record["category"] != "facet-kind": record.pop("label", None)
        record.pop("outgoing_count", None)
        record.pop("context_location", None)
    assert validate_snapshot(payload, tooling_root=inputs.tooling) == []


def test_snapshot_exchange_rejects_content_definition_and_location_faults(validation_inputs, monkeypatch):
    from collections import Counter
    from continuous_assurance.source_markdown.positions import SourceCoordinates

    inputs = validation_inputs
    snapshot = build_corpus(inputs.selection, tooling_root=inputs.tooling).snapshot

    indexed = Counter()
    initialize = SourceCoordinates.__init__
    def count_indexes(self, text):
        indexed[text] += 1
        initialize(self, text)
    monkeypatch.setattr(SourceCoordinates, "__init__", count_indexes)

    def no_slice(*args):
        raise AssertionError("Qualification should check coordinates without copying addressed text")
    monkeypatch.setattr(SourceCoordinates, "slice", no_slice)
    assert validate_snapshot(snapshot.to_payload(), tooling_root=inputs.tooling) == []
    for text, count in Counter(d["text"] for d in snapshot.documents).items():
        assert indexed[text] == count
    for hazard in ("duplicate", "missing", "text", "bytes", "base64", "definition-text", "definition-utf8",
                   "definition-release", "definition-span", "span", "reversed-span", "syntax-span",
                   "column-span", "row-span", "cell-span", "item-span", "pointer", "file", "unknown-file",
                   "context-extent", "context-file", "context-unregistered", "registry-area"):
        payload = snapshot.to_payload()
        reference = payload["graph"]["content_references"][0]
        binding = {key: reference["location"][key] for key in ("repository", "path")}
        capture = next(item for item in payload["content"] if item["source"] == binding)
        registry_index, registry = next((i, r) for i, r in enumerate(payload["graph"]["registries"])
                                        if r["category"] == "facet-kind")
        if hazard == "duplicate": payload["content"].append(deepcopy(payload["content"][0]))
        elif hazard == "missing": payload["content"].remove(capture)
        elif hazard == "text": payload["documents"][0]["text"] += "Changed"
        elif hazard == "bytes": capture["bytes"] = "not base64"
        elif hazard == "base64": payload["content"][0]["bytes"] = "Zh=="
        elif hazard == "definition-text": payload["definitions"]["definitions"][0]["explanations"][0]["markdown"] += "Changed"
        elif hazard == "definition-utf8": payload["definitions"]["definitions"][0]["explanations"][0]["markdown"] = "\ud800"
        elif hazard == "definition-release": payload["definitions"]["definitions"][0]["version"] = "99.0.0"
        elif hazard == "definition-span": payload["definitions"]["definitions"][0]["purpose_location"]["span"]["end"]["line"] = 9999
        elif hazard == "span": reference["location"]["span"]["end"]["line"] = 9999
        elif hazard == "reversed-span": reference["location"]["span"]["end"] = {"line": 1, "column": 1}
        elif hazard == "syntax-span": payload["documents"][0]["facts"][0]["span"]["end"]["line"] = 9999
        elif hazard in {"column-span", "row-span", "cell-span", "item-span"}:
            kind = "list" if hazard == "item-span" else "table"
            fact = next(f for d in payload["documents"] for f in d["facts"]
                        if f["kind"] == kind and (kind == "list" or f["rows"]))
            if hazard == "item-span":
                record = fact["items"][0]
            else:
                record = {"column-span": fact["columns"][0], "row-span": fact["rows"][0],
                          "cell-span": fact["rows"][0]["cells"][0]}[hazard]
            record["span"]["end"]["line"] = 9999
        elif hazard == "pointer": reference["pointer"] = "/content/absent"
        elif hazard == "file": reference["location"].update(repository="repo:corpus", path="corpus-context.yaml")
        elif hazard == "unknown-file": reference["location"]["path"] = "not-captured.md"
        elif hazard == "context-extent": registry["context_location"]["span"]["start"] = {"line": 1, "column": 1}
        elif hazard == "context-file": registry["context_location"].update(binding)
        elif hazard == "context-unregistered":
            registry["location"] = deepcopy(reference["location"])
            registry["context_location"] = deepcopy(reference["location"])
        elif hazard == "registry-area": registry["area"] = "area:absent"
        faults = validate_snapshot(payload, tooling_root=inputs.tooling)
        assert faults, hazard
        assert {fault["code"] for fault in faults} <= {
            "corpus.snapshot-input-invalid", "corpus.graph-location-invalid", "corpus.graph-structure-invalid",
        }, (hazard, faults)
        if hazard in {"missing", "bytes"}:
            assert not any(d["code"] == "corpus.graph-location-invalid" and all(
                d["location"][key] == value for key, value in binding.items()
            ) for d in faults), faults
        elif hazard in {"span", "reversed-span", "unknown-file"}:
            assert any(d["code"] == "corpus.graph-location-invalid"
                       and d.get("subject") == reference["source"] for d in faults), faults
        elif hazard.startswith("context-") or hazard == "registry-area":
            field = "area" if hazard == "registry-area" else "context_location"
            assert any(d["code"] == "corpus.snapshot-input-invalid"
                       and d["pointer"] == f"/graph/registries/{registry_index}/{field}" for d in faults), faults
    assert validate_snapshot({}, tooling_root=inputs.tooling)


@pytest.mark.parametrize("failure", ["partial", "boundary", "projection", "unavailable"])
def test_failed_build_retains_validation_and_candidate_graph(validation_inputs, monkeypatch, failure):
    inputs = validation_inputs
    if failure == "partial":
        inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    elif failure == "unavailable":
        inputs.edit("domain/lifecycle/work-retry.md", "\nfalse\n", "\nmaybe\n")
    elif failure == "projection":
        from continuous_assurance.corpus_compiler import compiler
        materialize = compiler.materialize
        def malformed(*args, **kwargs):
            records = materialize(*args, **kwargs)
            records[0][0]["unexpected"] = True
            return records
        monkeypatch.setattr(compiler, "materialize", malformed)
    else:
        parse = preparation.parse_sources
        def corrupt(loaded):
            facts, diagnostics = parse(loaded)
            facts["inputs"]["repositories"][0]["revision"] = "a" * 40
            return facts, diagnostics
        monkeypatch.setattr(preparation, "parse_sources", corrupt)
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.loading == "complete" and result.validation_result["outcome"] == "fail"
    no_projection = failure in {"boundary", "projection"}
    assert result.compilation == ("unavailable" if no_projection else "partial")
    assert (result.graph_facts is None) == no_projection
    assert (result.snapshot is None) == (failure != "partial")
    assert validate_build_result(result.to_payload(), tooling_root=inputs.tooling) == []
    if no_projection:
        scopes = {item["perspective"]: item for item in result.validation_result["perspectives"]}
        assert scopes["queue-system:architecture"]["scope"] == {
            "perspectives": ["queue-system:architecture", "queue-system:domain"], "files": [],
        }
        assert scopes["queue-system:architecture"]["blocked_dependencies"] == ["queue-system:domain"]
        assert not any(item["available"] for item in scopes.values())


def test_captured_build_rejects_commit_change_without_reloading_inputs(validation_inputs, monkeypatch):
    inputs = validation_inputs
    loaded = build.load_sources(build.compilation_selection(build.integrity_selection(inputs.selection)), tooling_root=inputs.tooling)
    inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    def forbidden(*args, **kwargs):
        raise AssertionError("A captured build must not load a newer commit")
    monkeypatch.setattr(build, "load_sources", forbidden)
    monkeypatch.setattr(preparation, "load_sources", forbidden)
    with pytest.raises(SourceChangedError, match="changed commit"):
        build_loaded_sources(loaded, tooling_root=inputs.tooling)
    assert loaded.repositories[0][1] != inputs.git("rev-parse", "HEAD")


def test_snapshot_reading_index_rejects_mixed_or_invalid_extents(validation_inputs):
    inputs = validation_inputs
    snapshot = build_corpus(inputs.selection, tooling_root=inputs.tooling).snapshot
    facet = "queue-system:architecture:decision/queue-capacity"
    aspect = facet + ":choice"
    for hazard in ("missing", "extra", "file", "facet-start", "facet-end", "aspect-start", "aspect-end", "outside"):
        payload = snapshot.to_payload()
        locations = payload["content_locations"]
        if hazard == "missing": locations.pop(aspect)
        elif hazard == "extra": locations["demo:unknown"] = locations[facet]
        elif hazard == "file": locations[aspect]["path"] = "missing.md"
        elif hazard == "facet-start": locations[facet]["span"]["start"]["line"] = 2
        elif hazard == "facet-end": locations[facet]["span"]["end"] = locations[aspect]["span"]["end"]
        elif hazard == "aspect-start": locations[aspect]["span"]["start"]["column"] = 2
        elif hazard == "aspect-end": locations[aspect]["span"]["end"]["line"] -= 1
        elif hazard == "outside": locations[aspect]["span"]["end"]["line"] = 99999
        faults = validate_snapshot(payload, tooling_root=inputs.tooling)
        assert any(d["code"] == "corpus.snapshot-input-invalid" and d.get("pointer", "").startswith("/content_locations") for d in faults), (hazard, faults)
    # Independent consistency faults aggregate; malformed shapes stop at schema validation.
    payload = snapshot.to_payload()
    payload["content_locations"][facet]["span"]["start"]["line"] = 2
    payload["content_locations"][aspect]["path"] = "missing.md"
    assert len([d for d in validate_snapshot(payload, tooling_root=inputs.tooling)
                if d.get("pointer", "").startswith("/content_locations")]) == 2
    payload["content_locations"] = None
    assert {d["code"] for d in validate_snapshot(payload, tooling_root=inputs.tooling)} == {"corpus.schema-invalid"}


def test_availability_requires_governing_and_upstream_area_policy_evidence(validation_inputs):
    inputs = validation_inputs
    payload = build_corpus(inputs.selection, tooling_root=inputs.tooling).to_payload()
    report = payload["validation_result"]
    scopes = {item["perspective"]: item for item in report["perspectives"]}
    policies = {item["owner"]: item["entrypoint"] for item in report["execution"]["policies"]
                if item["phase"] == "graph" and item["owner"] != "corpus"}
    # A Domain Perspective need not claim Architecture's checks. Architecture
    # must still retain Domain's checks because its area depends on Domain.
    scopes["queue-system:domain"]["graph"]["completed"].remove(policies["architecture"])
    assert validate_build_result(payload, tooling_root=inputs.tooling) == []
    scopes["queue-system:architecture"]["graph"]["completed"].remove(policies["domain"])
    faults = validate_build_result(payload, tooling_root=inputs.tooling)
    assert any(d["pointer"].endswith("/graph/completed") for d in faults)
