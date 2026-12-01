"""Qualify guidance and package selection against synthetic and shipped modelers.

These integration cases preserve release agreement, selected Area identity and
bounded reading; lifecycle suites own model, source and completion validation.
"""
import json
from pathlib import Path
import re
import shutil
import pytest
import yaml
from agent_tools.__main__ import main
from agent_tools.construction.context import GROUPS
from agent_tools.construction.guidance_context import GuidanceContext
from agent_tools.construction import guidance
from agent_tools.errors import ToolError
from tests.integration.compiler.compilation_support import compilation_inputs, validation_inputs
from tests.integration.runtime.support import repository, published_inputs, BRANCH
from tests.integration.runtime.modeler_support import package_publications
from tests.toolchain_test_support import shipped_modeler_reference


@pytest.fixture
def prepared_modeler(published_inputs, tmp_path, request):
    identity = getattr(request, "param", "compact")
    inputs = package_publications(published_inputs, (identity,))
    package = inputs.tooling / "modelers" / identity
    (package / "main.md").write_text("# Compact modeler\n\nRead AGENTS.md and the area manifests.\n")
    (package / "AGENTS.md").write_text("# Modeling instructions\n\nUse the selected area's declared resources.\n")
    config = package / guidance.CONFIG
    config.parent.mkdir(parents=True)
    stage = {"tooling": [], "modeler": ["main.md", "AGENTS.md"], "include_mode": False,
             "shared_areas": [], "area_resources": ["manifest", "profile"], "package_files": []}
    config.write_text(yaml.safe_dump({
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/agent-tools/guidance",
        "stages": {"discovery": stage, "authoring": stage},
    }))
    source = tmp_path / "source"
    source.mkdir()
    (source / "main.py").write_text("def run():\n    return 1\n")
    corpus = inputs.corpus / BRANCH / identity
    # These synthetic areas qualify package selection, not the shipped group's
    # semantic identities. Retain the aggregate boundary for this fixture.
    group = "compact" if identity == "compact" else "architecture"
    (corpus / "construction" / group).mkdir(parents=True)
    path = tmp_path / "input.yaml"
    path.write_text(yaml.safe_dump({
        "perspective_group": group, "modeler_root": str(package),
        "source": {"repository_path": str(source), "root": ".", "revision": "a" * 40,
                   "tree_id": "b" * 40, "display_label": "fixture"},
        "corpus": {"root": str(corpus)},
    }))
    return inputs, package, path

def test_guidance_resolves_modeler_root_alias_before_member_reads(prepared_modeler, tmp_path):
    _, package, path = prepared_modeler
    alias = tmp_path / "installed"
    alias.symlink_to(package.parent, target_is_directory=True)
    values = yaml.safe_load(path.read_text())
    values["modeler_root"] = str(alias / package.name)
    selected = GuidanceContext.from_values(values)
    assert selected.modeler.root == package.resolve()
    assert selected.area_root == package.resolve() / "semantic-areas"
    page = guidance.read(selected, stage="authoring")
    assert page["reading"]["segments"]
    assert all(not segment["path"].startswith("installed/") for segment in page["reading"]["segments"])


def test_guidance_default_reduces_pages_without_changing_text_or_file_reads(prepared_modeler, capsys):
    from agent_tools.files import encoded

    _, package, path = prepared_modeler
    content = "# Required instructions\n" + "Read each required obligation. é🙂\n" * 900
    (package / "main.md").write_bytes(content.encode("utf-8"))
    base = ["construction", "guidance", "--input", str(path), "--stage", "authoring",
            "--resource", str(package / "main.md")]
    counts, observed_pages = [], []
    for explicit, budget in [(False, 24000), (True, 24000), (True, 12000)]:
        cursor, parts, calls, pages = None, [], 0, []
        for _ in range(100):
            args = base + (["--max-bytes", str(budget)] if explicit else [])
            if cursor:
                args += ["--cursor", cursor]
            assert main(args) == 0
            value = json.loads(capsys.readouterr().out)
            pages.append(value)
            assert len((encoded(value) + "\n").encode()) <= budget
            parts.extend(s["text"] for s in value["reading"]["segments"])
            calls += 1
            if value["reading"]["complete"]:
                break
            cursor = value["reading"]["next_cursor"]
        else:
            pytest.fail(f"Guidance pagination did not finish: explicit={explicit}, budget={budget}")
        assert "".join(parts) == content
        counts.append(calls)
        observed_pages.append(pages)
    assert observed_pages[0] == observed_pages[1]
    assert counts[0] < counts[2]
    assert main(["files", "read", "--root", str(package), "main.md"]) == 0
    ordinary = json.loads(capsys.readouterr().out)
    assert len((encoded(ordinary) + "\n").encode()) <= 12000
    assert not ordinary["complete"]


@pytest.mark.parametrize("change,code", [
    ("reference", "corpus.modeler-mismatch"), ("revision", "corpus.modeler-mismatch"),
    ("missing-package", "corpus.modeler-unavailable"), ("relative-root", "invalid-input"),
    ("missing-reference", "invalid-input"), ("invalid-reference", "invalid-input"),
    ("unsupported-layout", "invalid-input"),
])
@pytest.mark.parametrize("loader", [GuidanceContext.load], ids=["guidance"])
def test_invocation_rejects_unusable_or_conflicting_selection_before_writes(prepared_modeler, change, code, loader):
    _, package, path = prepared_modeler
    value = yaml.safe_load(path.read_text())
    context_path = Path(value["corpus"]["root"]) / "model/corpus-context.yaml"
    context = yaml.safe_load(context_path.read_text())
    if change == "reference":
        value["modeler"] = {"id": "detailed", "revision": 1}
    elif change == "revision":
        manifest = package / "modeler.yaml"
        manifest.write_text(manifest.read_text().replace("revision: 1", "revision: 3"))
    elif change == "missing-package":
        value["modeler_root"] = str(package / "missing")
    elif change == "relative-root":
        value["modeler_root"] = "relative"
    elif change == "invalid-reference":
        context["modeler"]["revision"] = True
    elif change == "unsupported-layout":
        context["layout_version"] = "9.0.0"
    else:
        del context["modeler"]
    path.write_text(yaml.safe_dump(value))
    context_path.write_text(yaml.safe_dump(context))
    with pytest.raises(ToolError) as caught:
        loader(path)
    assert caught.value.code == code
    assert list((context_path.parent.parent / "construction/compact").iterdir()) == []

def test_invocation_does_not_read_a_context_symlink_outside_the_corpus(prepared_modeler, tmp_path):
    _, _, path = prepared_modeler
    value = yaml.safe_load(path.read_text())
    context = Path(value["corpus"]["root"]) / "model/corpus-context.yaml"
    outside = tmp_path / "outside-context.yaml"
    context.rename(outside)
    context.symlink_to(outside)
    with pytest.raises(ToolError) as caught:
        GuidanceContext.load(path)
    assert caught.value.code == "symlink-path"

def test_guidance_requires_the_package_phase_manifest(prepared_modeler):
    _, package, path = prepared_modeler
    (package / guidance.CONFIG).unlink()
    with pytest.raises(ToolError, match="invalid-yaml"):
        guidance.read(GuidanceContext.load(path), stage="authoring")


@pytest.mark.parametrize('external', [False, True])
def test_compact_bundle_reads_shared_guidance_without_a_detailed_installation(prepared_modeler, monkeypatch, external):
    inputs, package, path = prepared_modeler
    if external:
        package = package.rename(inputs.tooling.parent / 'external-compact')
        values = yaml.safe_load(path.read_text())
        values['modeler_root'] = str(package)
        path.write_text(yaml.safe_dump(values))
    shared_name = 'guidance/semantic-modeling-language.md'
    shared = inputs.tooling / shared_name
    shared.parent.mkdir(parents=True)
    shared.write_text((guidance.TOOLING / shared_name).read_text())
    config = package / guidance.CONFIG
    value = yaml.safe_load(config.read_text())
    value['stages']['authoring']['tooling'] = [shared_name]
    config.write_text(yaml.safe_dump(value))
    monkeypatch.setattr(guidance, 'TOOLING', inputs.tooling)
    invocation = GuidanceContext.load(path)
    paths, _, _ = guidance._resolve(invocation, 'authoring')
    assert shared in paths
    assert package / 'main.md' in paths
    assert not (inputs.tooling / 'modelers/detailed').exists()
    assert all('modelers/detailed' not in str(path) for path in paths)
    assert 'modelers/detailed' not in shared.read_text()
    result = guidance.read(invocation, stage='authoring', max_bytes=32768)
    expected_root = inputs.tooling.parent if external else inputs.tooling
    assert result['reading']['root'] == str(expected_root.resolve())
    assert any((Path(result['reading']['root']) / segment['path']) == shared.resolve()
               for segment in result['reading']['segments'])

def test_modeler_guidance_paths_cannot_escape_the_selected_package(prepared_modeler):
    _, package, path = prepared_modeler
    config = package / guidance.CONFIG
    value = yaml.safe_load(config.read_text())
    value['stages']['authoring']['modeler'] = ['../detailed/main.md']
    config.write_text(yaml.safe_dump(value))
    with pytest.raises(ToolError) as error:
        guidance._resolve(GuidanceContext.load(path), 'authoring')
    assert error.value.code == 'outside-root'

@pytest.fixture
def compact_workflow(tmp_path):
    """Prepare the shipped compact package and a fictional, bounded candidate."""
    import shutil

    root = Path(__file__).resolve().parents[3]
    package = tmp_path / "tooling/modelers/compact"
    shutil.copytree(root / "modelers/compact", package)
    source = tmp_path / "source"
    source.mkdir()
    fixture = package / "qualification/fixtures/parcel-desk"
    shutil.copy2(fixture / "desk.py", source / "desk.py")
    (source / "generated.py").write_text("# Generated fixture source\n")
    (source / "outside.py").write_text("# Outside the selected system\n")
    corpus = tmp_path / "candidate"
    shutil.copytree(fixture / "model", corpus / "model")
    (corpus / "construction/compact").mkdir(parents=True)
    # The source locator checker supports GitHub blob URLs. These test-only
    # identities exercise local resolution; they do not claim a publication.
    context = corpus / "model/corpus-context.yaml"
    context.write_text(context.read_text().replace(
        "https://example.invalid/parcel-desk", "https://github.com/fixture/parcel-desk"))
    value = {
        "perspective_group": "compact", "modeler_root": str(package),
        "modeler": shipped_modeler_reference(),
        "source": {"repository_path": str(source), "root": ".", "revision": "1" * 40,
                   "tree_id": "2" * 40, "display_label": "fictional fixture"},
        "corpus": {"root": str(corpus)},
    }
    path = corpus / "construction/compact/input.yaml"
    path.write_text(yaml.safe_dump(value))
    return GuidanceContext.load(path), path

def compact_group(compact_workflow, group):
    """Bind the real compact fixture to one group's separate record directory."""
    invocation, path = compact_workflow
    if group != "compact":
        value = yaml.safe_load(path.read_text())
        value["perspective_group"] = group
        path = Path(invocation.values["corpus"]["root"]) / "construction" / group / "input.yaml"
        path.parent.mkdir()
        path.write_text(yaml.safe_dump(value))
    return GuidanceContext.load(path), path

def test_compact_group_table_and_input_match_the_adapter(compact_workflow):
    invocation, _ = compact_workflow
    package = invocation.modeler.root
    workflow = (package / "workflows/system-model-construction/main.md").read_text()
    table = workflow.split("| Group | Semantic Area names, without `area:` | Required earlier groups |\n", 1)[1]
    rows = table.split("\n\n", 1)[0].splitlines()[1:]
    from continuous_assurance.model_lifecycle.workspace import GROUP_AREAS
    from agent_tools.model_lifecycle import records

    assert len(rows) == len(GROUPS)
    expected_inverse = {}
    for index, row in enumerate(rows):
        group_cell, areas_cell, earlier_cell = row.strip("|").split("|")
        group = re.findall(r"`([^`]+)`", group_cell)[0]
        selected, _ = compact_group(compact_workflow, group)
        assert group == GROUPS[index]
        areas = tuple(re.findall(r"`([^`]+)`", areas_cell))
        assert areas == selected.areas == GROUP_AREAS[group]
        expected_inverse.update({area: group for area in areas})
        assert tuple(re.findall(r"`([^`]+)`", earlier_cell)) == GROUPS[:index]
    assert records.AREA_GROUPS == expected_inverse
    import argparse
    from agent_tools.construction.context import TOOLING
    from agent_tools.model_lifecycle.command import add_command
    from continuous_assurance.yaml_loader import load_yaml

    common = load_yaml(TOOLING / "contracts/continuous-assurance/schemas/model-lifecycle-common.schema.yaml")
    inventory = load_yaml(TOOLING / "contracts/agent-tools/schemas/source-inventory.schema.yaml")
    guidance_schema = load_yaml(TOOLING / "contracts/agent-tools/schemas/guidance.schema.yaml")
    assert tuple(common["$defs"]["groups"]["items"]["enum"]) == GROUPS
    assert tuple(inventory["properties"]["group_selection"]["items"]["properties"]["groups"]["items"]["enum"]) == GROUPS
    assert tuple(guidance_schema["$defs"]["context"]["properties"]["group"]["enum"]) == (*GROUPS, "compact", None)
    commands = argparse.ArgumentParser().add_subparsers(dest="family")
    add_command(commands)
    operations = next(action.choices for action in commands.choices["lifecycle"]._actions if action.dest == "lifecycle_operation")
    assert next(action.choices for action in operations["inventory-query"]._actions if action.dest == "group") == GROUPS
    assert next(action.choices for action in operations["begin"]._actions if action.dest == "operation") == (*GROUPS, "reconciliation", "review", "maintenance")
    prepared = yaml.safe_load((package / "methodology/input.template.yaml").read_text())
    assert prepared["operation"] == "state-and-subsystem"
    assert prepared["exclusive"] is True
    assert not {"modeler", "source", "corpus"} & prepared.keys()

@pytest.mark.parametrize("stage", ["preparation", "discovery", "authoring", "reconciliation",
                                  "final-review"])
@pytest.mark.parametrize("group", ["compact", *GROUPS])
def test_compact_guidance_is_delivered_without_another_package(compact_workflow, monkeypatch, stage, group):
    import shutil

    invocation, _ = compact_group(compact_workflow, group)
    tooling = invocation.modeler.root.parents[1]
    root = Path(__file__).resolve().parents[3]
    for name in ("guidance", "contracts", "modelers/shared"):
        shutil.copytree(root / name, tooling / name)
    delivery = tooling / "apps/agent-tools/guidance-operations.md"
    delivery.parent.mkdir(parents=True)
    shutil.copy2(root / "apps/agent-tools/guidance-operations.md", delivery)
    shutil.copy2(root / "apps/agent-tools/model-lifecycle-operations.md", delivery.with_name("model-lifecycle-operations.md"))
    monkeypatch.setattr(guidance, "TOOLING", tooling)
    assert not (tooling / "modelers/detailed").exists()
    paths, areas, _ = guidance._resolve(invocation, stage)
    if stage == "discovery":
        assert tooling / "modelers/shared/system-model-completion.md" in paths
    assert {a["id"] for a in areas} == {"area:" + a for a in invocation.areas}
    delivered = set()
    cursor = None
    while True:
        response = guidance.read(invocation, stage=stage, max_bytes=32768, cursor=cursor)
        reading = response["reading"]
        delivered.update(Path(reading["root"]) / s["path"] for s in reading["segments"])
        cursor = reading["next_cursor"]
        if cursor is None:
            assert reading["complete"]
            break
    assert delivered == set(paths)
    assert all("modelers/detailed" not in str(p) for p in delivered)
    package = invocation.modeler.root
    assert package / "main.md" not in delivered
    assert package / "AGENTS.md" not in delivered
    if stage == "discovery":
        assert package / "workflows/system-model-construction/main.md" in delivered
        assert package / "methodology/main.md" in delivered
    assert response["modeler"] == invocation.modeler.reference
    for area in invocation.area_root.iterdir():
        if not area.is_dir():
            continue
        identity = yaml.safe_load((area / "manifest.yaml").read_text())["id"].removeprefix("area:")
        assert ((area / "manifest.yaml") in delivered) == (identity in invocation.areas)

@pytest.mark.parametrize("change", ["mode", "detailed"])
@pytest.mark.parametrize("group", ["compact", *GROUPS])
def test_compact_group_rejects_incompatible_invocation_before_writes(compact_workflow, change, group):
    invocation, path = compact_group(compact_workflow, group)
    value = yaml.safe_load(path.read_text())
    value["construction_mode"] = "bounded-survey"
    if change == "mode":
        value["construction_mode"] = "discovery-led"
    else:
        (Path(invocation.values["corpus"]["root"]) / "model/corpus-context.yaml").unlink()
        value["modeler"] = {"id": "detailed", "revision": 1}
        value["modeler_root"] = str(Path(__file__).resolve().parents[3] / "modelers/detailed")
    path.write_text(yaml.safe_dump(value))
    with pytest.raises(ToolError) as caught:
        GuidanceContext.load(path)
    assert caught.value.code == ("corpus.modeler-unavailable" if change == "detailed" else "invalid-input")
    assert sorted(p.name for p in path.parent.iterdir()) == ["input.yaml"]

@pytest.mark.parametrize("mode", ["direct-investigation", "discovery-led", None, ""])
def test_grouped_compact_rejects_detailed_or_invalid_modes_before_writes(compact_workflow, mode):
    invocation, path = compact_group(compact_workflow, "state-and-subsystem")
    value = yaml.safe_load(path.read_text())
    value["construction_mode"] = mode
    path.write_text(yaml.safe_dump(value))
    for loader in (GuidanceContext.load,):
        with pytest.raises(ToolError) as error:
            loader(path)
        assert error.value.code == "invalid-input"
        assert "bounded-survey" in str(error.value)
    assert sorted(p.name for p in path.parent.iterdir()) == ["input.yaml"]

@pytest.mark.parametrize("group", GROUPS)
def test_grouped_compact_uses_manifest_identities_after_directory_moves(compact_workflow, group):
    invocation, _ = compact_group(compact_workflow, group)
    expected = {
        "state-and-subsystem": {"state-management", "subsystem-design", "subsystem-interfaces"},
        "architecture": {"architecture"},
        "domain": {"domain"},
        "verification": {"verification"},
    }[group]
    for directory in invocation.area_root.iterdir():
        if directory.is_dir():
            directory.rename(directory.with_name("renamed-" + directory.name))
    assert set(invocation.areas) == expected
    paths, areas, _ = guidance._resolve(invocation, "authoring")
    assert {a["id"] for a in areas} == {"area:" + area for area in expected}
