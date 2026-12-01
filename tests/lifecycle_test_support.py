"""Prepared source/model fixtures, Git setup, YAML writing, and generic handoffs.

Agent Tools, shared runtime, Design Explorer, and MCP integration tests share these
helpers. YAML writers emit explicit values from shared fixture containers.
The prepare_model helper binds a committed source fixture to a real
compact-modeler corpus; the generic handoff does not qualify modeling quality.
"""
import json
import subprocess
import pytest
import yaml

def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def register_fixture(source, model=None):
    """Register a disposable model so a test can supply its own captured or malformed contents."""
    from continuous_assurance.model_workspace.registry import registration
    source.mkdir(parents=True, exist_ok=True)
    if not (source / ".git").exists():
        git(source, "init", "-qb", "main")
    with registration(source, model, associate=model is not None) as selection:
        selection.model.mkdir(parents=True, exist_ok=True)
    return selection.model


def private_receipts(monkeypatch, directory):
    """Select an isolated receipt authority for a workspace already opened by the fixture."""
    monkeypatch.setattr("continuous_assurance.model_lifecycle.local_validation.ca_home", lambda: directory)


def commit_submodule(root, source, path="vendor/lib"):
    """Add a real local submodule without staging the fixture's model storage."""
    source.mkdir()
    git(source, "init", "-qb", "main")
    (source / "library.py").write_text("def library(): return 1\n")
    git(source, "add", "library.py")
    identity = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    git(source, *identity, "commit", "-qm", "Library")
    git(root, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(source), path)
    git(root, *identity, "commit", "-qm", "Add library", "--", ".gitmodules", path)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(json.loads(json.dumps(value)), sort_keys=False))


HANDOFF = """# Construction handoff

## Outcome
The bounded questions below have been examined.

## Basis
Current source and selected releases are recorded in state.yaml.

## Coverage
### Declared subject scope
| Required subject | Area and kind | Supporting source | Required question | Disposition |
| --- | --- | --- | --- | --- |
| Execution | Subsystem Design / Component | main.py | Which operation runs? | Examined: main executes once. |

### Examined behavior and limits
The capability traversal follows main.py through execution to completion.
Only the fixture operation is in scope.

## Validation
Current deterministic checks are in [validation.yaml](.assurance/validation.yaml).

## Unresolved Findings
No unresolved findings within the stated boundary.
"""


def prepare_model(tmp_path):
    import re
    import shutil
    from types import SimpleNamespace
    from agent_tools.construction.context import TOOLING
    from agent_tools.model_lifecycle import inventory
    from tools.yaml_loader import load_yaml

    fixture = TOOLING / "modelers/compact/qualification/fixtures/parcel-desk"
    source = tmp_path / "source"
    source.mkdir()
    shutil.copy2(fixture / "desk.py", source / "desk.py")
    git(source, "init", "-qb", "main")
    git(source, "add", ".")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source")
    commit = git(source, "rev-parse", "HEAD")
    root = tmp_path / "assurance-model"
    shutil.copytree(fixture / "model", root / "model")
    context = load_yaml(root / "model/corpus-context.yaml")
    reference = load_yaml(TOOLING / "modelers/compact/modeler.yaml")
    context.update(layout_version="0.8.0", modeler={k: reference[k] for k in ("id", "revision")})
    repository = load_yaml(root / "model/source.yaml")["repository"][0]
    repository.update(name="source", title="Parcel Desk source")
    anchors = load_yaml(root / "model/source-references.yaml")["source_reference"]
    for anchor in anchors:
        start, end = map(int, re.search(r"#L(\d+)-L(\d+)", anchor.pop("uri")).groups())
        anchor.pop("revision")
        anchor.update(source="local-files", repository=repository["id"], path="desk.py", lines={"start": start, "end": end})
    write(root / "model/corpus-context.yaml", context)
    write(root / "model/source.yaml", {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/model-source", "repository": [repository],
        "binding": {"repository": repository["id"], "branch": "main", "scope": ".", "target_commit": commit}})
    write(root / "model/source-references.yaml", {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-references", "source_reference": anchors})
    policy = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [
        {"directories": ["."], "kind": "regular-file", "category": "production-source", "classification_basis": "Fixture runtime and checks",
         "selection": "included", "selection_reason": "All executable fixture content"}]}
    from continuous_assurance.model_workspace import associate_model
    associate_model(source, root, tooling_root=TOOLING)
    return SimpleNamespace(source=source, root=root, commit=commit, policy=policy)


@pytest.fixture
def ready_model(tmp_path):
    return prepare_model(tmp_path)


def finish_group(model, group, *, reference_path=None):
    from agent_tools.model_lifecycle.lifecycle import Lifecycle
    from tools.yaml_loader import load_yaml

    tool = Lifecycle(model.source, exclusive=True, model_directory=model.root)
    attempt = tool.begin(group, producer={"id": "author"}, method={"id": "compact/" + group})["attempt"]
    if reference_path is not None:
        from agent_tools.model_lifecycle.references import update
        for reference in tool.workspace.context["source_reference"]:
            lines = reference["lines"]
            update(tool, attempt, path=reference_path, identity=reference["id"],
                   start=lines["start"], end=lines["end"])
    record = model.root / tool.state["attempt"]["record"]
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(HANDOFF)
    tool.refresh_inventory(attempt, model.policy)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Continue the next stage.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    assert result["outcome"] == "complete", load_yaml(model.root / "validation.yaml")
    return tool
