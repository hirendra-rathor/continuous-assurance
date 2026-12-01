"""Workspace MCP metadata and retained query access, across the real reader seam.

Integration cases exercise MCP calls, workspace selection, and the compiled graph.
Startup units substitute SDK imports and installation metadata at the adapter boundary.
"""

import asyncio
import builtins
from importlib.metadata import PackageNotFoundError
import json
import shlex
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from jsonschema import Draft202012Validator

from continuous_assurance.contract_validation.schemas import SchemaConfigurationError, validate_payload
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.repository_files import InputError, ToolingConfigurationError
from continuous_assurance.yaml_loader import YamlLoadError
from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.model_workspace import prepare_workspace
from tests.lifecycle_test_support import register_fixture
from corpus_mcp import workspace as module
from corpus_mcp.mcp import create_mcp
from corpus_mcp.workspace import WorkspaceService
from tests.integration.runtime.reader_support import (
    repository, compilation_inputs, validation_inputs, recorded_workspace,
)


@pytest.fixture
def current_workspace(tmp_path):
    """Prepare current metadata and inspect the shipped model without lifecycle qualification."""
    tooling = Path(__file__).resolve().parents[3]
    fixture = tooling / "modelers/compact/qualification/fixtures/parcel-desk"
    source = tmp_path / "source"
    root = register_fixture(source)
    shutil.copy2(fixture / "desk.py", source / "desk.py")
    original = yaml.safe_load((fixture / "model/corpus-context.yaml").read_text())
    source_metadata = yaml.safe_load((fixture / "model/source.yaml").read_text())
    prepare_workspace(source, source_scope=".", modeler="compact", corpus_id=original["corpus"],
        namespace=original["namespace"], system_id=original["system"], repository_id="repo:fixture",
        tooling_root=tooling, accept_dirty=True, repository_url=source_metadata["repository"][0]["url"])
    model = root / "model"
    shutil.copytree(fixture / "model", model, dirs_exist_ok=True, ignore=shutil.ignore_patterns("corpus-context.yaml"))
    context = yaml.safe_load((model / "corpus-context.yaml").read_text())
    context["perspective"] = original["perspective"]
    (model / "corpus-context.yaml").write_text(yaml.safe_dump(context))
    return module.WorkspaceSelection.load(source, tooling_root=tooling)


def test_real_model_fault_preserves_reader_diagnostic_codes(current_workspace):
    workspace = current_workspace
    assert WorkspaceService(workspace).status()["state"] == "ready"
    # An unexpected dangling model file makes the real inspection reader return
    # loading diagnostics, exercising the path without substituted failures.
    (workspace.model_root / "model/scratch.txt").symlink_to("missing.txt")
    service = WorkspaceService.open(workspace.source_root, tooling_root=workspace.tooling_root)
    status = service.status()
    assert status["state"] == "unavailable"
    diagnostics = status["model_status"]["diagnostics"]
    assert any(d.startswith("corpus.input-selection-invalid: layout.unexpected-entry:") for d in diagnostics)
    assert len(diagnostics) == len(set(diagnostics))
    assert not validate_payload(workspace.tooling_root, "workspace-service-status", status)


def test_agent_tools_owns_selected_validation_in_both_command_surfaces(current_workspace, capsys):
    from agent_tools.cli import main as agent_main
    from continuous_assurance.cli import main
    workspace = current_workspace
    arguments = ["workspace", "inspect", "--source-directory", str(workspace.source_root),
                 "--model-directory", str(workspace.model_root), "--allowed-root", str(workspace.source_root), "--allowed-root", str(workspace.model_root)]
    for call, prefix in ((main, ["modeler"]), (agent_main, [])):
        assert call([*prefix, *arguments]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["operation"] == "workspace.inspect" and payload["outcome"] == "ready"
        assert payload["snapshot_id"] and payload["checkout_verified"] is False
    rejected = [*arguments[:-4], "--allowed-root", str(workspace.model_root)]
    assert main(["modeler", *rejected]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "corpus.workspace-access-denied"


def test_current_model_with_two_repositories_exposes_both_selectors(current_workspace):
    workspace = current_workspace
    path = workspace.model_root / "model/corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    context["modeled_system"][0]["repositories"].append("repo:companion")
    path.write_text(yaml.safe_dump(context))
    path = workspace.model_root / "model/source.yaml"
    source = yaml.safe_load(path.read_text())
    source["repository"].append({"id": "repo:companion", "name": "companion", "title": "Companion source"})
    path.write_text(yaml.safe_dump(source))
    service = WorkspaceService.open(workspace.source_root, tooling_root=workspace.tooling_root)
    assert service.config.bound_repository == "repo:fixture"
    server = create_mcp(service)
    async def exercise():
        tools = {tool.name: tool for tool in await server.list_tools()}
        for name in ("corpus_status", "corpus_snapshot"):
            result = await server.call_tool(name, {})
            assert not result.is_error, result
            payload = result.structured_content
            assert payload["selection_context"]["repository_ids"] == ["repo:companion", "repo:fixture"]
            Draft202012Validator(tools[name].output_schema).validate(payload)
            # These are graph selectors, independent of the locally bound Repository.
            for repository in payload["selection_context"]["repository_ids"]:
                query = await server.call_tool("graph_query", {"request": {
                    "snapshot_id": payload["snapshot_id"], "operation": "select",
                    "selection": {"repository": repository}, "limit": 1}})
                assert not query.is_error and query.structured_content["records"], query
            for invalid in ([], ["repo:fixture", "repo:fixture"]):
                payload["selection_context"]["repository_ids"] = invalid
                assert not Draft202012Validator(tools[name].output_schema).is_valid(payload)
    asyncio.run(exercise())


def test_advertised_integral_numbers_execute_and_preserve_continuation(current_workspace):
    service = WorkspaceService(current_workspace)
    snapshot = service.describe()["snapshot_id"]
    server = create_mcp(service)
    async def exercise():
        async def query(**options):
            result = await server.call_tool("graph_query", {"request": {
                "snapshot_id": snapshot, "operation": "select", **options}})
            assert not result.is_error, result
            return result.structured_content
        aspect = (await query(selection={"node_kind": "aspect"}, limit=1))["records"][0]["id"]
        for name, value, options in (
            ("limit", 5, {}), ("max_work", 10000, {}), ("max_depth", 3, {}),
            ("content_limit", 65536, {"operation": "content", "identity": aspect}),
            ("markdown_limit", 200000, {"operation": "markdown", "identity": aspect}),
            ("support_limit", 200, {"operation": "summaries", "identity": aspect}),
            ("excerpt_limit", 80, {"operation": "search", "text": "request"}),
            ("max_response_bytes", 65536, {"operation": "context", "identities": [aspect]}),
        ):
            integer = await query(**options, **{name: value})
            integral_float = await query(**options, **{name: float(value)})
            assert integral_float == integer, name
        first = await query(limit=1.0)
        following = await query(limit=1, cursor=first["next_cursor"])
        assert following["offset"] == 1
    asyncio.run(exercise())


@pytest.mark.unit
@pytest.mark.parametrize('dependency,origin,pinned', [
    ("mcp", None, True),
    ("anyio", json.dumps({"url": "https://github.com/hirendra-rathor/continuous-assurance.git",
                         "vcs_info": {"vcs": "git", "commit_id": "a" * 40}}), False),
    ("mcp", "{broken", False), ("mcp", "unavailable", False),
])
def test_missing_mcp_dependency_preserves_release_version(monkeypatch, tmp_path, capsys, dependency, origin, pinned):
    from corpus_mcp import stdio
    def distribution(name):
        if origin == "unavailable":
            raise PackageNotFoundError(name)
        return SimpleNamespace(version="0.9.0", read_text=lambda _: origin)
    monkeypatch.setattr(stdio, "metadata", SimpleNamespace(distribution=distribution,
        PackageNotFoundError=PackageNotFoundError), raising=False)
    original = builtins.__import__
    def without_mcp(name, *args, **kwargs):
        if name == 'mcp':
            raise ModuleNotFoundError("Missing MCP dependency", name=dependency)
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', without_mcp)
    python = "/runtime with 'quotes'/bin/python"
    monkeypatch.setattr(stdio.sys, 'executable', python)
    assert stdio.main(['--tooling-root', str(tmp_path)]) == 2
    output = capsys.readouterr()
    assert output.out == ''
    command = shlex.split(output.err.splitlines()[1])
    assert command == [python, '-I', '-m', 'continuous_assurance', 'upgrade',
                       *(['--version', '0.9.0'] if pinned else [])]
    assert "Required MCP dependencies are missing" in output.err
    assert "automatically selects PyPI or GitHub" in output.err


def test_workspace_metadata_and_queries_retain_one_read(recorded_workspace, monkeypatch):
    selection, health, _, _ = recorded_workspace
    reads = []
    original = module.read_workspace
    def read(workspace, **kwargs):
        reads.append(workspace)
        return original(workspace, **kwargs)
    monkeypatch.setattr(module, "read_workspace", read)
    service = WorkspaceService(selection)
    def forbidden(*args, **kwargs):
        pytest.fail("Queries cannot reread or prepare the workspace")
    monkeypatch.setattr(module, "read_workspace", forbidden)
    description = service.describe()
    status = service.status()
    assert reads == [selection]
    assert description["selection_context"] == {**selection.context, "repository_ids": list(selection.repository_ids)}
    assert description["provenance"]["analyzed_source_revision"] == health["source_revision"]["commit"]
    assert description["qualification"]["validation"] == health
    assert status["qualification"] == description["qualification"]
    assert status["snapshot_id"] == description["snapshot_id"]
    assert not validate_payload(selection.tooling_root, "snapshot-description", description)
    assert not validate_payload(selection.tooling_root, "workspace-service-status", status)
    assert not hasattr(service, "reload")
    description["qualification"]["validation"]["outcome"] = "fail"
    assert service.describe()["qualification"]["validation"]["outcome"] == "pass"
    mcp = create_mcp(service)
    async def exercise():
        tools = {tool.name: tool for tool in await mcp.list_tools()}
        assert set(tools) == {"corpus_status", "corpus_snapshot", "graph_query", "read_facet", "read_aspect"}
        for name in ("corpus_snapshot", "corpus_status"):
            answer = await mcp.call_tool(name, {})
            assert not answer.is_error, answer
            Draft202012Validator(tools[name].output_schema).validate(answer.structured_content)
        request = {"snapshot_id": status["snapshot_id"], "operation": "select", "limit": 1}
        first = await mcp.call_tool("graph_query", {"request": request})
        assert not first.is_error and first.structured_content["next_cursor"]
        following = await mcp.call_tool("graph_query", {"request": {
            **request, "cursor": first.structured_content["next_cursor"]}})
        assert not following.is_error and following.structured_content["offset"] == 1
        # A workspace has no catalog mapping; unknown IDs still keep core errors.
        rejected = await mcp.call_tool("graph_query", {"request": {
            **request, "selection": {"repository": "repo:unknown"}}})
        assert rejected.is_error and rejected.structured_content["error"]["code"] == "identity-not-found"
    asyncio.run(exercise())
    for snapshot_id in ("other-process", ""):
        with pytest.raises(GraphAccessError):
            service.describe(snapshot_id)


def test_empty_model_serves_status_without_a_snapshot(tmp_path):
    from pathlib import Path
    source = tmp_path / "source"
    register_fixture(source)
    service = WorkspaceService.open(source, tooling_root=Path(__file__).resolve().parents[3])
    status = service.status()
    assert status["state"] == "unavailable" and status["model_status"]["diagnostics"]
    assert not validate_payload(service.config.tooling_root, "workspace-service-status", status)
    with pytest.raises(GraphAccessError) as refused:
        service.describe()
    assert refused.value.code == "scope-unavailable"
    async def exercise():
        server = create_mcp(service)
        result = await server.call_tool("corpus_status", {})
        assert not result.is_error and result.structured_content["state"] == "unavailable"
        result = await server.call_tool("corpus_snapshot", {})
        assert result.is_error and result.structured_content["error"]["code"] == "scope-unavailable"
    asyncio.run(exercise())


@pytest.mark.unit
@pytest.mark.parametrize("boundary,fault,code", [
    ("read_workspace", InputError("corpus.input-path-invalid", "Unsafe payload path"), "corpus.input-path-invalid"),
    ("recorded_status", InputError("corpus.input-selection-invalid", "Invalid recorded metadata"), "corpus.input-selection-invalid"),
    ("recorded_status", OSError("Unreadable status record"), "corpus.source-unavailable"),
    ("recorded_status", ValueError("Invalid status record"), "corpus.input-selection-invalid"),
    ("recorded_status", YamlLoadError("Malformed status YAML"), "corpus.input-selection-invalid"),
])
def test_content_faults_during_capture_leave_status_available(tmp_path, monkeypatch, boundary, fault, code):
    tooling = Path(__file__).resolve().parents[3]
    workspace = SimpleNamespace(source_root=tmp_path, model_root=tmp_path / ".assurance", tooling_root=tooling)
    # A failed status capture must not retain an earlier qualification or graph.
    monkeypatch.setattr(module, "read_workspace", lambda workspace, **kwargs: SimpleNamespace(qualification={"method": "recorded-model-lifecycle"}))
    def reject(*args, **kwargs):
        raise fault
    monkeypatch.setattr(module, boundary, reject)
    service = WorkspaceService(workspace)
    status = service.status()
    assert status["state"] == "unavailable"
    assert status["model_status"]["qualification"] == "inspection-only"
    assert status["model_status"]["diagnostics"] == [f"{code}: {fault}"]
    assert not validate_payload(tooling, "workspace-service-status", status)


@pytest.mark.unit
@pytest.mark.parametrize("fault", [ToolingConfigurationError("Missing resource"), SchemaConfigurationError("Invalid schema")])
def test_runtime_configuration_faults_remain_startup_errors(monkeypatch, fault):
    def reject(*args, **kwargs):
        raise fault
    monkeypatch.setattr(module, "read_workspace", reject)
    with pytest.raises(type(fault), match=str(fault)):
        WorkspaceService(SimpleNamespace())


def test_relative_tooling_root_is_canonical_for_unreadable_workspaces(tmp_path, monkeypatch):
    tooling = Path(__file__).resolve().parents[3]
    register_fixture(tmp_path)
    monkeypatch.chdir(tooling.parent)
    service = WorkspaceService.open(tmp_path, tooling_root=Path(tooling.name))
    assert service.config.tooling_root == tooling
    server = create_mcp(service)
    assert len(asyncio.run(server.list_tools())) == 5


@pytest.mark.parametrize("content,message", [
    (b"corpus: [", "expected"),
    (b"corpus: " + b"[" * 1000 + b"]" * 1000, "YAML nesting exceeds the loader's capacity."),
], ids=["syntax", "nesting"])
def test_unreadable_context_serves_workspace_status(recorded_workspace, content, message):
    workspace, _, _, _ = recorded_workspace
    (workspace.model_root / "model/corpus-context.yaml").write_bytes(content)
    service = WorkspaceService.open(workspace.source_root, tooling_root=workspace.tooling_root)
    status = service.status()
    assert status["state"] == "unavailable" and "snapshot_id" not in status
    assert any(message in item for item in status["model_status"]["diagnostics"])
    assert not validate_payload(workspace.tooling_root, "workspace-service-status", status)

    async def exercise():
        server = create_mcp(service)
        result = await server.call_tool("corpus_status", {})
        assert not result.is_error and result.structured_content["state"] == "unavailable"
        result = await server.call_tool("corpus_snapshot", {})
        assert result.is_error and result.structured_content["error"]["code"] == "scope-unavailable"

    asyncio.run(exercise())


def test_unreadable_perspective_preserves_independent_queries(recorded_workspace):
    workspace, _, _, _ = recorded_workspace
    (workspace.model_root / "model/architecture/decision/queue-capacity.md").write_bytes(b"\xff")
    service = WorkspaceService(workspace)
    status = service.status()
    assert status["state"] == "ready" and status["model_status"]["qualification"] == "inspection-only", status
    available = {item["perspective"]: item["available"] for item in service.describe()["perspectives"]}
    assert available["queue-system:domain"] and not available["queue-system:architecture"]
    answer = service.query({"snapshot_id": status["snapshot_id"], "operation": "select", "limit": 1})
    assert answer["records"] and "queue-system:architecture" in answer["unavailable_perspectives"]


def test_unavailable_recorded_modeler_reports_status_and_preserves_model(recorded_workspace):
    import yaml
    workspace, _, _, _ = recorded_workspace
    path = workspace.model_root / "model/corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    context["modeler"]["revision"] += 20
    retained = yaml.safe_dump(context).encode()
    path.write_bytes(retained)
    result = WorkspaceService.open(workspace.source_root, tooling_root=workspace.tooling_root).status()
    assert result["state"] == "unavailable" and result["model_status"]["maintenance"] == "unavailable"
    assert result["model_status"]["diagnostics"] and "snapshot_id" not in result
    assert path.read_bytes() == retained


def test_imported_claim_never_becomes_trusted_mcp_qualification(recorded_workspace, monkeypatch, tmp_path):
    from tests.integration.runtime.reader_support import forbid_validation

    workspace, health, _, _ = recorded_workspace
    from tests.lifecycle_test_support import private_receipts
    private_receipts(monkeypatch, tmp_path / "fresh-operator")
    forbid_validation(monkeypatch)
    status = WorkspaceService(workspace).status()
    assert status["state"] == "ready"
    assert "qualification" not in status
    assert status["model_status"]["qualification"] == "author-reported"
    assert status["model_status"]["reported_validation"] == health
    assert status["model_status"]["maintenance"] == "unavailable"
    assert not (tmp_path / "fresh-operator").exists()
