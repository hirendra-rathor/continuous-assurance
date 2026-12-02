"""Qualify application wheel resources and Design Explorer HTTP outside its checkout.

The subprocess loads the built wheel with shared corpus contracts and a
temporary source workspace. Archive assertions enforce the application package
boundary; HTTP checks verify installed assets, recorded validation provenance,
and the installed release's graph preparation.
Construction evaluation tooling stays outside the installed distribution.
Runtime tests separately own concurrency and failure cases.
The installed source_layouts reader also exercises copied contract resources.
Compact-model preparation, coordinator/operation bundle export, maintenance
admission, and phase guidance use the wheel's resources. Maintenance semantic
completion belongs to Agent Tools' workflow integration cases.
The archive must include the perspective vocabulary and only project-owned import
namespaces, excluding the detailed modeler, development tools and retired modules
left in an earlier build. An unrelated tools package must coexist with the runtime;
source archives must rebuild wheels from their retained file list and backends
without including new local drafts.
The stdio MCP entry point reuses this wheel build; metadata assertions keep
MCP dependencies required and exclude the retired host and operator package. Its
process and shared MCP suites exercise serving behavior. Release qualification
reuses this build for fresh-venv assistant setup and an SDK-driven MCP lifecycle.
"""

from pathlib import Path
import hashlib
import json
import os
import platform
from email import message_from_bytes
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile

import pytest
from packaging.requirements import Requirement

from test_snapshot_store import repository, compilation_inputs, validation_inputs, workspace_inputs

REPO_ROOT = Path(__file__).resolve().parents[3]
IMPORT_NAMESPACES = {
    "continuous_assurance", "continuous_assurance_resources",
    "continuous_assurance_design_explorer", "agent_tools", "corpus_mcp",
}


def test_wheel_serves_assets_and_corpus_without_checkout_application(tmp_path, workspace_inputs):
    for member in ("agent_tools/construction/inventory.py", "corpus_service/stdio.py",
                   "corpus_service_tools/__init__.py", "continuous_assurance_corpus_service/__init__.py",
                   "tools/retired.py", "retired_browser/__init__.py"):
        stale = REPO_ROOT / "build/lib" / member
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_text("# Obsolete module from an earlier build.\n")
    distribution = tmp_path / "dist"
    build = subprocess.run(
        ["uv", "build", "--wheel", "--offline", "--out-dir", str(distribution)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=240,  # Includes staging and compressing the platform executable.
        env={**os.environ, "UV_OFFLINE": "true"},  # uv's flag alone does not reach the backend.
    )
    assert build.returncode == 0, build.stdout + build.stderr
    (wheel,) = distribution.glob("*.whl")
    from tests.integration.release_qualification.packaging_support import check_installed_assistants
    check_installed_assistants(wheel, tmp_path / "assistant-runs")
    installed = tmp_path / "installed"
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        assert {name.split("/")[0] for name in names if ".dist-info/" not in name and ".data/" not in name} == IMPORT_NAMESPACES
        data_files = [name.split(".data/", 1)[1] for name in names if ".data/" in name]
        assert data_files == ["data/share/continuous-assurance/marketplace/.claude-plugin/marketplace.json"]
        release = json.loads((REPO_ROOT / "distribution/opa/release.json").read_text())
        native = release["targets"][f"{platform.system()}-{platform.machine()}"]
        assert wheel.name.endswith(f"-py3-none-{native['platform']}.whl")
        wheel_info = message_from_bytes(archive.read(next(n for n in names if n.endswith(".dist-info/WHEEL"))))
        assert wheel_info["Root-Is-Purelib"] == "false"
        assert set(wheel_info.get_all("Tag")) == {f"py3-none-{tag}" for tag in native["platform"].split(".")}
        binary = "continuous_assurance/_bin/opa"
        assert [n for n in names if n.endswith("/opa")] == [binary]
        assert archive.getinfo(binary).external_attr >> 16 & 0o111
        with archive.open(binary) as file:
            assert hashlib.file_digest(file, "sha256").hexdigest() == native["sha256"]
        for notice in ("OPA-LICENSE.txt", "THIRD-PARTY-NOTICES.txt"):
            path, = (n for n in names if n.endswith(".dist-info/licenses/distribution/opa/" + notice))
            assert archive.read(path) == (REPO_ROOT / "distribution/opa" / notice).read_bytes()
        project_license, = (n for n in names if n.endswith(".dist-info/licenses/LICENSE"))
        assert archive.read(project_license) == (REPO_ROOT / "LICENSE").read_bytes()
        metadata = message_from_bytes(archive.read(next(name for name in names if name.endswith(".dist-info/METADATA"))))
        source = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]["urls"]["Source"]
        assert metadata.get_all("Project-URL") == [f"Source, {source}"]
        assert "corpus-mcp" not in metadata.get_all("Provides-Extra", [])
        requirements = [Requirement(item) for item in metadata.get_all("Requires-Dist")]
        for dependency in ("mcp", "anyio"):
            entries = [item for item in requirements if item.name == dependency]
            assert len(entries) == 1 and entries[0].marker is None
        assert not any(name.startswith("tools/construction_measurement/") for name in names)
        assert "tools/runtime_install.py" not in names
        assert not set(names) & {
            "agent_tools/construction/inventory.py", "agent_tools/construction/records.py",
            "agent_tools/construction/validation.py", "agent_tools/validation.py",
            "agent_tools/validation_health.py", "continuous_assurance/model_workspace/context.py",
        }
        assert "agent_tools/model_lifecycle/lifecycle.py" in names
        assert "agent_tools/validation_reports.py" in names
        resources = "continuous_assurance_resources/"
        assert resources + "modelers/compact/modeler.yaml" in names
        assert resources + "modelers/compact/semantic-areas/shared-fields.profile.md" in names
        reading_guide = resources + "modelers/compact/reading-a-model.md"
        assert reading_guide in names
        assert b"reading-a-model.md" in archive.read(resources + "modelers/compact/AGENTS.md")
        assert resources + "contracts/continuous-assurance/semantic-area-layout-labels.yaml" in names
        for glossary in (
            "main", "domain", "architecture", "subsystem-design",
            "subsystem-interfaces", "state-management", "verification",
        ):
            assert resources + f"modelers/shared/vocabulary/{glossary}.md" in names
        assert not any(name.startswith(resources + "modelers/detailed/") for name in names)
        assert not any(name.startswith(resources + "modelers/compact/qualification/") for name in names)
        assert {name for name in names if name.startswith(resources) and name.endswith(".py")} == {
            resources + "__init__.py"
        }
        assert not any(name.startswith("continuous_assurance_design_explorer/features/semantic_model/") for name in names)
        retired = {"compiler.py", "records.py", "config.py", "markdown_source.py", "mermaid_source.py"}
        assert not any(
            name.startswith("continuous_assurance_design_explorer/features/continuous_assurance/")
            and Path(name).name in retired for name in names
        )
        assert "continuous_assurance_design_explorer/resources/continuous-assurance-lenses.yaml" not in names
        assert "continuous_assurance/corpus_runtime/store.py" in names
        assert "continuous_assurance/source_layouts/selection.py" in names
        assert "continuous_assurance/source_layouts/markdown.py" in names
        assert "continuous_assurance/source_boundaries/tracked.py" in names
        assert resources + "contracts/continuous-assurance/schemas/model-lifecycle-validation.schema.yaml" in names
        assert "corpus_mcp/stdio.py" in names
        assert not any(name.startswith(("corpus_service/", "corpus_service_tools/")) for name in names)
        assert not any(item.name in {"starlette", "uvicorn"} for item in requirements)
        assert not any(name.startswith("continuous_assurance_corpus_service/") for name in names)
        assert not any(name in names for name in (
            "corpus_mcp/server.py", "corpus_mcp/service.py", "corpus_mcp/config.py",
            "corpus_mcp/__main__.py", "continuous_assurance/corpus_sources/catalog.py",
            "corpus_mcp/deployment.py", "corpus_mcp/inspector.py",
            "corpus_mcp/manage.py", "corpus_mcp/resources/ai.defenseloop.corpus-service.plist"))
    # Install with the actual wheel installer to exercise permissions, script
    # generation and the platform tag. Reuse locked dependencies in the probe.
    unrelated = installed / "tools"
    unrelated.mkdir(parents=True)
    (unrelated / "__init__.py").write_text('EXTERNAL_PACKAGE = "unrelated-distribution"\n')
    subprocess.run(["uv", "pip", "install", "--offline", "--no-deps", "--target",
                    str(installed), str(wheel)], check=True)
    assert not (installed / "bin/opa").exists()

    tooling = workspace_inputs.tooling
    # The runtime uses the shared valid publication and its example contracts.
    # A separate maintained package qualifies repository validation in the wheel.
    shutil.copytree(
        REPO_ROOT / "contracts", tooling / "contracts", dirs_exist_ok=True
    )
    shutil.copytree(REPO_ROOT / "modelers/compact/semantic-areas/architecture", tooling / "maintained-areas/architecture")
    shutil.copy2(REPO_ROOT / "modelers/compact/semantic-areas/shared-fields.profile.md", tooling / "maintained-areas")
    corpus = workspace_inputs.corpus
    probe = r"""
import importlib.metadata
from importlib.resources import files
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace
from urllib.request import urlopen
from unittest.mock import patch

installed, tooling, corpus = sys.argv[1:]
sys.path.insert(0, installed)
import tools
assert tools.EXTERNAL_PACKAGE == "unrelated-distribution"
from continuous_assurance._tools import runtime_checks, skill_packages
from continuous_assurance.cli.upgrade import release_urls
repository_url, installer_url = release_urls()
assert repository_url == "https://github.com/hirendra-rathor/continuous-assurance"
assert installer_url == "https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/main/install.sh"
from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.resources import RESOURCE_ROOT
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from continuous_assurance_design_explorer.server import create_server
from continuous_assurance.source_layouts import select_layout, load_layout, read_markdown
from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.contract_validation.repository.area_documents import validate_area_documents
from continuous_assurance.contract_validation.repository.semantic_area import validate_semantic_area
from continuous_assurance.repository_files import software_release
from continuous_assurance.runtime_resources import runtime_root
from continuous_assurance.skill_distribution import export_plugin
from continuous_assurance.model_workspace import prepare_workspace
from agent_tools.construction.guidance_context import GuidanceContext
from agent_tools.construction.guidance import _resolve
from agent_tools.construction.context import TOOLING
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from continuous_assurance.cli import main as product_main
from continuous_assurance.yaml_loader import load_yaml

distribution = importlib.metadata.distribution("continuous-assurance")
assert distribution.metadata["Maintainer"] == "Hirendra Rathor"
assert "Design Graph" in distribution.metadata["Summary"]
assert Path(distribution.locate_file("")).resolve() == Path(installed).resolve()
assert software_release() == distribution.version

# Exercise the shipped resource boundary through real setup and guidance.
# Existing workspace tests own storage variants and preservation rules.
resource_root = runtime_root()
assert resource_root == Path(installed) / "continuous_assurance_resources"
assert skill_packages.SOURCE_ROOT == resource_root / "plugins/continuous-assurance-mcp/skills"
assert TOOLING == resource_root
bound = export_plugin(Path(tooling).parent / "wheel-bound-plugin", python=str(Path(sys.executable).absolute()))
skills = {path.name: path for path in (bound / "skills").iterdir()}
skill = skills["design-graph"]
binding = json.loads((skill / "runtime.json").read_text())
assert binding == {"software_release": distribution.version, "python": str(Path(sys.executable).absolute())}
plugin = export_plugin(Path(tooling).parent / "wheel-plugin")
packaged_manifest = resource_root / "plugins/continuous-assurance-mcp/plugin.json"
expected_description = json.loads(packaged_manifest.read_text())["description"]
for manifest in (plugin / "plugin.json", bound / ".claude-plugin/plugin.json", bound / ".codex-plugin/plugin.json"):
    assert json.loads(manifest.read_text())["description"] == expected_description, manifest
assert skill.name == "design-graph"
portable_skill = plugin / "skills" / skill.name
assert (skill / "SKILL.md").read_bytes() == (resource_root / "plugins/continuous-assurance-mcp/skills" / skill.name / "SKILL.md").read_bytes()
assert (portable_skill / "SKILL.md").read_bytes() == (skill / "SKILL.md").read_bytes()
assert json.loads((portable_skill / "runtime.json").read_text()) == {"software_release": distribution.version}
assert (skill / "references/workspace-setup.md").is_file()
assert set(skills) == {"design-graph", "design-proposal", "explore-design", "trace-modeling"}
assert {p.name for p in (plugin / "skills").iterdir()} == set(skills)
assert not (resource_root / "distribution/skills").exists()
assert {p.name for p in (resource_root / "plugins/continuous-assurance-mcp/skills").iterdir()} == set(skills)
for name, package in skills.items():
    assert not any(member.is_symlink() for member in package.rglob("*"))
    assert (package / "SKILL.md").read_bytes() == (plugin / "skills" / name / "SKILL.md").read_bytes()
    assert json.loads((package / "runtime.json").read_text())["software_release"] == distribution.version
for name in ("design-proposal", "explore-design"):
    for relative in ("references/using-source-evidence.md", ".continuous-assurance-install-owner"):
        expected = (resource_root / "plugins/continuous-assurance-mcp/skills" / name / relative).read_bytes()
        assert (skills[name] / relative).read_bytes() == (plugin / "skills" / name / relative).read_bytes() == expected
assert (skills["trace-modeling"] / "assets/walkthrough.template.html").is_file()
maintenance_route = "workflows/system-model-maintenance/main.md"
assert maintenance_route in (portable_skill / "references/operation.md").read_text()
for relative in ("modelers/compact/" + maintenance_route,
                 "modelers/shared/system-model-maintenance/main.md",
                 "modelers/shared/model-lifecycle.md",
                 "apps/agent-tools/model-lifecycle-operations.md"):
    assert (resource_root / relative).is_file(), relative
for installed_skill in (skill, portable_skill):
    assert "maintain" in load_yaml(installed_skill / "agents/openai.yaml")["interface"]["short_description"]
source = Path(tooling).parent / "modeled-source"
source.mkdir()
(source / "main.py").write_text("value = 1\n")
def source_git(*args):
    return subprocess.check_output(["git", "-C", str(source), "-c", "commit.gpgsign=false", *args])
source_git("init", "-b", "main")
source_git("add", "main.py")
source_git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "Source")
ready = prepare_workspace(
    source, source_scope=".", modeler="compact", tooling_root=resource_root,
    corpus_id="corpus:packaged", namespace="packaged", system_id="packaged:system",
    repository_id="repo:packaged", system_title="Packaged system",
    repository_title="Packaged source", repository_url="urn:packaged:source", branch="main",
)
assert ready["outcome"] == "ready", ready
model = Path(ready["model_root"])
assert (Path(ready["model_root"]) / "model/source.yaml").is_file()
assert not (Path(ready["model_root"]) / "validation").exists()
# The installed CLI must reach maintenance's baseline guard, using only shipped
# modules and resources. Preparation alone cannot authorize changed-source work.
stdout, stderr = StringIO(), StringIO()
with redirect_stdout(stdout), redirect_stderr(stderr):
    status = product_main(["modeler", "lifecycle", "maintenance-plan", "--source-root", str(source),
                         "--target", source_git("rev-parse", "HEAD").decode().strip()])
assert status == 2 and not stdout.getvalue()
assert json.loads(stderr.getvalue())["error"]["code"] == "lifecycle.baseline-missing"
assert not (model / "state.yaml").exists()
assert not (model / "maintenance.md").exists()
# A wheel uses the released contracts without traversing validator source or bundled methods.
lifecycle = Lifecycle(source, tooling=resource_root, exclusive=True)
started = lifecycle.begin("state-and-subsystem", producer={"id": "installed-test"},
    method={"id": "compact/state-and-subsystem"})
draft = Path(tooling).parent / "draft-inventory.yaml"
with redirect_stdout(StringIO()):
    assert product_main(["modeler", "inventory", "propose", "--source-root", str(source), "--output", str(draft)]) == 0
assert load_yaml(draft)["enumeration_complete"] is False
assert load_yaml(draft)["file_groups"][0]["paths"] == ["main.py"]
with redirect_stdout(StringIO()):
    assert product_main(["modeler", "lifecycle", "inventory-refresh", "--source-root", str(source),
                       "--exclusive", "--attempt", started["attempt"], "--policy", str(draft)]) == 0
assert load_yaml(model / "source-inventory.yaml")["enumeration_complete"] is True
assert lifecycle.state["attempt"]["entry"]["outcome"] == "pass"
assert not (model / "validation").exists()
receipts = lifecycle.basis()
assert len(receipts["candidate"]) == 64
resources = receipts["resources"]
assert set(resources) == {"corpus_layout", "modeler", "areas"}
assert resources["corpus_layout"] == "0.8.0" and resources["modeler"] == ready["modeler"]
assert len(resources["areas"]) == 6
from continuous_assurance.model_lifecycle import receipts as receipt_module
loaded = lifecycle._loaded()
with patch.object(receipt_module, "tree_captures", side_effect=AssertionError("Wheel bytes were reread")):
    assert receipt_module.resources_receipt(lifecycle.workspace, loaded) == resources
package = Path(ready["modeler_root"])
assert package == resource_root / "modelers/compact"
installed_runtime = DesignExplorerRuntime(source_root=source)
assert installed_runtime.application_root == resource_root
installed_config = DesignExplorerConfig.load(resource_root, modeler_root=installed_runtime.modeler_root)
catalog = installed_config.definition_catalog
assert len(catalog.sources.areas) == 6 and catalog.to_dict()["complete"]
for area, has_qualifications in (("state-management", True), ("verification", False)):
    definition, errors = catalog.definition_data("area:" + area)
    assert not errors
    for facet in definition["facet_kinds"]:
        for aspect in facet["aspects"]:
            fields = {f["name"]: f for f in aspect["fields"]}
            assert fields["references"]["location"]["path"] == "shared-fields.profile.md"
            assert ("qualifications" in fields) == has_qualifications
assert installed_config.explanation_graphs is not None
for path in ("modelers/compact/semantic-areas",):
    shipped = resource_root / path
    assert list(shipped.rglob("*.md")) and list(shipped.rglob("*.mmd"))
for group in ("state-and-subsystem", "architecture", "domain", "verification"):
    context = GuidanceContext.from_package(package, group=group)
    for stage in ("preparation", "discovery", "authoring", "reconciliation", "final-review"):
        paths, areas, _ = _resolve(context, stage)
        assert paths and areas
        assert all(path.is_file() and path.is_relative_to(resource_root) for path in paths), paths
        if stage in ("authoring", "reconciliation", "final-review"):
            assert resource_root / "guidance/readable-technical-prose.md" in paths

context = CapturedFile(FileSelection("repo:fixture", "model/corpus-context.yaml"), json.dumps({
    "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/corpus-context",
    "layout_version": "0.8.0", "namespace": "queue",
    "modeler": {"id": "compact", "revision": 1},
    "modeled_system": [{"id": "queue:system", "title": "Queue", "repositories": ["repo:fixture"]}],
    "corpus": "corpus:queue",
    "system": "queue:system", "documents": [],
}).encode())
assert select_layout(Path(tooling), context)["id"] == "corpus-layout"
layout = load_layout(Path(tooling), Path(tooling)/"contracts/continuous-assurance/semantic-area-layout-labels.yaml")
structural = read_markdown(layout["markdown"]["facet"], "# Queue\n")
assert not structural["diagnostics"], structural
assert structural["records"][0]["entity"] == "facet"
assert validate_area_documents(Path(tooling), Path(tooling)/"maintained-areas/architecture") == []
# Compiling the packaged bindings exercises both opa check and opa build.
with patch.dict("os.environ", {"PATH": "", "OPA": "/missing/host/opa"}):
    assert validate_semantic_area(resource_root, package / "semantic-areas/architecture") == []

scripts = {entry.name: entry for entry in distribution.entry_points if entry.group == "console_scripts"}
assert set(scripts) == {"ca", "agent-tools", "corpus-mcp"}
assert scripts["corpus-mcp"].value == "corpus_mcp.stdio:main"
for command in ("corpus-mcp",):
    mcp_entry = next(
        entry for distribution in importlib.metadata.distributions(path=[installed])
        for entry in distribution.entry_points
        if entry.group == "console_scripts" and entry.name == command
    )
    try:
        mcp_entry.load()(["--help"])
    except SystemExit as result:
        assert result.code == 0
    else:
        raise AssertionError("The installed command did not process --help: " + command)

assert RESOURCE_ROOT.is_relative_to(installed)
assert not (Path(tooling) / "apps").exists()
try:
    scripts["ca"].load()(["browse", "--help"])
except SystemExit as result:
    assert result.code == 0
else:
    raise AssertionError("The installed command did not process --help")

config = DesignExplorerConfig.load(Path(tooling))
runtime = DesignExplorerRuntime(
    Path(tooling), source_root=Path(corpus),
)
server = create_server("127.0.0.1", 0, config, runtime, allow_port_fallback=False)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
from continuous_assurance_design_explorer.client import ExplorerSession
base = server.access.origin
try:
    for route in (
        "/", "/semantic-areas/", "/continuous-assurance/",
        "/assets/design-explorer/theme-shell.js", "/assets/design-explorer/design-explorer.css",
        "/assets/continuous-assurance/app.mjs", "/assets/semantic-model/app.js",
        "/launch", "/assets/design-explorer/launch.js", "/assets/continuous-assurance/session.mjs",
        "/visualizer-core/api.js", "/visualizer-core/styles/workspace.css",
        "/graph-core/layout/region-grid.js", "/mermaid-core/diagram.js",
    ):
        with urlopen(base + route, timeout=10) as response:
            assert response.status == 200, route
            assert response.read(), route
    with server.access.launch_file() as path:
        client = ExplorerSession(path)
        with client.open("/api/design-explorer/continuous-assurance/system", timeout=20) as response:
            system = json.load(response)
            assert response.status == 200
    assert system["build_id"], system
    assert system["snapshot_id"], system
    assert system["compilation"] == "complete", system
    assert len(system["reading"]) == 2, system
    assert system["validation"]["outcome"] == "pass", system
    assert system["validation"]["diagnostics"] == []
    # The fixture's producer uses the same release as this wheel. Its retained
    # report identifies that producer; preparation identifies the reader.
    assert system["validation"]["execution"]["software_release"] == distribution.version
    assert system["qualification"]["method"] == "recorded-model-lifecycle"
    assert system["qualification"]["preparation"]["software_release"] == distribution.version
finally:
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()
    assert not thread.is_alive()

for name, module in tuple(sys.modules.items()):
    if name.startswith(("continuous_assurance", "agent_tools", "corpus_mcp", "corpus_service")):
        if getattr(module, "__file__", None):
            assert Path(module.__file__).is_relative_to(installed), (name, module.__file__)
assert not any(name.startswith("tools.") for name in sys.modules)
"""
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            probe,
            str(installed),
            str(tooling),
            str(corpus),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_source_archive_rebuilds_the_owned_runtime(tmp_path):
    archives = tmp_path / "archives"
    result = subprocess.run(
        ["uv", "build", "--sdist", "--offline", "--out-dir", str(archives)],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=240,
        env={**os.environ, "UV_OFFLINE": "true"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    source_archive, = archives.glob("*.tar.gz")
    with tarfile.open(source_archive) as archive:
        archive.extractall(tmp_path / "source", filter="data")
    source, = (tmp_path / "source").iterdir()
    assert not (source / ".git").exists()
    draft = source / "src/continuous_assurance/untracked_draft.py"
    draft.write_text("# Local draft in the unpacked source distribution.\n")
    for backend in ("__init__.py", "package_build.py", "opa_wheel.py", "package_backend.py"):
        assert (source / "tools" / backend).is_file()
    wheels = tmp_path / "wheels"

    def build_from_archive():
        return subprocess.run(
            ["uv", "build", "--wheel", "--offline", "--out-dir", str(wheels)],
            cwd=source, capture_output=True, text=True, timeout=240,
            env={**os.environ, "UV_OFFLINE": "true"},
        )

    result = build_from_archive()
    assert result.returncode == 0, result.stdout + result.stderr
    wheel, = wheels.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        assert "continuous_assurance/untracked_draft.py" not in archive.namelist()
        data_file, = (path for path in archive.namelist() if ".data/" in path)
        assert data_file.endswith(".data/data/share/continuous-assurance/marketplace/.claude-plugin/marketplace.json")
        assert archive.read(data_file) == (source / "distribution/toolkit-marketplace/.claude-plugin/marketplace.json").read_bytes()
        assert {name.split("/")[0] for name in archive.namelist()
                if ".dist-info/" not in name and ".data/" not in name} == IMPORT_NAMESPACES

    # Neither a path outside the archive nor an unlisted link destination can
    # supply the bytes of an archived source. A bare directory has no inventory.
    manifest = source / "ca-sdist-files.json"
    link = source / "linked-draft.py"
    link.symlink_to(draft)
    for entries, diagnostic in [(["../draft"], "Invalid distribution source path"),
                                (["linked-draft.py"], "links outside the selected files"),
                                (None, "Build from the Git checkout or an unpacked")]:
        if entries is None:
            manifest.unlink()
        else:
            manifest.write_text(json.dumps(entries))
        rejected = build_from_archive()
        assert rejected.returncode != 0 and diagnostic in rejected.stderr
