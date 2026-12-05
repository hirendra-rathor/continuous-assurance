"""Check bounded package guidance, selector containment and release agreement.

These unit tests exercise the guidance readers with shipped and temporary
packages. The model lifecycle suite covers workflow records and completion checks.
"""
from pathlib import Path
from copy import deepcopy
import pytest
import yaml
from agent_tools.construction.context import TOOLING
from agent_tools.construction.guidance_context import GuidanceContext
from agent_tools.errors import ToolError
from tests.toolchain_test_support import shipped_modeler_reference


@pytest.fixture
def guidance_roots(invocation, tmp_path, monkeypatch):
    from dataclasses import replace
    from agent_tools.construction import guidance
    from continuous_assurance.model_lifecycle.workspace import GROUP_AREAS

    tooling = tmp_path / "tooling"
    package_root = tooling / "modelers/compact"
    areas = package_root / "semantic-areas"
    configuration = yaml.safe_load((TOOLING / "modelers/compact" / guidance.CONFIG).read_text())
    config = tooling / "modelers/compact" / guidance.CONFIG
    config.parent.mkdir(parents=True)
    config.write_text(yaml.safe_dump(configuration))
    for plan in configuration["stages"].values():
        for base, names in ((tooling, plan["tooling"]),
                            (tooling / "modelers/compact", plan.get("modeler", []))):
            for name in names:
                path = base / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# " + name + "\n")
        for name in plan["shared_areas"]:
            path = areas / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Shared guidance\n")
    (package_root / "modeler.yaml").write_bytes((TOOLING / "modelers/compact/modeler.yaml").read_bytes())
    for index, name in enumerate(dict.fromkeys(area for names in GROUP_AREAS.values() for area in names)):
        package = areas / f"package-{index}"
        (package / "layout").mkdir(parents=True)
        (package / "local-methods").mkdir()
        (package / "manifest.yaml").write_text(yaml.safe_dump({
            "id": "area:" + name, "version": "0.1.0", "layout_version": "0.5.0",
            "model": {"path": "meaning.md"}, "profile": {"path": "layout/shared.md"},
            "templates": [{"path": "layout/one.template.md"}],
        }))
        (package / "meaning.md").write_bytes(("# " + name + "\r\n" + "é🙂\r\n" * 5000).encode())
        (package / "layout/shared.md").write_bytes(("# Profile\r\n" + "é🙂\r\n" * 5000).encode())
        (package / "layout/one.template.md").write_bytes(("# Template\r\n" + "é🙂\r\n" * 5000).encode())
        (package / "local-methods/main.md").write_text("# Methods\nRead conditional methods when needed.\n")
    monkeypatch.setattr(guidance, "TOOLING", tooling)
    modeler = replace(invocation.modeler, root=package_root)
    values = {**invocation.values, "modeler_root": str(package_root)}
    return replace(invocation, values=values, area_root=areas, modeler=modeler)

@pytest.mark.parametrize("stage", ["discovery", "authoring"])
def test_guidance_pages_preserve_all_text_and_bound_the_enclosing_response(guidance_roots, stage):
    from collections import defaultdict
    from pathlib import Path
    from jsonschema import Draft202012Validator
    from agent_tools.construction import guidance
    from agent_tools.construction.context import validator
    from agent_tools.files import encoded

    invocation = guidance_roots
    paths, areas, _ = guidance._resolve(invocation, stage)
    expected = {path: path.read_bytes().decode("utf-8") for path in paths}
    received, cursor = defaultdict(str), None
    file_schema = yaml.safe_load((TOOLING / "contracts/agent-tools/schemas/files.schema.yaml").read_text())
    for page in range(100):
        result = guidance.read(invocation, stage=stage, max_bytes=32768, cursor=cursor)
        validator("response", "guidance").validate(result)
        Draft202012Validator(file_schema).validate(result["reading"])
        assert len((encoded(result) + "\n").encode()) <= 32768
        assert result["areas"] == areas
        assert all(item["manifest"].startswith("package-") for item in areas)
        for segment in result["reading"]["segments"]:
            path = Path(result["reading"]["root"]) / segment["path"]
            assert segment["start_line"] == received[path].count("\n") + 1
            received[path] += segment["text"]
        if result["reading"]["complete"]:
            break
        cursor = result["reading"]["next_cursor"]
        assert cursor
    else:
        pytest.fail("Guidance pagination did not finish")
    assert page > 0
    assert dict(received) == expected
    assert all("package-3" not in str(path) for path in received)

@pytest.mark.parametrize("group", ["state-and-subsystem", "architecture", "domain", "verification"])
def test_guidance_has_no_retired_mode_resources(guidance_roots, group):
    from dataclasses import replace
    from agent_tools.construction import guidance

    invocation = replace(guidance_roots, group=group, values={**guidance_roots.values, "construction_mode": "bounded-survey"})
    paths, _, _ = guidance._resolve(invocation, "discovery")
    modes = [path.name for path in paths if path.parent.name == "modes"]
    assert modes == []
    assert not any(path.name == "design.md" for path in paths)
    authoring, _, _ = guidance._resolve(invocation, "authoring")
    assert not any(path.parent.name == "modes" for path in authoring)
    assert any(path.name == "meaning.md" for path in authoring)

@pytest.mark.parametrize("case,code", [
    ("stage", "invalid-guidance-stage"), ("binding", "invalid-guidance-resource"),
    ("escape", "outside-root"), ("absolute", "invalid-guidance-resource"),
    ("symlink", "symlink-path"), ("missing", "not-regular-file"),
    ("selected-area", "invalid-area-selection"), ("configuration", "invalid-bundles"),
    ("budget", "invalid-budget"), ("metadata", "response-budget-too-small"),
])
def test_guidance_fails_explicitly_on_unusable_prerequisites(guidance_roots, case, code):
    from agent_tools.construction import guidance

    invocation = guidance_roots
    manifest = invocation.area_root / "package-0/manifest.yaml"
    value = yaml.safe_load(manifest.read_text())
    if case in ("binding", "escape", "absolute"):
        value["model"] = {} if case == "binding" else {"path": "../escape.md" if case == "escape" else "/outside.md"}
        manifest.write_text(yaml.safe_dump(value))
    elif case in ("missing", "symlink"):
        path = manifest.parent / "meaning.md"
        path.unlink()
        if case == "symlink":
            path.symlink_to(manifest)
    elif case == "selected-area":
        value["id"] = "area:unselected"
        manifest.write_text(yaml.safe_dump(value))
    elif case == "configuration":
        (guidance.TOOLING / "modelers/compact" / guidance.CONFIG).write_text("stages: {}")
    with pytest.raises(ToolError) as error:
        guidance.read(invocation, stage="unknown" if case == "stage" else "discovery",
                      max_bytes=1 if case == "budget" else 1024 if case == "metadata" else 32768)
    assert error.value.code == code

def test_guidance_cursor_rejects_a_different_stage(guidance_roots):
    from agent_tools.construction import guidance

    first = guidance.read(guidance_roots, stage="discovery", max_bytes=32768)
    with pytest.raises(ToolError, match="invalid-cursor"):
        guidance.read(guidance_roots, stage="authoring", max_bytes=32768,
                      cursor=first["reading"]["next_cursor"])

def test_bundle_configuration_resolves_all_maintained_group_resources(invocation):
    from dataclasses import replace
    from agent_tools.construction import guidance
    from continuous_assurance.model_lifecycle.workspace import GROUP_AREAS

    for group, names in GROUP_AREAS.items():
        for stage in ("discovery", "authoring"):
            paths, areas, _ = guidance._resolve(replace(invocation, group=group, areas=names), stage)
            assert paths and all(path.is_file() for path in paths)
            assert [area["id"] for area in areas] == ["area:" + name for name in names]

def test_guidance_cli_delivers_one_bounded_bundle(guidance_roots, tmp_path, capsys):
    import json
    from agent_tools.__main__ import main

    input_path = tmp_path / "guidance-input.yaml"
    input_path.write_text(yaml.safe_dump({**guidance_roots.values, "area_root": str(guidance_roots.area_root)}))
    assert main(["construction", "guidance", "--input", str(input_path), "--stage", "discovery",
                 "--max-bytes", "32768"]) == 0
    output = capsys.readouterr()
    assert output.err == "" and len(output.out.encode()) <= 32768
    result = json.loads(output.out)
    assert result["operation"] == "construction.guidance"
    assert result["stage"] == "discovery" and result["reading"]["segments"]
    assert result["reading"]["next_cursor"]

def test_packaged_compact_guidance_uses_real_shared_resources(invocation, tmp_path, monkeypatch):
    from collections import defaultdict
    import shutil
    from agent_tools.construction import guidance
    from agent_tools.construction.guidance_context import GuidanceContext

    tooling = (tmp_path / 'tooling').resolve()
    for name in ('modelers/compact', 'modelers/shared', 'guidance', 'contracts'):
        shutil.copytree(TOOLING / name, tooling / name)
    package = tooling / 'modelers/compact'
    configuration = yaml.safe_load((package / guidance.CONFIG).read_text())
    for plan in configuration['stages'].values():
        for name in plan['tooling']:
            target = tooling / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TOOLING / name, target)
    monkeypatch.setattr(guidance, 'TOOLING', tooling)
    assert not (tooling / 'modelers/detailed').exists()

    path = tmp_path / 'packaged-input.yaml'
    reference = shipped_modeler_reference()
    path.write_text(yaml.safe_dump({**invocation.values, 'modeler': reference,
                                   'modeler_root': str(package)}))
    selected = GuidanceContext.load(path)
    assert selected.modeler.root == package
    assert selected.area_root == selected.modeler.area_root
    for stage in ('preparation', 'discovery', 'authoring', 'reconciliation',
                  'final-review'):
        paths, _, _ = guidance._resolve(selected, stage)
        assert all(path.is_file() for path in paths)
        assert package / 'modeler.yaml' in paths
        if stage == 'discovery':
            assert tooling / 'modelers/shared/system-model-completion.md' in paths
            assert package / 'methodology/main.md' in paths
        received, cursor = defaultdict(str), None
        while True:
            result = guidance.read(selected, stage=stage, max_bytes=32768, cursor=cursor)
            assert result['modeler'] == reference
            assert result['reading']['root'] == str(tooling)
            for segment in result['reading']['segments']:
                received[tooling / segment['path']] += segment['text']
            if result['reading']['complete']:
                break
            cursor = result['reading']['next_cursor']
            assert cursor
        assert dict(received) == {path: path.read_bytes().decode('utf-8') for path in paths}
    paths, _, _ = guidance._resolve(selected, 'authoring')
    assert tooling / 'guidance/semantic-modeling-language.md' in paths

@pytest.mark.parametrize("modeler", ["compact"])
def test_guidance_before_layout_and_input_preparation(modeler, tmp_path, capsys):
    import json
    from agent_tools.__main__ import main
    from agent_tools.construction.guidance_context import GuidanceContext
    from agent_tools.construction import guidance

    package = TOOLING / "modelers" / modeler
    args = ["construction", "guidance", "--modeler-root", str(package),
            "--group", "state-and-subsystem", "--stage", "preparation", "--list", "--max-bytes", "128000"]
    assert main(args) == 0
    catalog = json.loads(capsys.readouterr().out)
    assert catalog["complete"] and catalog["modeler"]["id"] == modeler
    assert all("text" not in entry for entry in catalog["entries"])
    corpus = tmp_path / "not-created/corpus"
    input_path = tmp_path / "input.yaml"
    input_path.write_text(yaml.safe_dump({"modeler_root": str(package),
                                         "perspective_group": "state-and-subsystem",
                                         "corpus": {"root": str(corpus)}}))
    selection = GuidanceContext.load(input_path)
    paths, _, _ = guidance._resolve(selection, "preparation")
    assert [str(path) for path in paths] == [entry["path"] for entry in catalog["entries"]]
    assert not corpus.parent.exists()
    assert sorted(path.name for path in tmp_path.iterdir()) == ["input.yaml"]

@pytest.mark.parametrize("layout", ["existing", "future", "future-below-alias"])
def test_guidance_accepts_aliases_above_existing_and_future_corpus_roots(tmp_path, layout):
    from agent_tools.construction.guidance_context import GuidanceContext
    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    corpus = real / "parent/corpus"
    if layout == "existing":
        corpus.mkdir(parents=True)
    elif layout == "future":
        corpus.parent.mkdir()
    values = {"modeler_root": str(TOOLING / "modelers/compact"),
              "perspective_group": "architecture", "corpus": {"root": str(alias / "parent/corpus")}}
    context = GuidanceContext.from_values(values)
    assert context.areas == ("architecture",)
    assert corpus.exists() == (layout == "existing")
    assert not (corpus / "construction").exists()

@pytest.mark.parametrize("case,code", [
    ("context-link", "symlink-path"), ("traversal", "outside-root"), ("ancestor-loop", "invalid-root")])
def test_guidance_corpus_aliases_preserve_path_rejections(tmp_path, case, code):
    from agent_tools.construction.guidance_context import GuidanceContext
    real = tmp_path / "real"
    (real / "corpus/model").mkdir(parents=True)
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    root = alias / "corpus"
    if case == "context-link":
        outside = tmp_path / "context.yaml"
        outside.write_text("{}\n")
        (real / "corpus/model/corpus-context.yaml").symlink_to(outside)
    elif case == "traversal":
        root = alias / "../real/corpus"
    else:
        loop = tmp_path / "loop"
        loop.symlink_to(loop)
        root = loop / "future"
    with pytest.raises(ToolError) as caught:
        GuidanceContext.from_values({"modeler_root": str(TOOLING / "modelers/compact"),
            "perspective_group": "architecture", "corpus": {"root": str(root)}})
    assert caught.value.code == code

@pytest.mark.parametrize("source", [None, {"source": "local-files"}])
def test_guidance_accepts_model_root_links_without_source_prerequisites(invocation, tmp_path, source):
    from agent_tools.construction.guidance_context import GuidanceContext
    alias = tmp_path / ".assurance"
    alias.symlink_to(Path(invocation.values["corpus"]["root"]))
    values = {**invocation.values, "source": source, "corpus": {"root": str(alias)}}
    assert GuidanceContext.from_values(values).modeler.reference == invocation.modeler.reference
    (Path(invocation.values["corpus"]["root"]) / "model/corpus-context.yaml").unlink(missing_ok=True)
    values["modeler_root"] = str(TOOLING / "modelers/compact")
    assert GuidanceContext.from_values(values).areas == invocation.areas

@pytest.mark.parametrize("selectors,message", [
    (["--modeler-root", str(TOOLING / "modelers/compact")], "--group is required with --modeler-root"),
    (["--input", "/unused/input.yaml", "--group", "architecture"], "Group and mode come from --input"),
    (["--input", "/unused/input.yaml", "--construction-mode", "discovery-led"], "Group and mode come from --input"),
])
def test_guidance_cli_explains_missing_or_conflicting_selectors(capsys, selectors, message):
    import json
    from agent_tools.__main__ import main
    assert main(["construction", "guidance", *selectors, "--stage", "preparation", "--list"]) == 2
    error = json.loads(capsys.readouterr().err)["error"]
    assert error["code"] == "invalid-input" and message in error["detail"]

@pytest.mark.parametrize("values", [
    [], {}, {"corpus": {"root": "relative/corpus"}},
    {"perspective_group": None},
    {"perspective_group": "state-and-subsystem", "construction_mode": "unsupported"},
    {"modeler_root": str(TOOLING / "modelers/compact"),
     "perspective_group": "state-and-subsystem", "construction_mode": "discovery-led"},
])
def test_guidance_rejects_invalid_or_incomplete_reading_selectors(values):
    from agent_tools.construction.guidance_context import GuidanceContext
    with pytest.raises(ToolError) as caught:
        GuidanceContext.from_values(values)
    assert caught.value.code == "invalid-input"

def test_guidance_selection_and_missing_resource_pages(guidance_roots):
    from collections import defaultdict
    from pathlib import Path
    from agent_tools.construction import guidance
    from agent_tools.construction.context import validator
    from agent_tools.files import encoded

    config = guidance.TOOLING / "modelers/compact" / guidance.CONFIG
    value = yaml.safe_load(config.read_text())
    # Exceed the ordinary listing page length independently of checkout length.
    for index in range(101):
        name = f"extra-{index}.md"
        (guidance.TOOLING / name).write_text("# Required resource\n")
        value["stages"]["discovery"]["tooling"].append(name)
    config.write_text(yaml.safe_dump(value))
    catalog, cursor = [], None
    for page_number in range(100):
        result = guidance.select(guidance_roots, stage="discovery", max_bytes=128000, cursor=cursor)
        validator("selection", "guidance").validate(result)
        assert len((encoded(result) + "\n").encode()) <= 128000
        catalog.extend(entry["path"] for entry in result["entries"])
        if result["complete"]:
            break
        cursor = result["next_cursor"]
    else:
        pytest.fail("Selection pagination did not finish")
    assert page_number > 0
    paths, _, _ = guidance._resolve(guidance_roots, "discovery")
    assert catalog == list(map(str, paths))
    # A resumed author has the other instructions; request only unavailable text.
    missing = [str(path) for path in paths if path.name == "meaning.md"][:1]
    received, cursor = defaultdict(str), None
    for _ in range(100):
        page = guidance.read(guidance_roots, stage="discovery", resources=missing,
                             max_bytes=8192, cursor=cursor)
        assert len((encoded(page) + "\n").encode()) <= 8192
        for segment in page["reading"]["segments"]:
            received[str(Path(page["reading"]["root"]) / segment["path"])] += segment["text"]
        if page["reading"]["complete"]:
            break
        cursor = page["reading"]["next_cursor"]
    else:
        pytest.fail("Subset pagination did not finish")
    assert received == {name: Path(name).read_bytes().decode() for name in missing}

@pytest.mark.parametrize("resources", [[], ["relative.md"], ["/outside.md"], [None]])
def test_guidance_rejects_resources_outside_the_phase(guidance_roots, resources):
    from agent_tools.construction import guidance
    with pytest.raises(ToolError, match="invalid-guidance-selection"):
        guidance.read(guidance_roots, stage="discovery", resources=resources)

def test_subset_still_rejects_missing_required_resources(guidance_roots):
    from agent_tools.construction import guidance
    paths, _, _ = guidance._resolve(guidance_roots, "discovery")
    paths[-1].unlink()
    for operation, options in ((guidance.select, {}), (guidance.read, {"resources": [str(paths[0])]})):
        with pytest.raises(ToolError, match="not-regular-file"):
            operation(guidance_roots, stage="discovery", **options)

def test_guidance_cli_delivers_only_requested_resources(guidance_roots, tmp_path, capsys):
    import json
    from pathlib import Path
    from agent_tools.__main__ import main
    from agent_tools.construction import guidance
    input_path = tmp_path / "subset-input.yaml"
    input_path.write_text(yaml.safe_dump({**guidance_roots.values, "area_root": str(guidance_roots.area_root)}))
    paths, _, _ = guidance._resolve(guidance_roots, "discovery")
    wanted = [str(path) for path in paths[:2]]
    args = ["construction", "guidance", "--input", str(input_path), "--stage", "discovery"]
    for name in wanted:
        args.extend(["--resource", name])
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["reading"]["complete"]
    assert [str(Path(result["reading"]["root"]) / part["path"])
            for part in result["reading"]["segments"]] == wanted

def test_guidance_subset_keeps_phase_order_and_deduplicates_requests(guidance_roots):
    from pathlib import Path
    from agent_tools.construction import guidance
    paths, _, _ = guidance._resolve(guidance_roots, "discovery")
    result = guidance.read(guidance_roots, stage="discovery",
                           resources=list(map(str, [paths[-1], paths[0], paths[-1]])))
    assert result["reading"]["complete"]
    assert [Path(result["reading"]["root"]) / part["path"]
            for part in result["reading"]["segments"]] == [paths[0], paths[-1]]

@pytest.mark.parametrize("modeler,group,stage", [
    ("compact", "compact", "authoring"),
    ("compact", "state-and-subsystem", "discovery"),
])
def test_default_budget_delivers_guidance_from_long_package_paths(tmp_path, modeler, group, stage, capsys):
    import json
    import shutil
    from agent_tools.__main__ import main
    from agent_tools.construction import guidance
    from agent_tools.construction.guidance_context import GuidanceContext
    from agent_tools.files import encoded

    package = tmp_path / ("long-checkout-" * 10) / "modelers" / modeler
    shutil.copytree(TOOLING / "modelers" / modeler, package)
    context = GuidanceContext.from_package(package, group=group)
    expected, _, _ = guidance._resolve(context, stage)
    selected = guidance.select(context, stage=stage)
    assert selected == guidance.select(context, stage=stage, max_bytes=24000)
    if group == "compact":
        assert len((encoded(selected) + "\n").encode()) > 12000
        assert not guidance.select(context, stage=stage, max_bytes=12000)["complete"]
    assert main(["construction", "guidance", "--modeler-root", str(package), "--group", group,
                 "--stage", stage, "--list"]) == 0
    assert json.loads(capsys.readouterr().out) == selected
    received, cursor = [], None
    for _ in range(100):
        page = guidance.select(context, stage=stage, cursor=cursor)
        assert len((encoded(page) + "\n").encode()) <= 24000
        received.extend(entry["path"] for entry in page["entries"])
        if page["complete"]:
            break
        cursor = page["next_cursor"]
        assert len(cursor) < 200
    else:
        pytest.fail("Default-budget guidance selection did not finish")
    assert received == list(map(str, expected))
    page = guidance.read(context, stage=stage)
    assert page == guidance.read(context, stage=stage, max_bytes=24000)
    assert len((encoded(page) + "\n").encode()) <= 24000
    assert page["reading"]["segments"] and len(page["reading"]["next_cursor"]) < 200

def test_guidance_cursor_binds_subset_and_phase_even_for_shared_paths(guidance_roots):
    from agent_tools.construction import guidance
    config = guidance.TOOLING / "modelers/compact" / guidance.CONFIG
    value = yaml.safe_load(config.read_text())
    value["stages"]["review"] = {**value["stages"]["discovery"]}
    config.write_text(yaml.safe_dump(value))
    paths, _, _ = guidance._resolve(guidance_roots, "discovery")
    missing = [str(path) for path in paths if path.name == "meaning.md"]
    first = guidance.read(guidance_roots, stage="discovery", resources=missing, max_bytes=32768)
    cursor = first["reading"]["next_cursor"]
    assert cursor
    for stage, resources in (("review", missing), ("discovery", missing[:1])):
        with pytest.raises(ToolError, match="invalid-cursor"):
            guidance.read(guidance_roots, stage=stage, resources=resources, max_bytes=32768, cursor=cursor)

@pytest.mark.parametrize("includes", [["missing"], ["discovery"]])
def test_guidance_rejects_missing_or_cyclic_phase_dependencies(guidance_roots, includes):
    from agent_tools.construction import guidance
    config = guidance.TOOLING / "modelers/compact" / guidance.CONFIG
    value = yaml.safe_load(config.read_text())
    value["stages"]["discovery"]["includes"] = includes
    config.write_text(yaml.safe_dump(value))
    with pytest.raises(ToolError, match="invalid-bundles"):
        guidance._resolve(guidance_roots, "discovery")

@pytest.mark.parametrize("selected,expected", [(None, ("architecture", "state-management")),
                                             (["system:state"], ("state-management",))])
@pytest.mark.parametrize("modeler", ["compact"])
def test_reconciliation_guidance_uses_declared_perspectives_without_construction_records(tmp_path, capsys, selected, expected, modeler):
    import json
    from agent_tools.__main__ import main
    from agent_tools.construction.guidance_context import GuidanceContext
    from agent_tools.construction.context import area_manifests
    versions = {identity: manifest["version"] for identity, (_, manifest) in
                area_manifests(TOOLING / "modelers" / modeler / "semantic-areas").items()}
    corpus = tmp_path / "corpus"
    (corpus / "model").mkdir(parents=True)
    (corpus / "model/corpus-context.yaml").write_text(yaml.safe_dump({
        "layout_version": "0.9.0", "modeler": shipped_modeler_reference(modeler),
        "perspective": [{"id": identity, "semantic_area": "area:" + area,
                         "version": versions["area:" + area]}
                        for identity, area in [("system:architecture", "architecture"), ("system:state", "state-management")]],
    }))
    values = {"corpus": {"root": str(corpus)}}
    if selected is not None:
        values["perspectives"] = selected
    result = GuidanceContext.from_values(values)
    assert result.group is None and result.areas == expected
    path = tmp_path / "reconciliation-input.yaml"
    path.write_text(yaml.safe_dump(values))
    assert main(["construction", "guidance", "--input", str(path), "--stage", "reconciliation",
                 "--list", "--max-bytes", "128000"]) == 0
    catalog = json.loads(capsys.readouterr().out)
    assert catalog["complete"] and catalog["group"] is None
    assert [area["id"] for area in catalog["areas"]] == ["area:" + area for area in expected]
    assert not (corpus / "construction").exists()
    for invalid in ([], ["unknown"], ["system:state", "system:state"], None, "system:state"):
        with pytest.raises(ToolError, match="invalid-input"):
            GuidanceContext.from_values({**values, "perspectives": invalid})

@pytest.mark.parametrize("case,code", [("matching", None), ("missing-version", "invalid-input"),
    ("release-mismatch", "invalid-area-selection"), ("conflicting-perspectives", "invalid-area-selection")])
def test_reconciliation_guidance_binds_the_declared_area_release(guidance_roots, case, code):
    from agent_tools.construction import guidance
    from agent_tools.construction.guidance_context import GuidanceContext
    entries = [{"id": "system:architecture", "semantic_area": "area:architecture", "version": "0.1.0"}]
    if case == "missing-version":
        entries[0].pop("version")
    elif case == "release-mismatch":
        entries[0]["version"] = "9.9.9"
    elif case == "conflicting-perspectives":
        entries.append({**entries[0], "id": "perspective:architecture", "version": "9.9.9"})
    corpus = Path(guidance_roots.values["corpus"]["root"])
    context_path = corpus / "model/corpus-context.yaml"
    context_path.parent.mkdir(exist_ok=True)
    context_path.write_text(yaml.safe_dump({
        "layout_version": "0.9.0", "modeler": guidance_roots.modeler.reference, "perspective": entries,
    }))
    values = {"corpus": {"root": str(corpus)}, "modeler_root": str(guidance_roots.modeler.root)}
    if code:
        for operation in (guidance.select, guidance.read):
            with pytest.raises(ToolError) as caught:
                operation(GuidanceContext.from_values(values), stage="reconciliation")
            assert caught.value.code == code
    else:
        context = GuidanceContext.from_values(values)
        catalog = guidance.select(context, stage="reconciliation")
        assert [(area["id"], area["version"]) for area in catalog["areas"]] == [("area:architecture", "0.1.0")]
        # Selection stays bound to the declared release if the prepared supply changes.
        manifest_path = guidance_roots.area_root / catalog["areas"][0]["manifest"]
        manifest = yaml.safe_load(manifest_path.read_text())
        manifest["version"] = "0.2.0"
        manifest_path.write_text(yaml.safe_dump(manifest))
        with pytest.raises(ToolError, match="invalid-area-selection.*context requires 0.1.0"):
            guidance.read(context, stage="reconciliation")

def test_authoring_does_not_require_unselected_facet_templates(guidance_roots):
    from agent_tools.construction import guidance
    (guidance_roots.area_root / "package-0/layout/one.template.md").unlink()
    paths, _, _ = guidance._resolve(guidance_roots, "authoring")
    assert paths and not any(path.name == "one.template.md" for path in paths)

@pytest.mark.parametrize("perspectives", [
    [],
    [{"id": "system:state", "semantic_area": "state-management"}],
    [{"id": "system:state", "semantic_area": "area:state-management"}] * 2,
])
def test_reconciliation_guidance_rejects_missing_or_ambiguous_area_bindings(tmp_path, perspectives):
    from agent_tools.construction.guidance_context import GuidanceContext
    corpus = tmp_path / "corpus"
    (corpus / "model").mkdir(parents=True)
    (corpus / "model/corpus-context.yaml").write_text(yaml.safe_dump({
        "layout_version": "0.9.0", "modeler": shipped_modeler_reference(),
        "perspective": perspectives,
    }))
    with pytest.raises(ToolError) as caught:
        GuidanceContext.from_values({"corpus": {"root": str(corpus)}})
    assert caught.value.code == "invalid-input"
    assert not (corpus / "construction").exists()

@pytest.mark.parametrize("modeler", ["compact"])
@pytest.mark.parametrize("group", ["state-and-subsystem", "architecture", "domain", "verification"])
def test_shipped_phases_select_complete_context_and_keep_local_resources_conditional(modeler, group):
    from agent_tools.construction import guidance
    from agent_tools.construction.guidance_context import GuidanceContext

    package = TOOLING / "modelers" / modeler
    context = GuidanceContext.from_package(package, group=group)
    phases = {stage: guidance._resolve(context, stage)[0] for stage in (
        "preparation", "discovery", "authoring", "reconciliation", "final-review")}
    preparation = phases["preparation"]
    assert package / "workflows/system-model-construction/main.md" in preparation
    assert package / "methodology/main.md" in preparation
    assert TOOLING / "modelers/shared/system-model-completion.md" in preparation
    assert not any(path.name == "semantic-model.md" for path in preparation)
    assert not any("representation-profile" in path.parts for path in preparation)
    for stage in ("discovery", "authoring"):
        assert phases[stage][:len(preparation)] == preparation
    for stage in ("discovery", "authoring", "final-review"):
        paths = phases[stage]
        assert sum(path.name == "semantic-model.md" for path in paths) == len(context.areas)
        assert sum(path.parent.name == "local-methods" for path in paths) == len(context.areas)
        assert all(path.name == "main.md" for path in paths if path.parent.name == "local-methods")
    for stage in ("authoring", "final-review"):
        paths = phases[stage]
        assert TOOLING / "contracts/continuous-assurance/corpus-markdown-convention.md" in paths
        assert sum(path.parent.name == "representation-profile" for path in paths) == len(context.areas)
        assert all(path.name == "main.md" for path in paths if path.parent.name == "representation-profile")
    for stage in ("authoring", "reconciliation"):
        assert TOOLING / "contracts/continuous-assurance/authoring/perspective/main.md" in phases[stage]
    reconciliation = phases["reconciliation"]
    assert package / "workflows/system-model-reconciliation/main.md" in reconciliation
    assert package / "workflows/system-model-construction/main.md" not in reconciliation
    assert not any(path.parent.name == "modes" for path in reconciliation)
    assert not any(path.name == "semantic-model.md" for path in reconciliation)
    assert not any(path.parent.name in {"local-methods", "representation-profile"} for path in reconciliation)
    catalog = guidance.select(context, stage="reconciliation", max_bytes=128000)
    assert any("predicate" in route and "endpoint" in route for route in catalog["conditional"])
    assert any("profile" in route and "template" in route for route in catalog["conditional"])
    for paths in phases.values():
        assert len(paths) == len(set(paths))
        assert all(path.is_file() for path in paths)
        assert not any("authoring/semantic-area" in str(path) or path.name == "corpus-interfaces.md" for path in paths)
        assert not any("modelers/" + ("detailed" if modeler == "compact" else "compact") in str(path) for path in paths)
    discovery = guidance.select(context, stage="discovery", max_bytes=128000)
    assert any("endpoint" in route for route in discovery["conditional"])
    authoring = guidance.select(context, stage="authoring", max_bytes=128000)
    assert any("template" in route for route in authoring["conditional"])
    if modeler == "compact":
        command_routes = [route for route in discovery["conditional"] if "record or validation commands" in route]
        assert len(command_routes) == 1
        for stage in phases:
            catalog = guidance.select(context, stage=stage, max_bytes=128000)
            assert command_routes[0] in catalog["conditional"]
            assert TOOLING / "apps/agent-tools/model-lifecycle-operations.md" in phases[stage]
            assert not any("operations.md#check-workflow-source-boundaries" in route
                           for route in catalog["conditional"])

@pytest.mark.parametrize("modeler", ["compact"])
@pytest.mark.parametrize("group", ["state-and-subsystem", "architecture", "domain", "verification"])
def test_final_review_resolves_its_own_context_without_authoring_entrypoints(modeler, group):
    from agent_tools.construction import guidance
    from agent_tools.construction.guidance_context import GuidanceContext

    package = TOOLING / "modelers" / modeler
    context = GuidanceContext.from_package(package, group=group)
    paths, _, _ = guidance._resolve(context, "final-review")
    assert package / "workflows/system-model-review/main.md" in paths
    assert TOOLING / "modelers/shared/system-model-review.md" in paths
    assert TOOLING / "modelers/shared/system-model-completion.md" in paths
    assert sum(path.name == "semantic-model.md" for path in paths) == len(context.areas)
    assert sum(path.parent.name == "representation-profile" for path in paths) == len(context.areas)
    assert package / "workflows/system-model-construction/main.md" not in paths
    assert package / "workflows/system-model-reconciliation/main.md" not in paths
    assert not any("authoring/perspective" in str(path) for path in paths)
    assert (package / "methodology/main.md" in paths) == (modeler == "detailed")
    assert not any(path.parent.name == "modes" for path in paths)
    assert len(paths) == len(set(paths))
    assert all(path.is_file() for path in paths)
    catalog = guidance.select(context, stage="final-review", max_bytes=128000)
    assert any("template" in route for route in catalog["conditional"])

@pytest.mark.parametrize("modeler", ["compact"])
def test_bootstrap_transition_resumption_and_independent_reviewer_have_separate_contexts(modeler):
    from pathlib import Path
    from agent_tools.construction import guidance
    from agent_tools.construction.guidance_context import GuidanceContext

    package = TOOLING / "modelers" / modeler
    context = GuidanceContext.from_package(package, group="architecture")

    def receive(stage, resources=None):
        delivered, cursor = set(), None
        while True:
            page = guidance.read(context, stage=stage, resources=resources, max_bytes=32768, cursor=cursor)
            delivered.update(Path(page["reading"]["root"]) / part["path"] for part in page["reading"]["segments"])
            if page["reading"]["complete"]:
                return delivered
            cursor = page["reading"]["next_cursor"]

    # Bootstrap already supplied the entrypoint and delivery procedure.
    available = {package / "workflows/system-model-construction/main.md",
                 TOOLING / "apps/agent-tools/guidance-operations.md"}
    for stage in ("preparation", "discovery", "authoring"):
        required = set(guidance._resolve(context, stage)[0])
        missing = required - available
        delivered = receive(stage, list(map(str, missing)))
        assert delivered == missing and not delivered & available
        available.update(delivered)
    required = set(guidance._resolve(context, "final-review")[0])
    # Resuming authoring still exposes meaning that was first read in discovery.
    meaning = next(path for path in available if path.name == "semantic-model.md")
    assert receive("authoring", [str(meaning)]) == {meaning}
    # Author reads do not suppress delivery to an independent reviewer.
    assert receive("final-review") == required
    # After context loss, a reviewer can restore only the unavailable contract.
    unavailable = TOOLING / "modelers/shared/system-model-completion.md"
    assert receive("final-review", [str(unavailable)]) == {unavailable}


@pytest.mark.parametrize('fits', [False, True])
def test_guidance_manifest_capture_shares_one_budget(tmp_path, fits):
    from agent_tools.construction.context import area_manifests
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits

    total = 0
    for name in ('a', 'b'):
        package = tmp_path / name
        package.mkdir()
        raw = f'id: area:{name}\nversion: 0.1.0\nlayout_version: 0.1.0\n'.encode()
        (package / 'manifest.yaml').write_bytes(raw)
        total += len(raw)
    budget = CaptureBudget(CaptureLimits(file_bytes=total, total_bytes=total if fits else total - 1, members=10))
    if fits:
        assert set(area_manifests(tmp_path, budget=budget)) == {'area:a', 'area:b'}
    else:
        with pytest.raises(ToolError) as fault:
            area_manifests(tmp_path, budget=budget)
        assert fault.value.code == 'corpus.input-limit-exceeded'


@pytest.mark.parametrize("case", ["bounded-alias", "expansion", "cycle"])
def test_external_guidance_bundle_aliases_remain_bounded(guidance_roots, tmp_path, case):
    from dataclasses import replace
    import shutil
    from agent_tools.construction import guidance

    external = tmp_path / "external-modeler"
    shutil.copytree(guidance_roots.modeler.root, external)
    invocation = replace(guidance_roots,
        modeler=replace(guidance_roots.modeler, root=external),
        area_root=external / "semantic-areas")
    assert not external.is_relative_to(guidance.TOOLING)
    config = external / guidance.CONFIG
    original = config.read_text()
    configuration = yaml.safe_load(original)
    shared = ["Read the selected stage's prerequisites."]
    configuration["stages"]["discovery"]["conditional"] = shared
    configuration["stages"]["authoring"]["conditional"] = shared
    content = yaml.safe_dump(configuration)
    assert "*id" in content
    if case == "expansion":
        content += "extra: &a [x, x, x, x, x, x, x, x, x, x]\n"
        for index in range(1, 8):
            previous = "a" if index == 1 else f"a{index - 1}"
            content += f"extra{index}: &a{index} [" + ", ".join([f"*{previous}"] * 10) + "]\n"
    elif case == "cycle":
        content += "extra: &cycle [*cycle]\n"
    config.write_text(content)
    if case == "bounded-alias":
        paths, _, conditional = guidance._resolve(invocation, "discovery")
        assert paths and external / "modeler.yaml" in paths
        assert shared[0] in conditional
    else:
        reason = "expanded value exceeds" if case == "expansion" else "Circular reference"
        with pytest.raises(ToolError, match=reason) as failure:
            guidance._resolve(invocation, "discovery")
        assert failure.value.code == "invalid-yaml"
