"""Modeler resolution through capture, compilation and qualified snapshots.

These integration cases use bounded example areas and real shared Rego policies
for package isolation, including synthetic identities for the future modeler.
Area suites own individual modeling rules. No private corpus is used.
"""

from dataclasses import replace
import shutil

import pytest
import yaml

from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.corpus_snapshots import build_corpus, validate_snapshot
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_models import FileSelection


def packaged(inputs, identity="compact", revision=1):
    package = inputs.tooling / "modelers" / identity
    original = inputs.tooling / "modelers/compact"
    if package != original:
        original.rename(package)
    (package / "modeler.yaml").write_text(yaml.safe_dump({
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/modeler",
        "id": identity, "revision": revision,
    }))
    context_path = inputs.corpus / "corpus-context.yaml"
    context = yaml.safe_load(context_path.read_text())
    context.update(modeler={"id": identity, "revision": revision})
    context_path.write_text(yaml.safe_dump(context))
    inputs.commit()
    return package


def test_compact_package_compiles_without_another_area_supply(validation_inputs):
    inputs = validation_inputs
    package = packaged(inputs)
    assert not (inputs.tooling / "semantic-areas").exists()
    assert not (inputs.tooling / "modelers/detailed").exists()
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    expected = {"id": "compact", "revision": 1,
                "manifest": {"repository": "repo:modeler", "path": "modeler.yaml"}}
    assert result.snapshot.inputs["modeler"] == expected
    assert result.validation_result["inputs"]["modeler"] == expected
    assert result.graph_facts["inputs"]["modeler"] == expected
    assert result.snapshot.inputs["contexts"][0]["modeler"] == {"id": "compact", "revision": 1}
    for hazard in ("missing", "revision", "manifest"):
        payload = result.snapshot.to_payload()
        if hazard == "missing":
            del payload["inputs"]["modeler"]
        elif hazard == "revision":
            payload["inputs"]["modeler"]["revision"] = 2
        else:
            payload["inputs"]["modeler"]["manifest"]["path"] = "missing.yaml"
        faults = validate_snapshot(payload, tooling_root=inputs.tooling)
        assert any(d.get("pointer") == "/inputs/modeler" for d in faults), (hazard, faults)


@pytest.mark.parametrize("identity", ["compact", "detailed"])
def test_modeler_namespace_selects_definitions_with_the_same_local_ids(compilation_inputs, identity):
    inputs = compilation_inputs
    compact = packaged(inputs)
    detailed = inputs.tooling / "modelers/detailed"
    shutil.copytree(compact, detailed)
    manifest_path = detailed / "modeler.yaml"
    manifest = yaml.safe_load(manifest_path.read_text())
    manifest["id"] = "detailed"
    manifest_path.write_text(yaml.safe_dump(manifest))
    definitions = {}
    for package in (compact, detailed):
        model = package / "semantic-areas/domain/semantic-model.md"
        model.write_text(model.read_text().replace(
            "# Domain Semantic Model", f"# {package.name.title()} Domain Semantic Model", 1))
        definitions[package.name] = model.read_bytes()
    assert definitions["compact"] != definitions["detailed"]
    context_path = inputs.corpus / "corpus-context.yaml"
    context = yaml.safe_load(context_path.read_text())
    if context["modeler"]["id"] != identity:
        context["modeler"]["id"] = identity
        context_path.write_text(yaml.safe_dump(context))
        inputs.commit()

    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    assert loaded.complete, loaded.diagnostics
    assert loaded.modeler["id"] == identity
    assert {area.id for area in loaded.areas} == {"area:architecture", "area:domain"}
    captured = next(file for file in loaded.documents if file.source == FileSelection(
        "repo:semantic-areas", "domain/semantic-model.md"))
    assert captured.content == definitions[identity]


@pytest.mark.parametrize("fault,code", [
    ("missing", "corpus.modeler-unavailable"),
    ("revision", "corpus.modeler-mismatch"),
    ("identity", "corpus.modeler-mismatch"),
    ("manifest", "corpus.modeler-invalid"),
    ("internal-manifest-link", "corpus.modeler-invalid"),
    ("escaping-manifest-link", "corpus.modeler-invalid"),
    ("cyclic-manifest-link", "corpus.modeler-invalid"),
    ("escaping-areas", "corpus.modeler-invalid"),
    ("cyclic-root", "corpus.modeler-unavailable"),
])
def test_invalid_package_stops_before_area_or_corpus_members(compilation_inputs, fault, code):
    inputs = compilation_inputs
    package = packaged(inputs)
    manifest = package / "modeler.yaml"
    value = yaml.safe_load(manifest.read_text())
    if fault == "missing":
        manifest.unlink()
    elif fault.endswith("manifest-link"):
        target = package / "manifest-copy.yaml" if fault == "internal-manifest-link" else inputs.tooling / "manifest-copy.yaml"
        shutil.copyfile(manifest, target)
        manifest.unlink()
        manifest.symlink_to("modeler.yaml" if fault == "cyclic-manifest-link" else
                            target.name if fault == "internal-manifest-link" else target)
    elif fault == "cyclic-root":
        shutil.rmtree(package)
        package.symlink_to(package)
    elif fault == "escaping-areas":
        target = inputs.tooling / "outside"
        (package / "semantic-areas").rename(target)
        (package / "semantic-areas").symlink_to(target)
    else:
        if fault == "revision": value["revision"] = 2
        elif fault == "identity": value["id"] = "detailed"
        else: value["revision"] = True
        manifest.write_text(yaml.safe_dump(value))
    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    assert {d["code"] for d in loaded.diagnostics} == {code}
    assert not loaded.areas and not loaded.corpus_files


def test_packaged_area_release_is_not_overridden_by_another_area_supply(compilation_inputs):
    inputs = compilation_inputs
    package = packaged(inputs)
    shutil.copytree(package / "semantic-areas", inputs.tooling / "semantic-areas")
    path = package / "semantic-areas/architecture/manifest.yaml"
    value = yaml.safe_load(path.read_text())
    value["version"] = "9.0.0"
    path.write_text(yaml.safe_dump(value))
    result = inputs.run()
    assert not result.graph_facts["complete"]
    assert "corpus.area-selection-invalid" in {d["code"] for d in result.diagnostics}
    assert next(a for a in result.source_facts["inputs"]["areas"] if a["id"] == "area:architecture")["version"] == "9.0.0"


def test_mixed_contexts_do_not_share_the_area_namespace(compilation_inputs):
    inputs = compilation_inputs
    packaged(inputs)
    context = yaml.safe_load((inputs.corpus / "corpus-context.yaml").read_text())
    context["corpus"] = "corpus:other"
    context["modeler"]["id"] = "detailed"
    path = inputs.corpus / "other/corpus-context.yaml"
    path.parent.mkdir()
    path.write_text(yaml.safe_dump(context))
    inputs.commit()
    selection = replace(inputs.selection, systems=(*inputs.selection.systems,
                        FileSelection("repo:corpus", "other/corpus-context.yaml")))
    loaded = load_sources(selection, tooling_root=inputs.tooling)
    assert {d["code"] for d in loaded.diagnostics} == {"corpus.modeler-selection-invalid"}
    assert not loaded.areas and not loaded.corpus_files


def test_additional_registry_cannot_cross_package_boundary(compilation_inputs):
    inputs = compilation_inputs
    packaged(inputs)
    selection = replace(inputs.selection, registries=(FileSelection("repo:corpus", "extra.md"),))
    loaded = load_sources(selection, tooling_root=inputs.tooling)
    assert "corpus.modeler-selection-invalid" in {d["code"] for d in loaded.diagnostics}
    assert FileSelection("repo:corpus", "extra.md") not in loaded.registries
