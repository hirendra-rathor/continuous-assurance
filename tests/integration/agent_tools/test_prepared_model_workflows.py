"""Integrate prepared modeling workflows with shared inventory and guidance.

Real package resources and temporary source trees establish preparation, fixed
record ownership, repository-relative membership and instruction delivery. This
suite does not claim semantic completion; Job Runner owns that qualification.
"""
from pathlib import Path
import shutil

import pytest
import yaml

from agent_tools.construction import guidance
from agent_tools.construction.guidance_context import GuidanceContext
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from agent_tools.model_lifecycle import inventory
from continuous_assurance.model_workspace import prepare_workspace
from continuous_assurance.repository_files import InputError

TOOLING = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("arrangement", ["directory", "dedicated"])
def test_prepared_template_delivers_guidance_and_shared_membership(tmp_path, arrangement):
    source = tmp_path / "source"
    scope = source / "src"
    scope.mkdir(parents=True)
    for name in ("current.py", "untracked.py", "ignored.py"):
        (scope / name).write_text("def run(): return 1\n")
    (source / "outside.py").write_text("Outside selected scope\n")
    (source / ".gitignore").write_text("src/ignored.py\n")
    nested = scope / "nested"
    (nested / ".git").mkdir(parents=True)
    (nested / "library.py").write_text("nested repository\n")
    selected = tmp_path / "selected-model"
    selected.mkdir()
    if arrangement == "dedicated":
        (selected / ".git").mkdir()
    ready = prepare_workspace(source, source_scope="src", modeler="compact", branch="main",
        corpus_id="corpus:fixture", namespace="fixture", system_id="fixture:system",
        repository_id="repo:fixture", tooling_root=TOOLING, model_directory=selected)
    assert ready["created"] == ["model", "model/source.yaml", "model/corpus-context.yaml"]
    template = yaml.safe_load((Path(ready["modeler_root"]) / "methodology/input.template.yaml").read_text())
    assert "source" not in template and "corpus" not in template
    tool = Lifecycle(source, exclusive=True, model_directory=selected)
    result = tool.begin("state-and-subsystem", producer={"id": "fixture"}, method={"id": "compact/state-and-subsystem"}, local=True)
    policy = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [{
        "directories": ["src"], "kind": "regular-file", "category": "production-source",
        "classification_basis": "Selected local fixture", "selection": "included", "selection_reason": "Declared local scope"}]}
    assert tool.refresh_inventory(result["attempt"], policy)["enumeration_complete"]
    saved = yaml.safe_load((selected / "source-inventory.yaml").read_text())
    observed = tool.expand_inventory(saved, tool.state["attempt"]["entry"], tool.basis()["resources"])
    assert {e["path"] for e in observed["files"]} == {"src/current.py", "src/untracked.py", "src/ignored.py"}
    assert observed["boundaries"] == [{"path": "src/nested", "disposition": "excluded", "reason": "Nested repository boundary."}]
    assert all("analysis" not in e for e in observed["files"])
    assert not (selected / "construction/state-and-subsystem/input.yaml").exists()
    package = Path(ready["modeler_root"])
    context = GuidanceContext.from_package(package, group="state-and-subsystem")
    for phase in ("preparation", "discovery", "authoring", "reconciliation", "final-review"):
        paths, _, _ = guidance._resolve(context, phase)
        assert TOOLING / "modelers/shared/model-lifecycle.md" in paths
        assert TOOLING / "apps/agent-tools/model-lifecycle-operations.md" in paths
        assert all(path.is_file() for path in paths)
    before = (selected / "state.yaml").read_bytes()
    copied = tmp_path / "other-package"
    shutil.copytree(package, copied)
    manifest = copied / "modeler.yaml"
    value = yaml.safe_load(manifest.read_text())
    value["revision"] += 1
    manifest.write_text(yaml.safe_dump(value))
    with pytest.raises(InputError, match="revision"):
        Lifecycle(source, exclusive=True, modeler_root=copied, model_directory=selected)
    assert (selected / "state.yaml").read_bytes() == before
