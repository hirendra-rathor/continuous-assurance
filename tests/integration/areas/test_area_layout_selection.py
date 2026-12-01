"""Integrate reusable-package validation with captured layout selection.

A maintained package and real layout definitions check metadata prerequisites,
directory rejection and declaration evolution. Individual grammar operations
and cross-area dependency resolution belong to their owning suites.
"""

import shutil
import re

import pytest
import yaml

from continuous_assurance.contract_validation.repository import area_documents
from continuous_assurance.contract_validation.repository.template_examples import template_example
from tests.integration.areas.reusable_area_support import selected_profile_sources


@pytest.fixture
def layout_package(repository, tmp_path):
    shutil.copytree(repository / "contracts", tmp_path / "contracts")
    package = tmp_path / "semantic-areas/architecture"
    shutil.copytree(repository / "modelers/compact/semantic-areas/architecture", package)
    shutil.copy2(repository / "modelers/compact/semantic-areas/shared-fields.profile.md", package.parent)
    return tmp_path, package


@pytest.mark.parametrize("version", [None, "9.0.0"])
def test_manifest_layout_is_required_before_document_interpretation(layout_package, monkeypatch, version):
    repository, package = layout_package
    manifest = package / "manifest.yaml"
    payload = yaml.safe_load(manifest.read_text())
    if version is None:
        del payload["layout_version"]
    else:
        payload["layout_version"] = version
    manifest.write_text(yaml.safe_dump(payload))
    monkeypatch.setattr(area_documents, "project_model_definitions", lambda *a, **k: pytest.fail("Rejected layout was interpreted"))
    errors = area_documents.validate_area_documents(repository, package)
    assert len(errors) == 1 and errors[0]["code"] == "corpus.area-selection-invalid"
    marker = "layout.version-missing" if version is None else "layout.version-unsupported"
    assert marker in errors[0]["message"]
    assert errors[0]["location"]["path"] == "semantic-areas/architecture/manifest.yaml"


def test_unmatched_member_retains_independent_faults_without_partial_definitions(layout_package):
    repository, package = layout_package
    (package / "unexpected.tmp").write_text("Unclassified package member")
    manifest = yaml.safe_load((package / "manifest.yaml").read_text())
    model = package / manifest["model"]["path"]
    model.write_text(re.sub(r"(?ms)(^## Purpose and Scope\n).*?(?=^## Competency Questions)", r"\1\n", model.read_text()))
    template = package / manifest["templates"][0]["path"]
    template.write_text(template.read_text() + "\n# Duplicate title\n")
    errors = area_documents.validate_area_documents(repository, package)
    assert any("layout.unexpected-entry" in e["message"] and
               e["location"]["path"] == "semantic-areas/architecture/unexpected.tmp" for e in errors)
    assert any(e["code"] == "corpus.model-definition-invalid" and "purpose and scope" in e["message"] for e in errors)
    assert any(e["code"] == "corpus.profile-definition-invalid" and
               e["location"]["path"].endswith(template.name) for e in errors)
    definitions, faults = area_documents.project_model_definitions(
        repository, area_documents.local_source(repository, model), manifest["id"], version=manifest["version"],
        **selected_profile_sources(repository, package, manifest),
    )
    assert definitions is None and faults


def test_decoder_incompatible_layout_is_an_installed_tooling_error(layout_package):
    from continuous_assurance.repository_files import ToolingConfigurationError
    from continuous_assurance.source_layouts import LayoutDefinitionError, load_layout
    from continuous_assurance.source_layouts.selection import layout_path

    repository, package = layout_package
    manifest = yaml.safe_load((package / "manifest.yaml").read_text())
    path = layout_path(repository, "semantic-area-layout")
    layout = yaml.safe_load(path.read_text())
    evidence = next(rule for rule in layout["markdown"]["facet"]["rules"] if rule["id"] == "evidence")
    evidence["id"] = "aspect-evidence"
    path.write_text(yaml.safe_dump(layout, sort_keys=False))
    assert load_layout(repository, path) == layout

    with pytest.raises(ToolingConfigurationError, match="Semantic Area decoder requires facet.evidence") as failure:
        area_documents.validate_area_documents(repository, package)
    assert isinstance(failure.value.__cause__, LayoutDefinitionError)


def test_selected_declaration_attributes_reach_package_validation(layout_package):
    repository, package = layout_package
    manifest = package / "manifest.yaml"
    payload = yaml.safe_load(manifest.read_text())
    definition = repository / "contracts/continuous-assurance/semantic-area-layout-labels.yaml"
    layout = yaml.safe_load(definition.read_text())
    for rule in layout["markdown"]["template"]["rules"]:
        attributes = rule["read"].get("attributes", {})
        if "Type" in attributes:
            attributes["ValueType"] = attributes.pop("Type")
    definition.write_text(yaml.safe_dump(layout))
    errors = area_documents.validate_area_documents(repository, package)
    assert any("layout.declaration-invalid" in error["message"] for error in errors)
    for binding in payload["templates"]:
        path = package / binding["path"]
        path.write_text(path.read_text().replace("\nType:", "\nValueType:"))
    assert area_documents.validate_area_documents(repository, package) == []


@pytest.mark.parametrize("fault,code,detail", [
    ("unknown-selection", "corpus.profile-definition-invalid", "undeclared"),
    ("local-duplicate", "corpus.profile-definition-invalid", "redeclares"),
    ("shared-duplicate", "corpus.profile-definition-invalid", "layout."),
    ("malformed-evidence", "corpus.profile-definition-invalid", "layout.declaration-invalid"),
    ("invalid-sample", "corpus.field-value-invalid", "list"),
    ("missing-file", "corpus.member-unreadable", ""),
    ("alias", "corpus.member-outside-package", ""),
])
def test_shared_profile_faults_reach_package_validation(layout_package, fault, code, detail):
    repository, package = layout_package
    shared = package.parent / "shared-fields.profile.md"
    if fault == "unknown-selection":
        path = package / "manifest.yaml"
        manifest = yaml.safe_load(path.read_text())
        manifest["shared_profile"]["fields"].append("unknown-field")
        path.write_text(yaml.safe_dump(manifest))
    elif fault == "local-duplicate":
        template = package / "representation-profile/system-context.template.md"
        template.write_text(template.read_text() + "\n<!--\nLocal duplicate.\n\nType: strings\n-->\n### qualifications\n\n- Other\n")
    elif fault == "shared-duplicate":
        shared.write_text(shared.read_text() + "\n<!--\nDuplicate.\n\nType: strings\n-->\n### qualifications\n\n- Other\n")
    elif fault == "malformed-evidence":
        shared.write_text(shared.read_text().replace("EmptyEvidence: true", "EmptyEvidence: uncertain"))
    elif fault == "invalid-sample":
        shared.write_text(shared.read_text().replace("- {{supported_extent_and_material_limits}}", "A list was expected."))
    elif fault == "missing-file":
        shared.unlink()
    else:
        alias = shared.with_name("other.profile.md")
        shared.rename(alias)
        shared.symlink_to(alias)
    errors = area_documents.validate_area_documents(repository, package)
    matching = [e for e in errors if e["code"] == code and detail in e["message"]]
    assert matching, errors
    if fault in {"malformed-evidence", "shared-duplicate", "invalid-sample"}:
        assert all(e["location"]["path"].endswith("/shared-fields.profile.md") for e in matching)
    if fault == "invalid-sample":
        heading = shared.read_text().splitlines().index("### qualifications") + 1
        assert all(e["location"]["span"]["start"] == {"line": heading, "column": 1} for e in matching)


def test_local_fault_after_shared_samples_points_to_its_authored_heading(repository, layout_package):
    root, architecture = layout_package
    package = architecture.with_name("state-management")
    shutil.copytree(repository / "modelers/compact/semantic-areas/state-management", package)
    template = package / "representation-profile/state-elements.template.md"
    text = template.read_text().replace("{{state_operations_account}}", "- A list in a scalar field")
    template.write_text(text)
    heading = text.splitlines().index("### state-operations") + 1

    errors = area_documents.validate_area_documents(root, package)
    (fault,) = errors
    assert fault["code"] == "corpus.section-structure-invalid"
    assert fault["location"]["path"] == template.relative_to(root).as_posix()
    assert fault["location"]["span"]["start"] == {"line": heading, "column": 1}


def test_span_ending_in_an_inserted_sample_stays_at_its_local_start(tmp_path):
    text = "# Subject\n\n## First\n\nLocal text.\n\n## Second\n"
    document = area_documents.local_source(tmp_path, tmp_path / "local.md", text=text)["documents"][0]
    shared = {"repository": "repo:tooling", "path": "shared.profile.md",
              "span": {"start": {"line": 10, "column": 1}, "end": {"line": 10, "column": 13}}}
    instance, authored_location = template_example(document, [("evidence", "No evidence supplied.", shared)])
    lines = instance["text"].splitlines()
    start = {"line": lines.index("Local text.") + 1, "column": 3}
    end = {"line": lines.index("### evidence") + 1, "column": 4}
    location = authored_location({**instance["source"], "span": {"start": start, "end": end}})
    assert location == {**document["source"], "span": {"start": start, "end": start}}


@pytest.mark.parametrize("version,binding", [
    ("0.3.0", None),
    ("0.5.0", None),
    ("0.5.0", {"path": "../shared-fields.profile.md", "fields": ["evidence"]}),
    ("0.5.0", {"path": "shared-fields.profile.md", "fields": ["references"]}),
    ("0.5.0", {"path": "shared-fields.profile.md", "fields": ["evidence", "evidence"]}),
])
def test_shared_layout_requires_a_safe_binding_and_one_evidence_selection(layout_package, version, binding):
    from continuous_assurance.contract_validation.schemas import validate_payload

    repository, package = layout_package
    manifest = yaml.safe_load((package / "manifest.yaml").read_text())
    manifest["layout_version"] = version
    if binding is None:
        del manifest["shared_profile"]
    else:
        manifest["shared_profile"] = binding
    assert {e["code"] for e in validate_payload(repository, "semantic-area", manifest)} == {"corpus.schema-invalid"}


def test_independent_shared_and_local_declaration_faults_are_reported_together(layout_package):
    repository, package = layout_package
    shared = package.parent / "shared-fields.profile.md"
    shared.write_text(shared.read_text().replace("EmptyEvidence: true", "EmptyEvidence: uncertain"))
    local = package / "representation-profile/system-context.template.md"
    local.write_text(local.read_text().replace("Type: string", "Type: unsupported", 1))
    errors = area_documents.validate_area_documents(repository, package)
    assert {e["location"]["path"] for e in errors if e["code"] == "corpus.profile-definition-invalid"} == {
        p.relative_to(repository).as_posix() for p in (shared, local)
    }


def test_unselected_shared_name_can_have_a_local_declaration(layout_package):
    repository, package = layout_package
    shared = package.parent / "shared-fields.profile.md"
    shared.write_text(shared.read_text() + "\n<!--\nShared toggle.\n\nType: boolean\n-->\n### release-note\n\ntrue\n")
    local = package / "representation-profile/system-context.template.md"
    local.write_text(local.read_text() + "\n<!--\nLocal text.\n\nType: string\n-->\n### release-note\n\nRegional rollout.\n")
    assert area_documents.validate_area_documents(repository, package) == []
