"""Public structural authoring API and CLI against committed local inputs."""

from copy import deepcopy
from dataclasses import replace
import json
import subprocess
import sys

import pytest
import yaml

from continuous_assurance.cli import main
from continuous_assurance.contract_validation.corpus.authoring import check_corpus
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import RepositorySelection, SourceSelection

from tests.integration.corpus_cli.authoring_support import (
    area_options, authoring_inputs, command, make_repository,
)


def selection(root, resources, **kwargs):
    return SourceSelection(
        (RepositorySelection("repo:corpus", root),),
        area_root=resources / "semantic-areas",
        systems=(FileSelection("repo:corpus", "corpus-context.yaml"),),
        **kwargs,
    )


def commit(git):
    git("add", ".")
    git("commit", "-m", "Change test input")


def test_api_returns_typed_declarations_and_captured_context(
    authoring_inputs, tooling_root
):
    root, _, resources = authoring_inputs
    request = selection(root, resources)
    result = check_corpus(request, tooling_root=resources)
    assert result.validation_result["diagnostics"] == []
    assert result.source_facts["complete"]
    assert result.source_facts["inputs"] == result.validation_result["inputs"]
    assert validate_payload(tooling_root, "source-facts", result.source_facts) == []
    assert len(result.source_facts["metadata"]) == 3
    assert {d.value["form"] for d in result.declarations} == {
        "node",
        "facet",
        "aspect",
        "relationship",
    }
    for declaration in result.declarations:
        assert (
            validate_payload(
                tooling_root,
                "corpus-common",
                declaration.value,
                definition="declaration",
            )
            == []
        )
    assert (
        check_corpus(
            request, tooling_root=resources
        )
        == result
    )
    original = deepcopy(result.source_facts)
    allocation = next(
        d
        for d in result.declarations
        if d.value.get("aspect_kind")
        == "architecture:subsystem:responsibility-allocation"
    )
    assert allocation.value["content"]["responsibilities"]["_rows"][1][
        "source-support"
    ] == {"$ref": "demo:evidence/design"}
    assert allocation.locations["/content/responsibilities/_rows/1/source-support"][
        "span"
    ]["start"]["line"] == next(
        i
        for i, line in enumerate(
            (root / "architecture/subsystem/queue.md").read_text().splitlines(), 1
        )
        if line.startswith("| Report overload.")
    )
    assert original == result.source_facts


def test_independent_input_and_field_errors_have_locations(authoring_inputs):
    root, git, resources = authoring_inputs
    path = root / "domain/lifecycle/work-retry.md"
    path.write_text(
        path.read_text().replace("false", "maybe").replace("### Trigger", "### Unknown")
    )
    bad = root / "architecture/subsystem/broken.md"
    bad.write_bytes(b"\xff")
    commit(git)
    result = command(
        root,
        *area_options(resources),
        "--file",
        "missing.md",
        "--file",
        "../outside.md",
        "--file",
        "architecture/subsystem/broken.md",
        "--file",
        "domain/lifecycle/work-retry.md",
        "--format",
        "json",
        resources=resources,
    )
    assert result.returncode == 1
    errors = json.loads(result.stdout)["diagnostics"]
    codes = {e["code"] for e in errors}
    assert {
        "corpus.source-unavailable",
        "corpus.input-path-invalid",
        "corpus.markdown-unusable",
        "corpus.field-value-invalid",
        "corpus.field-unknown",
        "corpus.field-required",
    } <= codes
    terminal = next(e for e in errors if e["pointer"] == "/content/terminal")
    assert terminal["location"]["path"] == "domain/lifecycle/work-retry.md"
    text = command(root, *area_options(resources), resources=resources)
    assert "error [corpus.field-value-invalid]" in text.stdout


def test_historical_revision_is_rejected_when_not_checked_out(authoring_inputs):
    root, git, resources = authoring_inputs
    before = git("rev-parse", "HEAD")
    (root / "corpus-context.yaml").write_text("invalid: [\n")
    commit(git)
    assert command(root, *area_options(resources), resources=resources).returncode == 1
    assert (
        command(
            root, *area_options(resources), "--revision", before, resources=resources
        ).returncode
        == 1
    )
    missing = command(
        root,
        *area_options(resources),
        "--revision",
        "unavailable",
        "--format",
        "json",
        resources=resources,
    )
    assert missing.returncode == 1
    assert "corpus.revision-unavailable" in {
        e["code"] for e in json.loads(missing.stdout)["diagnostics"]
    }


def test_current_tooling_models_and_schemas_are_observed(authoring_inputs):
    root, _, resources = authoring_inputs
    model = resources / "modelers/compact/semantic-areas/domain/semantic-model.md"
    model.write_text(
        model.read_text().replace("| Aspect kind |", "| Unsupported kind |")
    )
    result = command(root, *area_options(resources), "--format", "json", resources=resources)
    assert result.returncode == 1
    assert "corpus.model-definition-invalid" in {
        e["code"] for e in json.loads(result.stdout)["diagnostics"]
    }
    schema = (
        resources / "contracts/continuous-assurance/schemas/corpus-common.schema.yaml"
    )
    schema.write_text("invalid: [\n")
    result = command(root, *area_options(resources), resources=resources)
    assert result.returncode == 2 and result.stdout == ""
    assert "Cannot run authoring checks" in result.stderr


def test_area_lookup_uses_tooling_resources(authoring_inputs, tmp_path):
    root, _, resources = authoring_inputs
    decoy = tmp_path / "semantic-areas/architecture/manifest.yaml"
    decoy.parent.mkdir(parents=True)
    decoy.write_text("invalid: [\n")
    assert (
        command(root, *area_options(resources), cwd=tmp_path, resources=resources).returncode
        == 0
    )


def test_perspective_must_match_selected_area_version(authoring_inputs):
    root, git, resources = authoring_inputs
    manifest = resources / "modelers/compact/semantic-areas/architecture/manifest.yaml"
    manifest.write_text(
        manifest.read_text().replace("\nversion: 0.2.1", "\nversion: 0.3.0")
    )
    result = command(root, *area_options(resources), "--format", "json", resources=resources)
    assert result.returncode == 1
    assert "selected Semantic Area release" in result.stdout
    context = root / "corpus-context.yaml"
    value = yaml.safe_load(context.read_text())
    next(n for n in value["perspective"] if n["id"] == "queue-system:architecture")[
        "version"
    ] = "0.3.0"
    context.write_text(yaml.safe_dump(value))
    commit(git)
    assert command(root, *area_options(resources), resources=resources).returncode == 0


@pytest.mark.parametrize("explicit", [False, True])
def test_selected_layout_rejects_supporting_documents(
    authoring_inputs, explicit
):
    root, git, resources = authoring_inputs
    path = "notes/My análisis.md"
    note = root / path
    note.parent.mkdir()
    note.write_text("# Notes\n")
    context = root / "corpus-context.yaml"
    value = yaml.safe_load(context.read_text())
    value["documents"] = [{"path": path, "role": "supporting"}]
    context.write_text(yaml.safe_dump(value))
    commit(git)
    args = ["--file", path] if explicit else []
    result = command(root, *area_options(resources), *args, resources=resources)
    assert result.returncode == 1
    assert "expected to be empty" in result.stdout


def test_unknown_modeling_paths_are_diagnosed(authoring_inputs):
    root, git, resources = authoring_inputs
    (root / "unassigned.md").write_text("# Unassigned\n")
    commit(git)
    result = command(root, *area_options(resources), "--format", "json", resources=resources)
    assert result.returncode == 1
    assert "layout.unexpected-entry" in result.stdout


def test_nested_system_root_anchors_corpus_references(authoring_inputs):
    root, git, resources = authoring_inputs
    nested = root / "systems/queue"
    nested.mkdir(parents=True)
    for name in ["architecture", "domain", "corpus-context.yaml", "source.yaml", "source-references.yaml"]:
        (root / name).rename(nested / name)
    loose = root / "notes/loose.md"
    loose.parent.mkdir()
    loose.write_text("# Outside the selected system\n")
    commit(git)
    result = command(
        root,
        *area_options(resources),
        "--system",
        "systems/queue/corpus-context.yaml",
        "--format",
        "json",
        resources=resources,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert all(
        f["path"].startswith("systems/queue/")
        for f in json.loads(result.stdout)["scope"]["files"]
    )
    assert "notes/loose.md" not in {
        f["path"] for f in json.loads(result.stdout)["scope"]["files"]
    }


def test_usage_and_unusable_setup_have_distinct_exit_status(
    authoring_inputs, tmp_path, capsys
):
    with pytest.raises(SystemExit) as error:
        main(["check"])
    assert error.value.code == 2
    capsys.readouterr()
    root, _, _ = authoring_inputs
    assert (
        main(
            ["check", "--corpus-root", str(root), "--format", "json"],
            tooling_root=tmp_path,
        )
        == 2
    )
    output = capsys.readouterr()
    assert (
        not output.out
        and "Cannot run authoring checks" in output.err
        and "Traceback" not in output.err
    )


def test_missing_git_is_an_authoring_setup_failure(
    authoring_inputs, monkeypatch, capsys
):
    root, _, resources = authoring_inputs
    monkeypatch.setenv("PATH", "")
    assert main(["check", "--corpus-root", str(root)], tooling_root=resources) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "Cannot execute Git" in output.err


@pytest.mark.parametrize("subcommand", ["check", "validate", "validate-model"])
@pytest.mark.parametrize(
    "arguments",
    [
        ("--area-revision", "HEAD"),
        ("--area", "area:architecture"),
        ("--area", "area:domain", "--area", "area:architecture"),
        ("--area", "area:architecture", "0.1.0", "custom/manifest.yaml"),
    ],
)
def test_removed_area_arguments_are_usage_errors(tmp_path, capsys, subcommand, arguments):
    with pytest.raises(SystemExit) as caught:
        main([subcommand, "--corpus-root", str(tmp_path / "missing-corpus"), *arguments])
    assert caught.value.code == 2
    output = capsys.readouterr()
    assert output.out == "" and "unrecognized arguments" in output.err


@pytest.mark.parametrize("subcommand", ["check", "validate", "validate-model"])
@pytest.mark.parametrize("path", [
    "./corpus-context.yaml", "../x.yaml", "/abs.yaml", "a//b.yaml", "",
])
def test_noncanonical_system_paths_are_usage_errors(tmp_path, capsys, subcommand, path):
    with pytest.raises(SystemExit) as caught:
        main([subcommand, "--corpus-root", str(tmp_path / "missing-corpus"), "--system", path])
    assert caught.value.code == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "argument --system: Invalid repository-relative path" in output.err
    assert repr(path) in output.err
    assert "Traceback" not in output.err


def test_product_help_lists_public_commands(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "continuous_assurance", "--help"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0
    assert all(command in result.stdout for command in ("check", "validate-model", "modeler"))
    assert "validate-files" not in result.stdout and "workspace" not in result.stdout


@pytest.mark.parametrize("command", ["validate-files", "workspace"])
def test_removed_command_aliases_are_usage_errors(tmp_path, command):
    result = subprocess.run(
        [sys.executable, "-m", "continuous_assurance", command, "--help"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert f"Unknown command: {command}" in result.stderr


@pytest.mark.parametrize("binding", ["absent", "symlink", "wrong-name", "missing"])
def test_bad_system_binding_stops_member_interpretation(
    authoring_inputs, make_repository, binding
):
    root, _, resources = authoring_inputs
    other, git = make_repository(
        "other", {"outside.md": "# Outside\n", "real/context.yaml": "# Context\n"}
    )
    inputs = selection(root, resources)
    systems = inputs.systems
    if binding != "absent":
        path = {
            "symlink": "corpus-context.yaml",
            "wrong-name": "real/context.yaml",
            "missing": "missing/corpus-context.yaml",
        }[binding]
        if binding == "symlink":
            (other / path).symlink_to("real/context.yaml")
            commit(git)
        systems += (FileSelection("repo:other", path),)
    inputs = replace(
        inputs,
        repositories=(*inputs.repositories, RepositorySelection("repo:other", other)),
        systems=systems,
    )
    result = check_corpus(inputs, tooling_root=resources)
    codes = {e["code"] for e in result.validation_result["diagnostics"]}
    assert ("corpus.source-unavailable" if binding == "missing" else "corpus.context-invalid") in codes
    assert "corpus.source-facts-invalid" not in codes
    assert result.source_facts["complete"] is False
    assert {
        "repository": "repo:other",
        "path": "outside.md",
    } not in result.validation_result["scope"]["files"]
    assert result.validation_result["scope"]["perspectives"] == [
        "queue-system:architecture",
        "queue-system:domain",
    ]
    assert any(
        d.value.get("aspect_kind") == "architecture:subsystem:boundary"
        for d in result.declarations
    )
    explicit = replace(
        inputs,
        repositories=(
            inputs.repositories[0],
            RepositorySelection("repo:other", other, files=("outside.md",)),
        ),
    )
    report = check_corpus(explicit, tooling_root=resources).validation_result
    assert {"repository": "repo:other", "path": "outside.md"} not in report["scope"][
        "files"
    ]
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
