"""End-to-end qualification of the workspace preparation command.

Subprocesses use the editable installed package, real schemas and the compact
modeler from an unrelated working directory. The detailed reservation must fail
without creating content or substituting another package. Disposable filesystem roots cover
personal and shared storage, unverified worktrees, missing Git, dirty-source consent,
refusal of incomplete contexts, and retry after first-entry refusal. Command traps detect unexpected agent launches.
"""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.contract_validation.schemas import validate_payload
from tools.yaml_loader import load_yaml
from tests.lifecycle_test_support import git
from tests.toolchain_test_support import shipped_modeler_reference


TOOLING = Path(__file__).resolve().parents[3]


def arguments(source, modeler):
    return ["modeler", "workspace", "prepare", "--branch", "main", "--source-directory", str(source), "--source-scope", ".",
            "--modeler", modeler, "--corpus-id", "corpus:example", "--namespace", "example",
            "--system-id", "example:system", "--repository-id", "repo:example",
            "--system-title", "Example system", "--repository-title", "Example repository",
            "--repository-url", "urn:example:repository"]


def invoke(arguments, cwd, env=None):
    return subprocess.run([sys.executable, "-m", "continuous_assurance", *arguments],
                          cwd=cwd, env=env, capture_output=True, text=True, timeout=30)


def files(root):
    return {path.relative_to(root).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns)
            for path in root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("modeler", ["compact"])
@pytest.mark.parametrize("storage", ["ordinary", "dedicated"])
def test_public_command_prepares_and_reuses_operator_storage_without_git_or_modeling(tmp_path, modeler, storage):
    source = tmp_path / "source checkout"
    source.mkdir()
    (source / "source.py").write_text("print('current source')\n")
    before_source = files(source)
    root = tmp_path / "selected model"
    root.mkdir()
    if storage == "dedicated":
        git(root, "init", "-q")
    outside = tmp_path / "unrelated working directory"
    outside.mkdir()
    traps = tmp_path / "command traps"
    traps.mkdir()
    for name in ("codex", "claude"):
        trap = traps / name
        trap.write_text('#!/bin/sh\nprintf "unexpected invocation\\n" >> "$WORKSPACE_TRAP_LOG"\nexit 99\n')
        trap.chmod(0o755)
    log = tmp_path / "unexpected-command.log"
    env = {**os.environ, "PATH": str(traps), "WORKSPACE_TRAP_LOG": str(log)}
    command = [*arguments(source, modeler), "--model-directory", str(root)]
    completed = invoke(command, outside, env)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert completed.stderr == ""
    result = json.loads(completed.stdout)
    assert validate_payload(TOOLING, "workspace-preparation", result) == []
    assert result["model_root"] == str(root.resolve())
    assert result["source"]["repository_path"] == str(source.resolve())
    assert result["modeler"] == shipped_modeler_reference(modeler)
    assert Path(result["modeler_root"]) == TOOLING / "modelers" / modeler
    assert Path(result["area_root"]).is_dir()
    context = load_yaml(Path(result["context_path"]))
    assert context["layout_version"] == "0.8.0" and "perspective" not in context
    assert {name: (source / name).read_bytes() for name in before_source} == {
        name: value[0] for name, value in before_source.items()}
    (root / "construction").mkdir()
    (root / "construction/retained.md").write_text("Existing record\n")
    before_model = files(root)
    repeated = invoke(command, outside, env)
    assert repeated.returncode == 0, repeated.stdout + repeated.stderr
    assert json.loads(repeated.stdout) == {**result, "created": []}
    assert files(root) == before_model
    assert not log.exists()
    assert not (source / ".assurance").exists()


@pytest.mark.parametrize("extra", [(), ("--begin-construction", "worker", "--exclusive")],
                         ids=["prepare", "begin-construction"])
def test_context_without_a_layout_version_returns_rebuild_diagnostic(tmp_path, extra):
    source = tmp_path / "source"
    source.mkdir()
    metadata = tmp_path / "model-destination/model"
    metadata.mkdir(parents=True)
    context = {"schema": schema_id("corpus-context"), "corpus": "corpus:example",
               "namespace": "example", "system": "example:system",
               "modeled_system": [{"id": "example:system", "title": "Example", "repositories": ["repo:example"]}], "modeler": shipped_modeler_reference(), "documents": []}
    assert validate_payload(TOOLING, "corpus-context", context) == []
    (metadata / "corpus-context.yaml").write_text(json.dumps(context))
    before = files(source)

    result = invoke([*arguments(source, "compact"), "--model-directory", str(metadata.parent), "--accept-dirty", *extra], tmp_path)

    assert result.returncode == 1
    assert result.stderr == ""
    assert [d["code"] for d in json.loads(result.stdout)["diagnostics"]] == ["lifecycle.update-required"]
    assert files(source) == before


def test_non_git_source_requires_an_explicit_model_directory(tmp_path):
    completed = invoke(arguments(tmp_path, "compact"), tmp_path)
    assert completed.returncode == 1
    assert completed.stderr == ""
    result = json.loads(completed.stdout)
    assert validate_payload(TOOLING, "workspace-preparation", result) == []
    assert result["diagnostics"][0]["code"] == "corpus.workspace-unassociated"
    assert not (tmp_path / ".assurance").exists()


def test_workspace_commands_reject_a_worktree_missing_from_the_clones_records(tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    env = {**os.environ, "HOME": str(profile), "USERPROFILE": str(profile)}
    source = tmp_path / "source"
    git(tmp_path, "init", "-qb", "main", str(source))
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-qm", "Fixture")
    worktree = tmp_path / "feature"
    git(source, "worktree", "add", "--detach", str(worktree))
    prepared = invoke(arguments(source, "compact"), tmp_path, env)
    assert prepared.returncode == 0, prepared.stdout + prepared.stderr
    model = Path(json.loads(prepared.stdout)["model_root"])
    before_model = files(model)
    registry = profile / ".continuous-assurance" / "config.json"
    before_registry = registry.read_bytes()

    moved = worktree.rename(tmp_path / "moved")
    destination = tmp_path / "other-model"
    commands = [
        ["modeler", "workspace", "locate"],
        arguments(moved, "compact"),
        ["associate-model", str(destination)],
    ]
    for command in commands:
        result = invoke(command, moved, env)
        assert result.returncode == 1, result.stdout + result.stderr
        assert [d["code"] for d in json.loads(result.stdout)["diagnostics"]] == ["corpus.workspace-layout-unsupported"]
    assert registry.read_bytes() == before_registry
    assert files(model) == before_model
    assert not destination.exists()


@pytest.mark.parametrize("extra", [(), ("--begin-construction", "worker", "--exclusive")],
                         ids=["prepare", "begin-construction"])
def test_explicit_nested_source_is_rejected_before_model_creation(tmp_path, extra):
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-qb", "main")
    nested = source / "extracted-project"
    nested.mkdir()
    (nested / "source.py").write_text("print('archive contents')\n")
    destination = tmp_path / "model"
    before = files(source)
    result = invoke([*arguments(nested, "compact"), "--model-directory", str(destination), *extra], tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    diagnostic = json.loads(result.stdout)["diagnostics"][0]
    assert diagnostic["code"] == "corpus.workspace-input-invalid"
    assert "worktree root" in diagnostic["message"]
    assert files(source) == before and not destination.exists()


def test_git_checkout_with_unavailable_git_does_not_become_a_non_git_source(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-qb", "main")
    traps = tmp_path / "empty-path"
    traps.mkdir()
    destination = tmp_path / "model"
    result = invoke([*arguments(source, "compact"), "--model-directory", str(destination)], tmp_path,
                    {**os.environ, "PATH": str(traps)})
    assert result.returncode == 2, result.stdout + result.stderr
    diagnostic = json.loads(result.stdout)["diagnostics"][0]
    assert diagnostic["code"] == "corpus.workspace-tooling-invalid"
    assert "git" in diagnostic["message"].lower()
    assert not destination.exists()


def test_explicit_modeler_package_is_selected_from_an_unrelated_working_directory(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    installed = tmp_path / "installed compact modeler"
    (installed / "semantic-areas").mkdir(parents=True)
    (installed / "modeler.yaml").write_bytes((TOOLING / "modelers/compact/modeler.yaml").read_bytes())
    completed = invoke([*arguments(source, "compact"), "--modeler-root", str(installed), "--model-directory", str(tmp_path / "model")], tmp_path)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert json.loads(completed.stdout)["modeler_root"] == str(installed.resolve())


@pytest.mark.skipif(os.name == "nt", reason="Exercises the POSIX creation mask and mode bits")
@pytest.mark.parametrize("mask,expected", [(0o022, 0o644), (0o077, 0o600)])
def test_context_creation_honors_operator_umask_and_reuse_preserves_mode(tmp_path, mask, expected):
    source = tmp_path / "source"
    source.mkdir()
    # Change the process-wide mask only in the command's isolated subprocess.
    script = ("import os, sys; from continuous_assurance.cli import main; "
              "os.umask(int(sys.argv[1], 8)); raise SystemExit(main(sys.argv[2:]))")
    command = [sys.executable, "-c", script, oct(mask), *arguments(source, "compact"), "--model-directory", str(tmp_path / "model")]
    completed = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    context = Path(json.loads(completed.stdout)["context_path"])
    assert context.stat().st_mode & 0o777 == expected
    context.chmod(0o640)
    again = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert again.returncode == 0, again.stdout + again.stderr
    assert json.loads(again.stdout)["created"] == []
    assert context.stat().st_mode & 0o777 == 0o640


def test_detailed_selection_reports_unavailable_without_creating_content(tmp_path):
    root = tmp_path / ".assurance"
    root.mkdir()
    completed = invoke(arguments(tmp_path, "detailed"), tmp_path)
    assert completed.returncode == 1 and completed.stderr == ""
    result = json.loads(completed.stdout)
    assert validate_payload(TOOLING, "workspace-preparation", result) == []
    assert result["diagnostics"][0]["code"] == "corpus.modeler-unavailable"
    assert list(root.iterdir()) == []


def test_first_group_dirty_consent_precedes_workspace_creation(tmp_path):
    source = tmp_path / "source checkout"
    source.mkdir()
    subprocess.run(["git", "init", "-qb", "main", str(source)], check=True)
    (source / "worker.py").write_text("def run(): pass\n")
    args = [*arguments(source, "compact"), "--begin-construction", "worker", "--exclusive"]
    refused = invoke(args, tmp_path)
    assert refused.returncode == 1
    error = json.loads(refused.stdout)["diagnostics"][0]
    assert error["code"] == "lifecycle.dirty-consent-required" and "delete" in error["message"]
    assert not (source / ".assurance").exists()
    allowed = invoke([*args, "--accept-dirty"], tmp_path)
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr
    ready = json.loads(allowed.stdout)
    assert not validate_payload(TOOLING, "workspace-preparation", ready)
    model = Path(ready["model_root"])
    origin = load_yaml(model / "model/source.yaml")["binding"]["construction_source"]
    assert origin == {"kind": "git", "commit": None, "branch": "main", "dirty": True, "dirty_consent": True}
    assert ready["started"]["attempt"] == load_yaml(model / "state.yaml")["attempt"]["id"]


def test_ci_preflight_preserves_existing_files_and_allows_a_corrected_destination(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-qb", "main")
    selected = tmp_path / "selected-model"
    selected.mkdir()
    (selected / "operator.txt").write_text("preserve")
    args = [*arguments(source, "compact"), "--begin-construction", "worker", "--exclusive", "--model-directory"]
    result = invoke([*args, str(selected)], tmp_path)
    assert result.returncode == 1
    assert json.loads(result.stdout)["diagnostics"][0]["code"] == "corpus.workspace-context-invalid"
    assert (selected / "operator.txt").read_text() == "preserve"
    replacement = tmp_path / "replacement"
    result = invoke([*args, str(replacement)], tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (replacement / "state.yaml").is_file()
    assert not (source / ".assurance").exists()


def test_begin_construction_normalizes_malformed_existing_context(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "worker.py").write_text("source\n")
    args = [*arguments(source, "compact"), "--begin-construction", "worker", "--exclusive", "--model-directory", str(tmp_path / "model")]
    result = invoke(args, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    (tmp_path / "model/model/corpus-context.yaml").write_text("schema: [unclosed\n")
    before = files(source)
    result = invoke(args, tmp_path)
    assert result.returncode == 1 and result.stderr == ""
    assert json.loads(result.stdout)["diagnostics"][0]["code"] == "corpus.workspace-context-invalid"
    assert files(source) == before


def test_first_entry_readmits_source_and_retries_a_refused_start(tmp_path):
    from tests.contract_test_support import initialize_git_repository, run_git

    source = tmp_path / "source"
    source.mkdir()
    worker = source / "worker.py"
    worker.write_text("original\n")
    initialize_git_repository(source)
    args = arguments(source, "compact")
    prepared = invoke(args, tmp_path)
    assert prepared.returncode == 0, prepared.stdout
    model = Path(json.loads(prepared.stdout)["model_root"])
    worker.write_text("updated\n")
    run_git(source, "commit", "-qam", "Updated")
    target = run_git(source, "rev-parse", "HEAD")
    first = [*args, "--begin-construction", "worker", "--exclusive"]
    run_git(source, "update-index", "--assume-unchanged", "worker.py")
    refused = invoke(first, tmp_path)
    assert refused.returncode == 1
    assert json.loads(refused.stdout)["diagnostics"][0]["code"] == "corpus.source-index-flags"
    state = load_yaml(model / "state.yaml")
    assert state["last_invocation"]["outcome"] == "refused" and "attempt" not in state
    run_git(source, "update-index", "--no-assume-unchanged", "worker.py")
    started = invoke(first, tmp_path)
    assert started.returncode == 0, started.stdout
    binding = load_yaml(model / "model/source.yaml")["binding"]
    assert binding["target_commit"] == binding["construction_source"]["commit"] == target
    attempt = json.loads(started.stdout)["started"]["attempt"]
    rejected = invoke(first, tmp_path)
    assert json.loads(rejected.stdout)["diagnostics"][0]["code"] == "lifecycle.unfinished-operation"
    assert load_yaml(model / "state.yaml")["attempt"]["id"] == attempt

def test_prepare_preserves_a_context_created_during_publication(tmp_path, monkeypatch, capsys):
    from continuous_assurance.cli import main
    from continuous_assurance.model_workspace import paths

    source = tmp_path / "source"
    source.mkdir()
    metadata = tmp_path / "selected/model"
    metadata.mkdir(parents=True)
    publish = paths.atomic_write_at

    def simultaneous_create(parent, name, content, **options):
        if name == "corpus-context.yaml":
            (metadata / name).write_bytes(b"operator record")
        return publish(parent, name, content, **options)

    monkeypatch.setattr(paths, "atomic_write_at", simultaneous_create)
    assert main([*arguments(source, "compact"), "--model-directory", str(metadata.parent)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["diagnostics"][0]["code"] == "corpus.workspace-write-failed"
    assert (metadata / "corpus-context.yaml").read_bytes() == b"operator record"
    assert sorted(p.name for p in metadata.iterdir()) == ["corpus-context.yaml", "source.yaml"]


def test_creation_refuses_conflicting_source_identity_without_selecting_a_model(tmp_path):
    from continuous_assurance.model_workspace.registry import ca_home

    source = tmp_path / "flask"
    source.mkdir()
    git(source, "init", "-qb", "main")
    git(source, "remote", "add", "origin", "https://example.org/team/flask.git")
    destination = tmp_path / "team-model"
    args = [*arguments(source, "compact"), "--model-directory", str(destination),
            "--repository-url", "https://example.org/team/another.git"]
    registry = ca_home() / "config.json"
    before = registry.read_bytes() if registry.exists() else None
    refused = invoke(args, source)
    assert refused.returncode == 1, refused.stdout
    assert json.loads(refused.stdout)["diagnostics"][0]["code"] == "corpus.workspace-repository-mismatch"
    assert (registry.read_bytes() if registry.exists() else None) == before
    assert not destination.exists()
