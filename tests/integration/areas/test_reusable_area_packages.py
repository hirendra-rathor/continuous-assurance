"""Test maintained Semantic Area packages through their authored artifacts.

These package integration tests validate model/profile definitions, instantiate
their templates, and run manifest-bound source and graph policies plus the
packages' Rego tests. The compact modeler supplies the maintained packages and
qualifies populated accounts in test_compact_area_packages.py. Shared contract
examples exercise generic profile rules independently of modeler availability.
The Rego qualification command allows 30 seconds per test and 120 seconds for
the process because hosted CPUs can exceed OPA's five-second default. These
bounds apply to this behavioral suite, independently of product runtime limits.
"""

from copy import deepcopy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest
from tests.contract_test_support import write_manifest
from tests.integration.areas.reusable_area_support import selected_profile_sources, template_fixture

from continuous_assurance.contract_validation.corpus.facet_files import (
    validate_facet_files,
)
from continuous_assurance.contract_validation.policy_evaluation import evaluate_policies
from continuous_assurance.contract_validation.repository import area_documents
from continuous_assurance.contract_validation.repository.area_documents import (
    authored_template_targets,
    decode_template,
    validate_area_documents,
    project_model_definitions,
    local_source,
)
from continuous_assurance.contract_validation.repository.policy_bindings import (
    shared_policy_modules,
)
from tools.yaml_loader import load_yaml
from continuous_assurance.source_layouts import load_layout


AREA_ROOTS = [Path(__file__).resolve().parents[3] / "modelers" / name / "semantic-areas"
              for name in ("compact",)]
PACKAGES = sorted(path for root in AREA_ROOTS for path in root.glob("*/manifest.yaml"))


def test_maintained_package_inventory_is_nonempty():
    assert (
        PACKAGES
    ), "Expected maintained Semantic Area manifests under modelers/*/semantic-areas/."


@pytest.mark.parametrize(
    "manifest_text",
    [
        "policies: [{path: validation-policy/missing.rego}]\n",
        "policies: [unterminated\n",
        "id: area:missing-policies\n",
    ],
    ids=["missing-policy-file", "malformed-manifest", "missing-policies-key"],
)
def test_invalid_packages_do_not_abort_test_collection(
    repository, tmp_path, manifest_text
):
    # Collect an isolated copy so malformed fixture manifests never touch the
    # maintained package tree. Collection must discover paths without reading members.
    module = tmp_path / "tests/integration/areas/test_reusable_area_packages.py"
    module.parent.mkdir(parents=True)
    shutil.copyfile(__file__, module)
    manifest = tmp_path / "modelers/compact/semantic-areas/broken/manifest.yaml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(manifest_text, encoding="utf-8")
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(repository), *sys.path]
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", str(module)],
        cwd=tmp_path,
        env=environment,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "test_reusable_area_documents[broken]" in result.stdout


@pytest.mark.parametrize("manifest_path", PACKAGES, ids=lambda p: p.parent.name)
def test_reusable_area_documents(repository, manifest_path):
    assert validate_area_documents(repository, manifest_path.parent) == []


@pytest.fixture
def external_package(repository, tmp_path):
    original = repository / "modelers/compact/semantic-areas/architecture"
    manifest = load_yaml(original / "manifest.yaml")
    package = tmp_path / "external-areas/architecture"
    shutil.copytree(original, package)
    shared = manifest["shared_profile"]["path"]
    shutil.copyfile(original.parent / shared, package.parent / shared)
    return package, manifest


@pytest.mark.parametrize("alias", [False, True])
def test_external_package_and_shared_profile_validate(repository, external_package, tmp_path, alias):
    package, _ = external_package
    if alias:
        selected = tmp_path / "area-alias"
        selected.symlink_to(package, target_is_directory=True)
    else:
        selected = package
    assert validate_area_documents(repository, selected) == []


@pytest.mark.parametrize("fault,code", [
    ("manifest", "corpus.manifest-unreadable"),
    ("template-encoding", "corpus.template-structure-invalid"),
    ("escaping-model", "corpus.member-outside-package"),
])
def test_external_package_failures_are_diagnostics(repository, external_package, tmp_path, fault, code):
    package, manifest = external_package
    if fault == "manifest":
        (package / "manifest.yaml").write_text("broken: [")
    elif fault == "template-encoding":
        (package / manifest["templates"][0]["path"]).write_bytes(b"\xff")
    else:
        outside = tmp_path / "outside.md"
        outside.write_text("# Outside the package\n")
        model = package / manifest["model"]["path"]
        model.unlink()
        model.symlink_to(outside)
    errors = validate_area_documents(repository, package)
    assert code in {error["code"] for error in errors}
    if fault == "template-encoding":
        located = next(error for error in errors if error["code"] == code)
        assert located["location"]["repository"] == "repo:semantic-areas"
        assert located["location"]["path"] == "architecture/" + manifest["templates"][0]["path"]


@pytest.mark.parametrize("fault", ["empty-purpose", "undeclared-dependency"])
def test_package_rejects_shared_definition_faults(repository, external_package, fault):
    package, manifest = external_package
    if fault == "empty-purpose":
        model = package / manifest["model"]["path"]
        original = model.read_text()
        changed = re.sub(r"(?ms)(^## Purpose and Scope\n).*?(?=^## Competency Questions)", r"\1\n", original)
        assert changed != original
        model.write_text(changed)
    else:
        manifest["dependencies"] = []
        write_manifest(package, manifest)
    errors = validate_area_documents(repository, package)
    assert errors and {e["code"] for e in errors} == {"corpus.model-definition-invalid"}
    expected = "purpose and scope" if fault == "empty-purpose" else "declared dependency"
    assert any(expected in e["message"] for e in errors)
    assert all(e["location"]["path"] == "architecture/semantic-model.md" for e in errors)


@pytest.mark.parametrize("prefix", ["> ", "- "])
def test_package_title_ignores_nested_examples(repository, external_package, prefix):
    package, manifest = external_package
    model = package / manifest["model"]["path"]
    title, rest = model.read_text().split("\n", 1)
    model.write_text(title + "\n\n" + prefix + "# Example title\n\n" + rest)
    assert validate_area_documents(repository, package) == []


def test_package_resolves_template_links_once(repository, external_package, monkeypatch):
    from continuous_assurance.semantic_areas import profile_definitions

    package, _ = external_package
    original = profile_definitions.template_bindings
    calls = []

    def counted(*args, **kwargs):
        calls.append(args[0]["source"])
        return original(*args, **kwargs)

    monkeypatch.setattr(area_documents, "template_bindings", counted)
    monkeypatch.setattr(profile_definitions, "template_bindings", counted)
    assert validate_area_documents(repository, package) == []
    assert len(calls) == 1


@pytest.mark.parametrize("fault", ["unlisted-policy", "invalid-policy", "missing-template"])
def test_package_binding_faults_preserve_independent_document_checks(repository, external_package, fault):
    package, manifest = external_package
    if fault == "unlisted-policy":
        (package / "validation-policy/scratch.rego").write_text("package scratch\n")
        binding_code = "corpus.member-unlisted"
    elif fault == "invalid-policy":
        manifest["policies"][0]["entrypoint"] = "data.other.missing"
        write_manifest(package, manifest)
        binding_code = "corpus.policy-binding-invalid"
    else:
        (package / manifest["templates"][0]["path"]).unlink()
        binding_code = "corpus.member-unreadable"
    model = package / manifest["model"]["path"]
    model.write_text(re.sub(r"(?ms)(^## Purpose and Scope\n).*?(?=^## Competency Questions)", r"\1\n", model.read_text()))
    profile = package / manifest["profile"]["path"]
    profile.write_text(profile.read_text().replace("## Field Encoding", "## Changed"))
    template = package / manifest["templates"][1]["path"]
    template.write_text(template.read_text() + "\n# Duplicate title\n")
    errors = validate_area_documents(repository, package)
    assert {binding_code, "corpus.model-definition-invalid", "corpus.profile-structure-invalid",
            "corpus.profile-definition-invalid"} <= {error["code"] for error in errors}
    assert any(error.get("location", {}).get("path", "").endswith(template.name) for error in errors)
    assert not any("must name a captured manifest-bound" in error["message"] for error in errors)


@pytest.mark.parametrize("member", ["model", "profile"])
def test_missing_document_retains_independent_template_checks(repository, external_package, member):
    package, manifest = external_package
    (package / manifest[member]["path"]).unlink()
    template = package / manifest["templates"][0]["path"]
    if member == "model":
        template.write_text(template.read_text() + "\n# Duplicate title\n")
        code = "corpus.profile-definition-invalid"
    else:
        template.write_bytes(b"\xff")
        code = "corpus.template-structure-invalid"
    errors = validate_area_documents(repository, package)
    assert "corpus.member-unreadable" in {error["code"] for error in errors}
    assert any(error["code"] == code
               and error["location"]["path"].endswith(template.name) for error in errors)
    assert not any("require captured profile" in error["message"] for error in errors)


def test_duplicate_template_binding_preserves_its_independent_faults(repository, external_package):
    package, manifest = external_package
    binding = manifest["templates"][0]
    manifest["templates"].append(deepcopy(binding))
    write_manifest(package, manifest)
    template = package / binding["path"]
    template.write_text(template.read_text() + "\n# Duplicate title\n")
    errors = validate_area_documents(repository, package)
    assert any(e["code"] == "corpus.member-duplicate" for e in errors)
    assert any(e["code"] == "corpus.profile-definition-invalid"
               and e["location"]["path"].endswith(template.name) for e in errors)
    assert not any("must name a captured manifest-bound" in e["message"] for e in errors)


def test_rejected_facet_row_does_not_invent_section_order_faults(repository, tmp_path):
    package = tmp_path / "domain"
    original = repository / "modelers/compact/semantic-areas/domain"
    shutil.copytree(original, package)
    shutil.copyfile(original.parent / "shared-fields.profile.md", package.parent / "shared-fields.profile.md")
    model = package / "semantic-model.md"
    lines = model.read_text().splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith("| `domain:intentions` |"))
    cells = lines[index].split("|")
    header = next(line for line in lines if line.startswith("| Facet kind |"))
    boundary = [cell.strip() for cell in header.split("|")].index("Facet boundary")
    assert cells[boundary].strip()
    cells[boundary] = " "
    lines[index] = "|".join(cells)
    model.write_text("\n".join(lines) + "\n")
    errors = validate_area_documents(repository, package)
    assert len(errors) == 1
    assert "layout.value-invalid [facet-kinds]" in errors[0]["message"]
    assert errors[0]["location"]["span"]["start"]["line"] == index + 1


@pytest.mark.parametrize("manifest_text", ["broken: [", "id: area:architecture\n"])
def test_unusable_manifest_stops_dependent_document_capture(repository, external_package, monkeypatch, manifest_text):
    package, _ = external_package
    (package / "manifest.yaml").write_text(manifest_text)

    def forbidden_capture(*args, **kwargs):
        pytest.fail("An unusable manifest cannot supply document bindings.")

    monkeypatch.setattr(area_documents, "PackageSources", forbidden_capture)
    assert validate_area_documents(repository, package)


def test_missing_shared_profile_preserves_local_field_checks(repository, external_package):
    package, manifest = external_package
    (package.parent / manifest["shared_profile"]["path"]).unlink()
    template = package / manifest["templates"][0]["path"]
    template.write_text(template.read_text().replace("Type: string", "Type: unsupported", 1))
    errors = validate_area_documents(repository, package)
    assert any(error["code"] == "corpus.member-unreadable"
               and error["pointer"] == "/shared_profile" for error in errors)
    assert any(error["code"] == "corpus.profile-definition-invalid"
               and error["location"]["path"].endswith(template.name) for error in errors)
    assert not any("requires a captured shared profile" in error["message"] for error in errors)




@pytest.mark.parametrize(
    "mutation",
    [
        lambda s: s.replace("## Purpose and Scope", "## Other"),
        lambda s: s.replace("| Facet kind |", "| Kind |"),
        lambda s: s.replace("| Aspect kind |", "| Kind |", 1),
        lambda s: s.replace("| Question |", "| Prompt |"),
        lambda s: re.sub(r"`[a-z-]+:[a-z-]+`", "`other:context`", s, count=1),
    ],
)
@pytest.mark.parametrize("manifest_path", PACKAGES, ids=lambda p: p.parent.name)
def test_model_faults_return_no_partial_registry(repository, manifest_path, mutation):
    package = manifest_path.parent
    path = package / "semantic-model.md"
    text = path.read_text(encoding="utf-8")
    changed = mutation(text)
    assert changed != text, "The mutation must exercise the selected model."
    source = local_source(repository, path, text=changed)
    model, errors = project_model_definitions(
        repository, source, load_yaml(package / "manifest.yaml")["id"]
    )
    assert model is None
    assert {error["code"] for error in errors} <= {
        "corpus.model-structure-invalid",
        "corpus.model-definition-invalid",
    }
    assert errors


def test_unusable_model_input_stops_definition_projection(repository):
    model, errors = project_model_definitions(repository, {}, "area:unlisted")
    assert model is None
    assert {error["code"] for error in errors} == {"corpus.schema-invalid"}


@pytest.fixture(params=PACKAGES, ids=lambda path: path.parent.name)
def authored_package(repository, tmp_path, request):
    shutil.copytree(
        repository / "contracts/continuous-assurance",
        tmp_path / "contracts/continuous-assurance",
    )
    area_root = request.param.parent.parent
    shutil.copytree(area_root, tmp_path / area_root.relative_to(repository))
    return tmp_path, tmp_path / request.param.parent.relative_to(repository)


@pytest.mark.parametrize(
    "subject, mutation, code",
    [
        (
            "profile",
            lambda s: s.replace("## Field Encoding", "## Changed"),
            "profile-structure-invalid",
        ),
        (
            "profile",
            lambda s: s.replace("## Declaration Comments", "### Declaration Comments"),
            "profile-structure-invalid",
        ),
        (
            "profile",
            lambda s: s.replace("## Observed Section Layouts", "## Swap")
            .replace("## Value and Qualification Rules", "## Observed Section Layouts")
            .replace("## Swap", "## Value and Qualification Rules"),
            "profile-structure-invalid",
        ),
        (
            "profile",
            lambda s: s.replace(".template.md)", "-missing.template.md)", 1),
            "profile-definition-invalid",
        ),
        (
            "profile",
            lambda s: re.sub(r"(`[^`]+`)( \| \[)", "`other:facet`\\2", s, count=1),
            "profile-definition-invalid",
        ),
        (
            "template",
            lambda s: re.sub(
                r"^## [^\n]+", "## unknown-aspect", s, count=1, flags=re.M
            ),
            "profile-definition-invalid",
        ),
        (
            "template",
            lambda s: s + "\n# Another Facet\n",
            "profile-definition-invalid",
        ),
    ],
)
def test_profile_and_template_rejections(authored_package, subject, mutation, code):
    repository, package = authored_package
    manifest = load_yaml(package / "manifest.yaml")
    path = package / (
        manifest["profile"]["path"]
        if subject == "profile"
        else manifest["templates"][0]["path"]
    )
    original = path.read_text(encoding="utf-8")
    changed = mutation(original)
    assert changed != original
    path.write_text(changed, encoding="utf-8")
    errors = validate_area_documents(repository, package)
    assert "corpus." + code in {error["code"] for error in errors}


def test_document_faults_aggregate(authored_package):
    repository, package = authored_package
    model = package / "semantic-model.md"
    model.write_text(
        model.read_text(encoding="utf-8").replace("## Purpose and Scope", "## Changed"),
        encoding="utf-8",
    )
    profile = package / "representation-profile/main.md"
    profile.write_text(
        profile.read_text(encoding="utf-8").replace("## Field Encoding", "## Changed"),
        encoding="utf-8",
    )
    codes = {error["code"] for error in validate_area_documents(repository, package)}
    assert {
        "corpus.model-structure-invalid",
        "corpus.profile-structure-invalid",
    } <= codes


@pytest.mark.parametrize("suffix, complete", [(".md", True), (".mmd", False)])
def test_local_source_completeness_requires_a_document(tmp_path, suffix, complete):
    path = tmp_path / ("model" + suffix)
    path.write_text("# Model\n", encoding="utf-8")
    source = local_source(tmp_path, path)
    assert source["complete"] is complete
    assert len(source["documents"]) == int(complete)


def test_invalid_template_encoding_reports_each_unreadable_file(authored_package):
    repository, package = authored_package
    paths = [
        item["path"] for item in load_yaml(package / "manifest.yaml")["templates"][:2]
    ]
    for path in paths:
        (package / path).write_bytes(b"# Invalid UTF-8\n\xff")
    errors = validate_area_documents(repository, package)
    unreadable = [
        item for item in errors if item["message"].startswith("Cannot read template")
    ]
    assert len(unreadable) == len(paths)
    assert {item["code"] for item in unreadable} == {
        "corpus.template-structure-invalid"
    }
    for path in paths:
        assert any(path in item["message"] for item in unreadable)


@pytest.mark.parametrize(
    "target",
    [
        "./{name}",
        "../representation-profile/{name}",
        "{name}#facet",
        '{name} "Template title"',
    ],
)
def test_profile_links_resolve_bound_templates(authored_package, target):
    repository, package = authored_package
    manifest = load_yaml(package / "manifest.yaml")
    name = Path(manifest["templates"][0]["path"]).name
    profile = package / manifest["profile"]["path"]
    text = profile.read_text(encoding="utf-8")
    assert f"]({name})" in text
    profile.write_text(
        text.replace(f"]({name})", f"]({target.format(name=name)})"), encoding="utf-8"
    )
    assert validate_area_documents(repository, package) == []


@pytest.mark.parametrize(
    "target", ["https://example.org/{name}", "../../{name}", "missing-{name}"]
)
def test_unbound_template_links_retain_each_row_location(authored_package, target):
    repository, package = authored_package
    manifest = load_yaml(package / "manifest.yaml")
    profile = package / manifest["profile"]["path"]
    text = profile.read_text(encoding="utf-8")
    names = [Path(item["path"]).name for item in manifest["templates"][:3]]
    for name in names:
        text = text.replace(f"]({name})", f"]({target.format(name=name)})")
    profile.write_text(text, encoding="utf-8")
    errors = validate_area_documents(repository, package)
    links = [
        item for item in errors if item["message"].startswith("Facet template link ")
    ]
    assert len(links) == len(names)
    assert {item["code"] for item in links} == {"corpus.profile-definition-invalid"}
    assert len(errors) == len(links)
    assert {item["location"]["path"] for item in links} == {
        str(profile.relative_to(repository))
    }
    assert len({item["location"]["span"]["start"]["line"] for item in links}) == len(names)


def test_supporting_template_can_precede_facet_templates(authored_package):
    repository, package = authored_package
    # Supporting templates must preserve the Facet layouts' validation result.
    # An unfilled layout can lack claims required of a populated subject.
    baseline = template_fixture(repository, package)
    expected = evaluate_policies(repository, package, "graph", baseline["graph"])
    path = package / "representation-profile/review.template.md"
    path.write_text("# Review notes\n\nSupporting context.\n", encoding="utf-8")
    manifest_path = package / "manifest.yaml"
    manifest = load_yaml(manifest_path)
    manifest["templates"].insert(0, {"path": str(path.relative_to(package))})
    write_manifest(package, manifest)
    assert validate_area_documents(repository, package) == []
    fixture = template_fixture(repository, package)
    assert fixture["source"]["documents"][0]["source"]["path"].endswith(
        "review.template.md"
    )
    assert validate_facet_files(repository, fixture["graph"]) == []
    assert evaluate_policies(repository, package, "graph", fixture["graph"]) == expected


@pytest.mark.parametrize("manifest_path", PACKAGES, ids=lambda p: p.parent.name)
def test_structural_model_labels_and_plain_identities_use_shared_normalization(
    repository, manifest_path
):
    manifest = load_yaml(manifest_path)
    path = manifest_path.parent / manifest["model"]["path"]
    text = path.read_text(encoding="utf-8")
    profile_sources = selected_profile_sources(repository, manifest_path.parent, manifest)
    original, errors = project_model_definitions(
        repository,
        local_source(repository, path, text=text),
        manifest["id"],
        version="0.3.0",
        **profile_sources,
    )
    assert errors == []
    text = re.sub(r"`([a-z-]+:[a-z-]+)`", r"\1", text)
    assert "| Aspect kind | Meaning |" in text
    text = text.replace("| Aspect kind | Meaning |", "| ASPECT KIND | MEANING |")
    definitions, errors = project_model_definitions(
        repository,
        local_source(repository, path, text=text),
        manifest["id"],
        version="0.3.0",
        **profile_sources,
    )
    assert errors == []
    assert definitions.model.version == "0.3.0"
    assert original.facets
    assert definitions.facets == original.facets
    assert definitions.records == original.records
    assert all(
        record["location"]["path"] == str(path.relative_to(repository))
        for record in definitions.records
    )


def test_decoder_requires_authored_companion_reference_targets(authored_package):
    # This checks structural target existence for an Aspect reference. Narrower
    # semantic target restrictions belong to each area's populated policy tests.
    repository, package = authored_package
    corpus_layout = load_layout(repository, repository / "contracts/continuous-assurance/corpus-layout-release-resources.yaml")
    manifest = load_yaml(package / "manifest.yaml")
    sources = selected_profile_sources(repository, package, manifest)
    definitions, errors = project_model_definitions(
        repository, local_source(repository, package / "semantic-model.md"),
        manifest["id"], **sources,
    )
    assert errors == []
    area = manifest["id"].removeprefix("area:")
    paths = [package / item["path"] for item in manifest["templates"]]
    kinds = [f"{area}:{path.name.removesuffix('.template.md')}" for path in paths]
    source_kind, field = next(
        (kind, name) for kind, aspects in definitions.model.facets.items()
        for aspect in aspects.values() for name, definition in aspect.fields.items()
        if definition.type == "references" and definition.target in {None, "aspect"}
    )
    if len(kinds) < 2:
        pytest.skip("Companion-target mutation requires two different Facet templates.")
    source_path = paths[kinds.index(source_kind)]
    target_kind = next(kind for kind in kinds if kind != source_kind)
    target_path = paths[kinds.index(target_kind)]
    text = [re.sub(r"\{\{[a-z_]+\}\}", "example", p.read_text())
            for p in (source_path, target_path)]
    target_aspect = next(iter(definitions.model.facets[target_kind]))
    link = f"- [Companion](corpus:/{target_kind.replace(':', '/')}/example.md#{target_aspect})"
    # The source and target now get their reference field from the same authored file.
    shared = package.parent / manifest["shared_profile"]["path"]
    pattern = rf"(### {re.escape(field)}\n\n)None\."
    sample, replacements = re.subn(pattern, lambda match: match[1] + link, shared.read_text())
    assert replacements == 1
    sources["shared_document"] = local_source(repository, shared, text=sample)["documents"][0]
    definitions, errors = project_model_definitions(
        repository, local_source(repository, package / "semantic-model.md"),
        manifest["id"], **sources,
    )
    assert errors == []
    documents = [local_source(repository, p, text=body)["documents"][0]
                 for p, body in zip((source_path, target_path), text, strict=True)]
    _, errors = decode_template(documents[0], definitions, source_kind, corpus_layout=corpus_layout)
    assert {d["code"] for d in errors} == {"corpus.reference-unresolved"}
    targets = authored_template_targets(
        definitions.model, list(zip(documents, (source_kind, target_kind), strict=True)), corpus_layout=corpus_layout
    )
    _, errors = decode_template(
        documents[0], definitions, source_kind, authored_targets=targets, corpus_layout=corpus_layout,
    )
    assert errors == []
    omitted = local_source(repository, target_path, text="# Empty companion\n")["documents"][0]
    targets = authored_template_targets(
        definitions.model, [(documents[0], source_kind), (omitted, target_kind)], corpus_layout=corpus_layout
    )
    _, errors = decode_template(
        documents[0], definitions, source_kind, authored_targets=targets, corpus_layout=corpus_layout,
    )
    assert {d["code"] for d in errors} == {"corpus.reference-unresolved"}
    assert errors[0]["location"]["path"] == shared.relative_to(repository).as_posix()


def test_template_targets_are_indexed_once_per_validation(authored_package, monkeypatch):
    repository, package = authored_package
    calls = []
    original = area_documents.authored_template_targets

    def capture(model, templates, **kwargs):
        calls.append(len(templates))
        return original(model, templates, **kwargs)

    monkeypatch.setattr(area_documents, "authored_template_targets", capture)
    assert validate_area_documents(repository, package) == []
    assert calls == [len(load_yaml(package / "manifest.yaml")["templates"])]
