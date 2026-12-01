"""Qualify the production stdio process with recorded lifecycle qualification and real SDK clients.

One disposable model supplies prior policy validation. Each process compiles
once; probes reject validation, repeated preparation, and post-startup parsing.
A copied checkout remains readable without inheriting private qualification.
Queries reuse migrated HTTP-harness assertions; raw pipes own EOF and stdout checks.
"""

import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml
from jsonschema import Draft202012Validator
from mcp import Client, ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client

from continuous_assurance.corpus_snapshots.models import CorpusSnapshot
from continuous_assurance.corpus_snapshots.validation import validate_snapshot
from continuous_assurance.graph_access import GraphAccess
from continuous_assurance.repository_files import software_release
from continuous_assurance.model_workspace import associate_model
from tests.integration.runtime import reader_support
from tests.integration.runtime.reader_support import record_validation, commit
from mcp_assertions import (
    assert_actionable_rejections, assert_runnable_example, assert_focused_context,
    assert_graph_support, assert_scoped_connections, assert_inventory_reports,
    assert_registry_queries, assert_file_navigation_is_excluded_from_mcp,
    assert_empty_path_queries, assert_search_queries, assert_file_evidence, assert_reading, assert_graph_queries,
)


# Register the shared pytest fixture chain under the names its consumers request.
repository = reader_support.repository
compilation_inputs = reader_support.compilation_inputs
base_validation_inputs = reader_support.validation_inputs
recorded_workspace = reader_support.recorded_workspace


class SelectedClient:
    """Supply the handles explicitly selected by this test session."""
    def __init__(self, client, opened):
        self.client, self.opened = client, opened

    async def call_tool(self, name, arguments):
        if not arguments and name == "corpus_status":
            arguments = {"workspace_id": self.opened["workspace_id"]}
        elif not arguments and name == "corpus_snapshot":
            arguments = {"snapshot_id": self.opened["status"]["snapshot_id"]}
        return await self.client.call_tool(name, arguments)

    async def list_tools(self):
        return await self.client.list_tools()


@pytest.fixture
def validation_inputs(base_validation_inputs):
    inputs = base_validation_inputs
    model = inputs.corpus
    context_path = model / "source-references.yaml"
    context = yaml.safe_load(context_path.read_text())
    for reference in context["source_reference"]:
        reference.pop("uri")
        reference.pop("revision")
        reference.update(source="local-files", repository=yaml.safe_load((model / "source.yaml").read_text())["repository"][0]["id"],
                         path="src/Current ü.py", lines={"start": 2, "end": 4})
    context_path.write_text(yaml.safe_dump(context))
    # Preserve the old transport fixture's independent column-order and support
    # cases before producing the recorded validation consumed by this suite.
    for relative, header in (
        ("architecture/subsystem/queue.md", "| Responsibility | Required Outcome | Selected or Required By | Source Support |"),
        ("architecture/decision/queue-capacity.md", "| Operational consideration | Explanation |"),
    ):
        path = model / relative
        text = path.read_text(encoding="utf-8")
        start, stop = text.index(header), text.index("\n\n", text.index(header))
        table = "\n".join("|" + "|".join(reversed(line.split("|")[1:-1])) + "|"
                          for line in text[start:stop].splitlines())
        path.write_text(text[:start] + table + text[stop:])
    path = model / "architecture/decision/queue-capacity.md"
    text = path.read_text()
    row = next(line for line in text.splitlines() if line.startswith("| governs-admission |"))
    path.write_text(text.replace(row, "\n".join(
        row.replace("governs-admission", f"governs-admission-{number}", 1) for number in range(3))))
    return inputs


def command(workspace, source=None):
    return ["--tooling-root", str(workspace.tooling_root)]


@pytest.mark.parametrize("fault", ["empty-root", "missing-input", "missing-output", "malformed-input"])
def test_stdio_rejects_unusable_contracts_before_serving_an_empty_model(tmp_path, fault):
    repository = Path(__file__).resolve().parents[3]
    source, tooling = tmp_path / "source", tmp_path / "tooling"
    source.mkdir()
    tooling.mkdir()
    if fault != "empty-root":
        shutil.copytree(repository / "contracts", tooling / "contracts")
        schemas = tooling / "contracts/continuous-assurance/schemas"
        if fault == "malformed-input":
            (schemas / "mcp-graph-query.schema.yaml").write_text("{broken")
        else:
            name = "mcp-graph-query" if fault == "missing-input" else "graph-result"
            (schemas / f"{name}.schema.yaml").unlink()
    result = subprocess.run([sys.executable, "-m", "corpus_mcp.stdio",
        "--tooling-root", str(tooling)],
        input="", text=True, capture_output=True, cwd=tmp_path, timeout=30)
    assert result.returncode == 1 and result.stdout == "", result
    assert "corpus.startup-failed" in result.stderr and "Traceback" not in result.stderr


@asynccontextmanager
async def client_process(workspace, temporary, name, source=None):
    evidence = temporary / f"{name}.json"
    log = temporary / f"{name}.stderr"
    bootstrap = Path(__file__).with_name("stdio_probe.py").read_text()
    parameters = StdioServerParameters(command=sys.executable,
        args=["-c", bootstrap, *command(workspace, source)], cwd=temporary,
        env={"CA_TEST_EVIDENCE": str(evidence), "OPA": "/must-not-run-policies",
             "HOME": str(Path.home()), "USERPROFILE": str(Path.home())})
    with log.open("w", encoding="utf-8") as stderr:
        async with stdio_client(parameters, errlog=stderr) as streams:
            async with ClientSession(*streams, read_timeout_seconds=60) as client:
                initialized = await client.initialize()
                assert initialized.server_info.name == "corpus-mcp"
                assert initialized.server_info.version == software_release()
                opened = await client.call_tool("open_workspace", {"source_root": str(source or workspace.source_root)})
                assert not opened.is_error, opened
                payload = json.loads(evidence.read_text())
                assert not validate_snapshot(payload, tooling_root=workspace.tooling_root)
                yield SelectedClient(client, opened.structured_content), CorpusSnapshot._capture(payload)
    assert json.loads(evidence.with_suffix(".counts.json").read_text()) == {"reads": 1, "loads": 1, "compiles": 1}
    assert "preparation stdout probe" in log.read_text()


def test_stdio_queries_and_process_isolation(recorded_workspace, tmp_path):
    workspace, health, _, _ = recorded_workspace
    # A second checkout deliberately retains the same source commit and model
    # identities; paths and process-owned handles must still remain isolated.
    other = tmp_path / "another checkout λ"
    shutil.copytree(workspace.source_root, other)
    other_model = tmp_path / "other-model"
    shutil.copytree(workspace.model_root, other_model)
    associate_model(other, other_model, tooling_root=workspace.tooling_root)
    async def exercise():
        async with client_process(workspace, tmp_path, "first") as (client, snapshot):
            direct = GraphAccess(snapshot, tooling_root=workspace.tooling_root)
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            assert set(tools) == {"open_workspace", "close_workspace", "corpus_status", "corpus_snapshot", "graph_query", "read_facet", "read_aspect"}
            assert all(t.annotations.read_only_hint and not t.annotations.destructive_hint for t in tools.values())
            description = (await client.call_tool("corpus_snapshot", {})).structured_content
            status = (await client.call_tool("corpus_status", {})).structured_content
            for name, payload in (("corpus_snapshot", description), ("corpus_status", status)):
                Draft202012Validator(tools[name].output_schema).validate(payload)
                assert "qualification" in payload, payload
                assert payload["qualification"]["validation"] == health
                assert payload["selection_context"]["source_root"] == str(workspace.source_root)
                assert payload["provenance"]["analyzed_source_revision"] == health["source_revision"]["commit"]
            assert status["snapshot_id"] == snapshot.id
            assert description["selection_context"]["repository_ids"] == list(workspace.repository_ids)
            for assertion in (assert_focused_context, assert_graph_support, assert_scoped_connections,
                              assert_inventory_reports, assert_registry_queries, assert_empty_path_queries,
                              assert_search_queries):
                await assertion(client, direct, snapshot, workspace.tooling_root)
            await assert_graph_queries(client, direct, snapshot, workspace.tooling_root)
            await assert_file_evidence(client, direct, snapshot)
            await assert_file_navigation_is_excluded_from_mcp(client, direct, snapshot)
            await assert_actionable_rejections(client, snapshot.id)
            await assert_runnable_example(client, tools, direct)
            await assert_reading(client, direct, snapshot, workspace.tooling_root)
            base = {"snapshot_id": snapshot.id, "operation": "select", "limit": 1}
            page = (await client.call_tool("graph_query", {"request": base})).structured_content
            assert page["next_cursor"]
            facet = next(n for n in snapshot.graph["nodes"] if n["node_kind"] == "facet"
                         and n["location"]["path"].endswith("architecture/subsystem/queue.md"))
            arguments = {"snapshot_id": snapshot.id, "facet_id": facet["id"]}
            before = await client.call_tool("read_facet", arguments)
            path = workspace.model_root / facet["location"]["path"]
            # Existing processes retain their capture while the producer edits
            # and requalifies the model for newly opened processes.
            text = path.read_text()
            # Cross the MCP page boundary with individually valid Markdown paragraphs.
            paragraph = ("Workspace reading continuation α. " * 100).rstrip()
            large_text = "\n\n".join([paragraph] * 70)
            path.write_text(text.replace("# ", "# Reviewed ", 1).replace(
                "### Scope\n", "### Scope\n\n" + large_text, 1), encoding="utf-8")
            assert (await client.call_tool("read_facet", arguments)).content[0].text == before.content[0].text
            latest = (await client.call_tool("corpus_status", {})).structured_content
            assert latest["snapshot_id"] == status["snapshot_id"]
            assert latest["model_status"]["observed_at"] >= status["model_status"]["observed_at"]
            assert latest["qualification"] == status["qualification"]
            qualification, report = record_validation(workspace)
            assert qualification and report["outcome"] == "pass"
            ids = {snapshot.id}
            for name, source in (("same-checkout-client", workspace.source_root), ("other-checkout", other)):
                async with client_process(workspace, tmp_path, name, source) as (second, next_snapshot):
                    assert next_snapshot.id not in ids
                    ids.add(next_snapshot.id)
                    current = (await second.call_tool("corpus_snapshot", {})).structured_content
                    assert current["selection_context"]["source_root"] == str(source.resolve())
                    if source == other:
                        assert next_snapshot.qualification is None and "qualification" not in current
                        assert current["model_status"]["qualification"] == "author-reported"
                    else:
                        assert current["model_status"]["qualification"] == "locally-verified"
                    for tool, request in (("corpus_snapshot", {"snapshot_id": snapshot.id}),
                                          ("read_facet", arguments),
                                          ("graph_query", {"request": {**base, "cursor": page["next_cursor"]}})):
                        rejected = await second.call_tool(tool, request)
                        assert rejected.is_error and rejected.structured_content["error"]["code"] == "snapshot-mismatch"
                    rebound = await second.call_tool("graph_query", {"request": {
                        **base, "snapshot_id": next_snapshot.id, "cursor": page["next_cursor"]}})
                    assert rebound.is_error and rebound.structured_content["error"]["code"] == "invalid-cursor"
                    reading = await second.call_tool("read_facet", {**arguments, "snapshot_id": next_snapshot.id})
                    assert not reading.is_error
                    assert (reading.content[0].text != before.content[0].text) is (source == workspace.source_root)
                    if source == workspace.source_root:
                        boundary = next(n for n in next_snapshot.graph["nodes"]
                                        if n["node_kind"] == "aspect" and n["owner"] == facet["id"]
                                        and n["heading"]["text"] == "Boundary")
                        for kind, identity in (("facet", facet["id"]), ("aspect", boundary["id"])):
                            request = {"snapshot_id": next_snapshot.id, kind + "_id": identity}
                            first = await second.call_tool("read_" + kind, request)
                            metadata = first.structured_content
                            assert metadata["next_cursor"] and not metadata["complete"]
                            final = await second.call_tool("read_" + kind, {**request, "cursor": metadata["next_cursor"]})
                            assert final.structured_content["complete"] and final.structured_content["next_cursor"] is None
                            assert large_text in first.content[0].text + final.content[0].text
                            assert first.structured_content["text"] == first.content[0].text
                            assert final.structured_content["text"] == final.content[0].text
                            foreign = await client.call_tool("read_" + kind, {
                                **request, "snapshot_id": snapshot.id, "cursor": metadata["next_cursor"]})
                            assert foreign.is_error and foreign.structured_content["error"]["code"] == "invalid-cursor"
            following = await client.call_tool("graph_query", {"request": {**base, "cursor": page["next_cursor"]}})
            assert not following.is_error and following.structured_content["offset"] == 1
        log = (tmp_path / "first.stderr").read_text()
        assert "handler stdout probe" in log and "handler descriptor probe" in log
    asyncio.run(asyncio.wait_for(exercise(), 300))


def test_stdio_inspection_status_and_eof(recorded_workspace, tmp_path):
    workspace, health, _, _ = recorded_workspace
    args = [sys.executable, "-I", "-m", "continuous_assurance", "mcp", "serve", *command(workspace)]
    state_path = workspace.model_root / "state.yaml"
    saved = state_path.read_bytes()
    def rejected(code, launch=None):
        result = subprocess.run(launch or args, input="", text=True, capture_output=True, cwd=tmp_path, timeout=30)
        assert result.returncode == 1 and result.stdout == "", result
        assert code in result.stderr and "Traceback" not in result.stderr
    rejected("corpus.startup-failed", [sys.executable, "-m", "corpus_mcp.stdio",
        "--tooling-root", str(tmp_path / "missing tooling"),
        "--modeler-root", str(workspace.modeler_root)])
    async def inspect(expected, *, query=True):
        params = StdioServerParameters(command=sys.executable, args=args[1:], cwd=tmp_path,
                                       env={"HOME": str(Path.home()), "USERPROFILE": str(Path.home())})
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as raw:
                await raw.initialize()
                opened = await raw.call_tool("open_workspace", {"source_root": str(workspace.source_root)})
                assert not opened.is_error, opened
                client = SelectedClient(raw, opened.structured_content)
                status = (await client.call_tool("corpus_status", {})).structured_content
                assert "state" in status, status
                assert status["state"] == "ready"
                evidence = status["model_status"]
                assert expected in " ".join([evidence["message"], *evidence["diagnostics"]]), evidence
                if query:
                    request = {"snapshot_id": status["snapshot_id"], "operation": "select", "limit": 1}
                    answer = await client.call_tool("graph_query", {"request": request})
                    assert not answer.is_error and answer.structured_content["records"]
    state_path.unlink()
    asyncio.run(inspect("state.yaml"))
    state_path.write_text("{broken")
    asyncio.run(inspect("state.yaml"))
    state = yaml.safe_load(saved)
    state["attempt"].pop("completion")
    state["attempt"]["outcome"] = "in-progress"
    state_path.write_text(json.dumps(state))
    asyncio.run(inspect("qualification"))
    state_path.write_bytes(saved)
    source = workspace.source_root / "source.py"
    saved_source = source.read_bytes()
    source.write_text("dirty\n")
    asyncio.run(inspect("freshness was not verified"))
    source.write_bytes(saved_source)
    async def exchange():
        # tools/list carries the resolved output schemas in one JSON line.
        process = await asyncio.create_subprocess_exec(*args, cwd=tmp_path, limit=4 * 1024 * 1024,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            async def send(message):
                process.stdin.write((json.dumps(message) + "\n").encode())
                await process.stdin.drain()
            await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "EOF qualification", "version": "1"}}})
            initialized = json.loads(await asyncio.wait_for(process.stdout.readline(), 30))
            assert initialized["id"] == 1 and "result" in initialized
            await send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            await send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            listed = json.loads(await asyncio.wait_for(process.stdout.readline(), 30))
            assert listed["id"] == 2 and len(listed["result"]["tools"]) == 7
            process.stdin.close()
            stdout, stderr = await asyncio.wait_for(process.communicate(), 10)
            assert process.returncode == 0 and stdout == b"" and b"Traceback" not in stderr
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
    asyncio.run(exchange())
    # Closing before initialize is also a complete session boundary.
    ended = subprocess.run(args, input="", text=True, capture_output=True, cwd=tmp_path, timeout=30)
    assert ended.returncode == 0 and ended.stdout == ""
    example = Path(__file__).resolve().parents[3] / "contracts/continuous-assurance/examples/mcp-investigation.py"
    investigated = subprocess.run([sys.executable, str(example), "--source-root", str(workspace.source_root),
                                  *command(workspace)],
                                 text=True, capture_output=True, cwd=tmp_path, timeout=60)
    assert investigated.returncode == 0, investigated.stderr
    report = json.loads(investigated.stdout)
    assert report["reading"] and not report["gaps"] and "stopped" not in report
    commit(workspace.source_root)
    asyncio.run(inspect("freshness was not verified"))


@pytest.mark.parametrize("recorded_workspace", ["directory"], indirect=True)
def test_stdio_external_model_admission(recorded_workspace, tmp_path):
    workspace, _, _, external = recorded_workspace
    args = [sys.executable, "-m", "corpus_mcp.stdio", *command(workspace)]
    clean = subprocess.run(args, input="", text=True, capture_output=True, cwd=tmp_path, timeout=30)
    assert clean.returncode == 0 and clean.stdout == "", clean.stderr
    (external / "untracked.txt").write_text("Outside the selected model directory\n")
    dirty = subprocess.run(args, input="", text=True, capture_output=True, cwd=tmp_path, timeout=30)
    assert dirty.returncode == 0 and dirty.stdout == "", dirty.stderr


@pytest.mark.parametrize("mode", ["legacy", "auto"])
def test_stdio_registered_captures_read_and_close_without_callbacks(recorded_workspace, tmp_path, mode):
    """A host in a separate directory opens and reads by registration alone."""
    workspace = recorded_workspace[0]
    callbacks = []
    async def roots(context):
        callbacks.append("roots")
        return types.ListRootsResult(roots=[])

    async def consent(context, params):
        callbacks.append("elicitation")
        return types.ElicitResult(action="decline")
    async def exercise():
        parameters = StdioServerParameters(command=sys.executable,
            args=["-m", "corpus_mcp.stdio", *command(workspace)], cwd=tmp_path,
            env={"HOME": str(Path.home()), "USERPROFILE": str(Path.home())})
        async with Client(parameters, mode=mode, list_roots_callback=roots, elicitation_callback=consent) as client:
            opened = []
            for _ in range(2):
                result = await client.call_tool("open_workspace", {"source_root": str(workspace.source_root)})
                assert not result.is_error, result
                opened.append(result.structured_content)
            first, second = opened
            assert first["status"]["snapshot_id"] != second["status"]["snapshot_id"]
            snapshot = first["status"]["snapshot_id"]
            discovery = await client.call_tool("graph_query", {"request": {"snapshot_id": snapshot,
                "operation": "select", "selection": {"node_kind": "facet"}, "limit": 1}})
            facet = discovery.structured_content["records"][0]
            reading = await client.call_tool("read_facet", {"snapshot_id": snapshot, "facet_id": facet["id"]})
            assert reading.structured_content["identity"] == facet["id"]
            assert reading.structured_content["text"] == reading.content[0].text
            assert f"# {facet['label']}" in reading.content[0].text.splitlines()
            result = await client.call_tool("close_workspace", {"workspace_id": first["workspace_id"]})
            assert not result.is_error
            retired = await client.call_tool("corpus_snapshot", {"snapshot_id": first["status"]["snapshot_id"]})
            assert retired.is_error and retired.structured_content["error"]["code"] == "snapshot-mismatch"
            retained = await client.call_tool("corpus_snapshot", {"snapshot_id": second["status"]["snapshot_id"]})
            assert not retained.is_error
            assert not callbacks
    asyncio.run(exercise())
