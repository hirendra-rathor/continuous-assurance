"""Shared definition-service integration tests use maintained models and profiles.

These checks cover schema exchange, governing releases, captured-source fidelity,
and independent failures. They do not evaluate populated corpus knowledge.
"""

from dataclasses import replace
from pathlib import Path
import re

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.repository_files import ToolingFiles
from continuous_assurance.semantic_areas.service import SemanticAreaCatalog
from continuous_assurance.source_models import CapturedFile, FileSelection

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def catalog():
    return SemanticAreaCatalog.load(ROOT / "modelers/compact/semantic-areas", tooling_root=ROOT)


def test_maintained_definitions_preserve_meaning_order_and_fields(catalog):
    exchange = catalog.to_dict()
    assert exchange["complete"] and not exchange["diagnostics"]
    assert validate_payload(ROOT, "semantic-area-definitions", exchange) == []
    assert {d["id"] for d in exchange["definitions"]} == {"area:" + name for name in (
        "domain", "architecture", "state-management", "subsystem-design", "subsystem-interfaces", "verification")}
    definition, errors = catalog.resolve("area:architecture", version="0.9.0")
    assert not errors
    data = definition.to_dict()
    assert data["label"] == "Architecture Semantic Model"
    assert "Architecture retains the system boundary" in data["purpose"]
    assert len(data["competency_questions"]) == 3
    assert data["dependencies"] == [{"target": "area:domain", "accepts": "0.9.0"}]
    assert [f["id"] for f in data["facet_kinds"]][:2] == [
        "architecture:system-context", "architecture:architectural-participants"]
    facet = data["facet_kinds"][1]
    assert facet["label"] == "Architectural participants" and facet["boundary"]
    aspect = facet["aspects"][0]
    assert aspect["id"].endswith(":role-and-scope")
    assert aspect["multiplicity"] == "Exactly one per subject Facet."
    assert "participant’s responsibility" in aspect["meaning"]
    role = aspect["fields"][0]
    assert role["name"] == "role" and role["type"] == "string" and role["required"]
    fields = {field["name"]: field for field in aspect["fields"]}
    assert "knowledge-state" not in fields and "entry-points" not in fields
    assert "implementation-mapping" in fields
    assert not fields["references"]["required"]
    assert not fields["qualifications"]["required"]
    predicate = next(p for p in data["predicates"] if p["id"] == "architecture:serves-pursuit")
    assert predicate["source_kinds"] == ["architecture:system-context:system-boundary-and-context"]
    assert predicate["cycles"] == "forbidden"
    for value in (facet, aspect, role):
        assert value["location"]["repository"] == "repo:semantic-areas"
        assert value["location"]["span"]["start"]["line"] > 1
    assert "## Relationships" in data["explanations"][0]["markdown"]


def test_shared_fields_resolve_once_with_original_constraints_and_area_selection(monkeypatch):
    from continuous_assurance.semantic_areas import profile_definitions

    observed = []
    read = profile_definitions.read_shared_profile

    def record(document, inspection):
        observed.append(document["source"]["path"])
        return read(document, inspection)

    monkeypatch.setattr(profile_definitions, "read_shared_profile", record)
    captured = SemanticAreaCatalog.load(ROOT / "modelers/compact/semantic-areas", tooling_root=ROOT)
    assert observed == ["shared-fields.profile.md"]
    assert [f.source.path for f in captured.sources.files if "shared_profile" in f.roles] == observed
    assert captured.to_dict()["complete"]
    for definition in captured.definitions:
        assert not hasattr(definition.model, "shared_examples")
        for aspects in definition.model.facets.values():
            for aspect in aspects.values():
                assert aspect.allow_empty_evidence and "evidence" not in aspect.fields
                reference = aspect.fields["references"]
                assert (reference.type, reference.target, reference.required) == ("references", "aspect", False)
                assert reference.location["path"] == observed[0]
                if definition.area.id == "area:verification":
                    assert "qualifications" not in aspect.fields
                else:
                    qualification = aspect.fields["qualifications"]
                    assert (qualification.type, qualification.minimum, qualification.required) == ("strings", 1, False)
                    assert qualification.location["path"] == observed[0]


def test_registry_projection_preserves_authored_definitions(catalog):
    from continuous_assurance.semantic_areas.model_definitions import model_registry_records
    from continuous_assurance.semantic_areas.registry_context import definition_context_location
    from continuous_assurance.source_markdown.positions import SourceCoordinates

    for definition in catalog.definitions:
        records = model_registry_records(definition.document, definition.model)
        source = SourceCoordinates(definition.document["text"])
        by_id = {record["id"]: record for record in records}
        for record in records:
            assert record["area"] == definition.area.id
            assert validate_payload(ROOT, "graph-facts", record, definition="registryRecord") == []
            assert definition_context_location(definition.document, record) is not None, record["id"]
        for facet in definition.to_dict()["facet_kinds"]:
            record = by_id[facet["id"]]
            extent = definition_context_location(definition.document, record)
            excerpt = source.slice(extent["span"])
            for field in ("label", "concern", "boundary", "location"):
                assert record[field] == facet[field]
            for aspect in facet["aspects"]:
                assert aspect["id"] in excerpt
                assert by_id[aspect["id"]]["description"] == aspect["meaning"]
                assert by_id[aspect["id"]]["facet_kind"] == facet["id"]
        for predicate in definition.to_dict()["predicates"]:
            record = by_id[predicate["id"]]
            assert record["description"] == predicate["meaning"]
            assert record["outgoing_count"] == predicate["outgoing_count"]


@pytest.mark.parametrize("category,section", [("facet-kind", "  "), ("aspect-kind", "Section")])
def test_registry_section_is_a_nonempty_facet_heading(catalog, category, section):
    from continuous_assurance.semantic_areas.model_definitions import model_registry_records

    definition = catalog.definitions[0]
    record = next(r for r in model_registry_records(definition.document, definition.model) if r["category"] == category)
    errors = validate_payload(ROOT, "graph-facts", {**record, "section": section}, definition="registryRecord")
    assert {error["code"] for error in errors} == {"corpus.schema-invalid"}


def test_version_mismatch_and_unknown_area_do_not_fall_back(catalog):
    for identity, version in [("area:architecture", "0.2.0"), ("area:absent", None)]:
        definition, errors = catalog.resolve(identity, version=version)
        assert definition is None
        assert errors[0]["code"] == "corpus.area-selection-invalid"
        response = catalog.to_dict(area_id=identity, version=version)
        assert not response["complete"] and response["definitions"] == []
        assert validate_payload(ROOT, "semantic-area-definitions", response) == []

    response = catalog.to_dict(version="9.0.0")
    assert not response["complete"] and not response["definitions"]
    assert response["diagnostics"][0]["code"] == "corpus.area-selection-invalid"
    assert validate_payload(ROOT, "semantic-area-definitions", response) == []


def test_captured_definition_reads_do_not_reopen_area_files(catalog, monkeypatch):
    original = ToolingFiles.read

    def schemas_only(self, path, **kwargs):
        assert not path.startswith(("semantic-areas/", "modelers/compact/semantic-areas/"))
        return original(self, path, **kwargs)

    monkeypatch.setattr(ToolingFiles, "read", schemas_only)
    instance = CapturedFile(
        FileSelection("repo:corpus", "secret.md"), b"private corpus"
    )
    restored = SemanticAreaCatalog.from_captured(
        catalog.sources.areas,
        (*catalog.sources.files, instance),
        tooling_root=ROOT,
    )
    assert restored.to_dict() == catalog.to_dict()
    assert all(
        f["repository"] == "repo:semantic-areas" for f in restored.to_dict()["inputs"]["files"]
    )
    definition, _ = restored.resolve("area:architecture")
    definition.model.facets.clear()
    assert restored.resolve("area:architecture")[0].model.facets


@pytest.mark.parametrize(
    "fault",
    [
        "invalid-profile",
        "missing-purpose",
        "unreadable-model",
        "bad-question",
        "bad-endpoint",
        "bad-alternative",
    ],
)
def test_bad_area_blocks_dependents_but_preserves_independent_definitions(
    catalog, fault
):
    files = list(catalog.sources.files)
    path = (
        "architecture/representation-profile/architectural-participants.template.md"
        if fault == "invalid-profile"
        else "architecture/semantic-model.md"
    )
    for index, file in enumerate(files):
        if file.source.path != path:
            continue
        content = file.content
        if fault == "invalid-profile":
            content = content.replace(b"Type: string", b"Type: unsupported", 1)
        elif fault == "missing-purpose":
            content = content.replace(b"## Purpose and Scope", b"## Other heading", 1)
        elif fault == "bad-question":
            lines = content.decode().splitlines()
            section = lines.index("## Competency Questions")
            first_row = (
                next(
                    i
                    for i in range(section + 1, len(lines))
                    if lines[i].startswith("| ---")
                )
                + 1
            )
            lines[first_row] = "| | |"
            content = "\n".join(lines).encode()
        elif fault in {"bad-endpoint", "bad-alternative"}:
            content = content.replace(
                b"| `architecture:serves-pursuit` | supports | `architecture:system-context:system-boundary-and-context`",
                b"| `architecture:serves-pursuit` | supports | "
                + (b"`architecture:system-context:system-boundary-and-context`, " if fault == "bad-alternative" else b"")
                + b"`domain:requirements:absent`",
            )
            assert content != file.content
        else:
            content = b"\xff"
        files[index] = replace(file, content=content)
    broken = SemanticAreaCatalog.from_captured(
        catalog.sources.areas, files, tooling_root=ROOT
    )
    assert {d.area.id for d in broken.definitions} == {"area:domain"}
    assert broken.resolve("area:architecture")[0] is None
    assert broken.resolve("area:state-management")[0] is None
    assert validate_payload(ROOT, "semantic-area-definitions", broken.to_dict()) == []


def test_value_and_rejected_owner_faults_aggregate_without_endpoint_cascades(catalog):
    files = []
    for file in catalog.sources.files:
        if file.source.path == "domain/semantic-model.md":
            changed = file.content.replace(b'`"Operator"`', b'`"End user"`').replace(
                b"| `domain:intentions` |", b"| `other:intentions` |"
            )
            assert changed != file.content
            file = replace(file, content=changed)
        files.append(file)
    broken = SemanticAreaCatalog.from_captured(catalog.sources.areas, files, tooling_root=ROOT)
    assert broken.resolve("area:domain")[0] is None
    faults = [error for error in broken.diagnostics
              if error.get("location", {}).get("path") == "domain/semantic-model.md"]
    assert len(faults) == 2
    assert {error["code"] for error in faults} == {
        "corpus.value-set-definition-invalid", "corpus.model-definition-invalid",
    }
    assert not any("not registered" in error["message"] for error in faults)


def test_exchange_rejects_instance_provenance_and_malformed_fields(catalog):
    exchange = catalog.to_dict()
    exchange["inputs"]["repositories"] = [{"id": "repo:corpus", "revision": "a" * 40}]
    assert validate_payload(ROOT, "semantic-area-definitions", exchange)
    exchange = catalog.to_dict()
    field = exchange["definitions"][0]["facet_kinds"][0]["aspects"][0]["fields"][0]
    field["type"] = "unknown"
    assert validate_payload(ROOT, "semantic-area-definitions", exchange)


def test_explanation_faults_aggregate_and_missing_model_stops_binding(catalog):
    files = tuple(
        (
            replace(
                file,
                content=file.content.replace(
                    b"## Purpose and Scope", b"## Missing Purpose"
                ).replace(b"## Competency Questions", b"## Missing Questions"),
            )
            if file.source.path == "architecture/semantic-model.md"
            else file
        )
        for file in catalog.sources.files
    )
    broken = SemanticAreaCatalog.from_captured(
        catalog.sources.areas, files, tooling_root=ROOT
    )
    errors = broken.resolve("area:architecture")[1]
    assert any("purpose" in e["message"] for e in errors)
    assert any("competency" in e["message"] for e in errors)
    assert all("location" in e for e in errors)


def test_empty_purpose_uses_shared_model_qualification(catalog):
    files = tuple(replace(file, content=re.sub(
        rb"(?ms)(^## Purpose and Scope\n).*?(?=^## Competency Questions)", rb"\1\n", file.content
    )) if file.source.path == "architecture/semantic-model.md" else file for file in catalog.sources.files)
    changed = SemanticAreaCatalog.from_captured(catalog.sources.areas, files, tooling_root=ROOT)
    definition, errors = changed.resolve("area:architecture")
    assert definition is None
    assert any("populated purpose and scope" in error["message"] for error in errors)


def test_quoted_model_title_preserves_catalog_definition(catalog):
    files = tuple(replace(file, content=file.content.replace(
        b"\n", b"\n\n> # Example title\n", 1
    )) if file.source.path == "architecture/semantic-model.md" else file for file in catalog.sources.files)
    changed = SemanticAreaCatalog.from_captured(catalog.sources.areas, files, tooling_root=ROOT)
    definition, errors = changed.resolve("area:architecture")
    assert not errors and definition is not None
    assert definition.explanation["label"] == "Architecture Semantic Model"


def test_selected_exchange_reports_faults_in_every_declared_input(catalog):
    files = tuple(
        (
            replace(file, content=b"\xff")
            if file.source.path == "state-management/semantic-model.md"
            else file
        )
        for file in catalog.sources.files
    )
    broken = SemanticAreaCatalog.from_captured(
        catalog.sources.areas, files, tooling_root=ROOT
    )
    selected = broken.to_dict(area_id="area:architecture")
    assert [d["id"] for d in selected["definitions"]] == ["area:architecture"]
    assert selected["inputs"] == broken.to_dict()["inputs"]
    assert selected["diagnostics"] == broken.to_dict()["diagnostics"]
    assert not selected["complete"]
    assert validate_payload(ROOT, "semantic-area-definitions", selected) == []


def test_serialized_definition_is_isolated_without_resolving_a_model_copy(
    catalog, monkeypatch
):
    from continuous_assurance.semantic_areas.service import SemanticAreaDefinition

    def reject_copy(self, memo):
        raise AssertionError("Serialization must not copy the whole definition")

    monkeypatch.setattr(
        SemanticAreaDefinition, "__deepcopy__", reject_copy, raising=False
    )
    data, errors = catalog.definition_data("area:architecture")
    assert not errors
    data["facet_kinds"][0]["aspects"][0]["fields"].clear()
    data["dependencies"].clear()
    data["purpose_location"]["path"] = "changed"
    clean, _ = catalog.definition_data("area:architecture")
    assert clean["facet_kinds"][0]["aspects"][0]["fields"]
    assert clean["dependencies"]
    assert clean["purpose_location"]["path"] != "changed"
    assert catalog.to_dict(area_id="area:architecture")["complete"]


def test_captured_markdown_is_parsed_once_and_runtime_indexes_do_not_enter_json(
    monkeypatch,
):
    import json
    from collections import Counter
    from continuous_assurance.source_markdown.parser import markdown_parser

    counts = Counter()
    parser = markdown_parser()
    original = parser.parse

    def record(text, *args, **kwargs):
        counts[text] += 1
        return original(text, *args, **kwargs)

    monkeypatch.setattr(parser, "parse", record)
    captured = SemanticAreaCatalog.load(ROOT / "modelers/compact/semantic-areas", tooling_root=ROOT)
    assert captured.to_dict()["complete"]
    assert sum(counts.values()) == len(captured.sources.documents)
    assert max(counts.values()) == 1
    doc = captured.definitions[0].document
    restored = json.loads(json.dumps(doc))
    assert set(restored) == {"source", "text", "facts"}
    from continuous_assurance.semantic_areas.explanations import read_explanation

    assert read_explanation(restored) == read_explanation(doc)
