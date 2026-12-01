"""Exercise a saved MCP registration with the driver's SDK and harness-owned pipes."""

import json
from pathlib import Path
import subprocess
import tempfile

import anyio
from jsonschema import Draft202012Validator
from mcp import ClientSession, types
from mcp.shared.message import SessionMessage

from .contracts import QualificationError
from .package_smoke import require, uses_workbench_contract, versions_match
from .skills_smoke import file_inventory, profile_environment


TOOLS = {"open_workspace", "close_workspace", "corpus_status", "corpus_snapshot", "graph_query", "read_facet", "read_aspect"}
INPUTS = {
    "open_workspace": {"source_root"}, "close_workspace": {"workspace_id"},
    "corpus_status": {"workspace_id"}, "corpus_snapshot": {"snapshot_id"},
    "graph_query": {"request"}, "read_facet": {"snapshot_id", "facet_id"},
    "read_aspect": {"snapshot_id", "aspect_id"},
}
MCP_EXPECTATION = "Saved registration negotiates MCP, lists tools, opens and closes an inspection-only fixture, and exits naturally on EOF."


def workspace_fixture(sandbox, host, metadata, version):
    """Provide the published server's workspace layout and a disposable operator home."""
    fixture = Path(tempfile.mkdtemp(prefix=f"MCP fixture {host} ", dir=sandbox.cwd))
    source = fixture / "source"
    profile = fixture / "operator"
    profile.mkdir()
    if uses_workbench_contract(version):
        model = source / ".assurance" / "model"
    else:
        git = source / ".git"
        (git / "refs" / "heads").mkdir(parents=True)
        (git / "objects").mkdir()
        (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="ascii")
        (git / "config").write_text("[core]\n\trepositoryformatversion = 0\n\tbare = false\n", encoding="ascii")
        model = fixture / "assurance-model" / "model"
        private = profile / ".continuous-assurance"
        private.mkdir(mode=0o700)
        registry = private / "config.json"
        registry.write_text(json.dumps({"clones": {str(git): {"clone_id": "smoke", "model_directory": str(model.parent)}}}), encoding="utf-8")
        registry.chmod(0o600)
    model.mkdir(parents=True)
    fixtures = Path(__file__).with_name("fixtures")
    context = json.loads((fixtures / "corpus-context.json").read_text())
    context["modeler"] = metadata["modeler"]
    context["perspective"][0]["version"] = metadata["domain_version"]
    (model / "corpus-context.yaml").write_text(json.dumps(context), encoding="utf-8")
    (model / "source.yaml").write_bytes((fixtures / "source.json").read_bytes())
    return source, profile


def unavailable_status(status):
    diagnostics = status.get("model_status", {}).get("diagnostics", [])
    require(status.get("state") == "unavailable" and not status.get("snapshot_id")
            and any("layout.count-invalid: perspective" in item for item in diagnostics),
            "smoke-mcp-status", "Expected unavailable content with a missing-perspective diagnostic and no snapshot.")


async def session_exchange(process, log, sandbox, source, version, observed):
    """Bridge pipes to public SDK streams while retaining all stdout for protocol QA."""
    incoming, read_stream = anyio.create_memory_object_stream(0)
    write_stream, outgoing = anyio.create_memory_object_stream(0)
    protocol_errors = []
    expect_roots = uses_workbench_contract(version)
    reader_done, writer_done = anyio.Event(), anyio.Event()

    async def reader():
        buffered = b""

        async def accept(line):
            try:
                if not line.endswith(b"\n"):
                    raise ValueError("MCP stdout ended with an incomplete newline-delimited frame.")
                message = SessionMessage(types.jsonrpc_message_adapter.validate_json(line, by_name=False))
            except ValueError as exc:
                protocol_errors.append(str(exc))
                message = exc
            try:
                await incoming.send(message)
            except (anyio.BrokenResourceError, anyio.ClosedResourceError):
                # Continue parsing trailing output after the session closes.
                pass

        try:
            async with incoming:
                while chunk := await anyio.to_thread.run_sync(process.stdout.read1, 65536, abandon_on_cancel=True):
                    # Keep bytes as they arrive, including an unterminated frame
                    # from a server that remains alive until the deadline.
                    log.write(chunk)
                    log.flush()
                    buffered += chunk
                    while b"\n" in buffered:
                        line, _, buffered = buffered.partition(b"\n")
                        await accept(line + b"\n")
                if buffered:
                    await accept(buffered)
        finally:
            reader_done.set()

    async def writer():
        try:
            async with outgoing:
                async for message in outgoing:
                    data = (message.message.model_dump_json(by_alias=True, exclude_unset=True) + "\n").encode()
                    await anyio.to_thread.run_sync(process.stdin.write, data, abandon_on_cancel=True)
                    await anyio.to_thread.run_sync(process.stdin.flush, abandon_on_cancel=True)
        finally:
            writer_done.set()

    async def roots(context):
        observed["roots_requested"] = True
        fixture_roots = [types.Root(uri=source.resolve().as_uri())] if expect_roots else []
        return types.ListRootsResult(roots=fixture_roots)

    async def decline(context, params):
        observed["elicitation_requested"] = True
        return types.ElicitResult(action="decline")

    async def call(client, name, arguments):
        result = await client.call_tool(name, arguments)
        observed[name] = result.model_dump(mode="json", by_alias=True, exclude_none=True)
        require(not result.is_error and isinstance(result.structured_content, dict),
                "smoke-mcp-tool", f"{name} returned a tool error or no structured result.")
        return result.structured_content

    with anyio.fail_after(sandbox.timeout):
        async with anyio.create_task_group() as group:
            group.start_soon(reader)
            group.start_soon(writer)
            try:
                async with ClientSession(read_stream, write_stream, list_roots_callback=roots, elicitation_callback=decline,
                                         read_timeout_seconds=sandbox.timeout) as client:
                    initialized = await client.initialize()
                    observed["initialize"] = initialized.model_dump(mode="json", by_alias=True)
                    require(initialized.server_info.name == "corpus-mcp"
                            and versions_match(version, initialized.server_info.version),
                            "smoke-mcp-identity", "MCP server identity differs from the candidate.")
                    listed = await client.list_tools()
                    observed["tools"] = [tool.model_dump(mode="json", by_alias=True) for tool in listed.tools]
                    require({tool.name for tool in listed.tools} == TOOLS and len(listed.tools) == len(TOOLS),
                            "smoke-mcp-tools", "MCP tool inventory differs from the required seven tools.")
                    for tool in listed.tools:
                        require(isinstance(tool.input_schema, dict) and bool(tool.input_schema)
                                and isinstance(tool.output_schema, dict) and bool(tool.output_schema),
                                "smoke-mcp-tools", f"Missing input/output schema for {tool.name}.")
                        Draft202012Validator.check_schema(tool.input_schema)
                        Draft202012Validator.check_schema(tool.output_schema)
                        require(tool.input_schema.get("type") == "object"
                                and set(tool.input_schema.get("required", [])) == INPUTS[tool.name]
                                and INPUTS[tool.name] <= set(tool.input_schema.get("properties", {})),
                                "smoke-mcp-tools", f"Unexpected required arguments for {tool.name}.")
                    opened = await call(client, "open_workspace", {"source_root": str(source)})
                    handle = opened.get("workspace_id")
                    require(isinstance(handle, str) and bool(handle), "smoke-mcp-open", "No workspace handle was returned.")
                    unavailable_status(opened["status"])
                    status = await call(client, "corpus_status", {"workspace_id": handle})
                    unavailable_status(status)
                    closed = await call(client, "close_workspace", {"workspace_id": handle})
                    require(closed.get("workspace_id") == handle and closed.get("closed") is True,
                            "smoke-mcp-close", "The server did not close the selected workspace.")
                await read_stream.aclose()
                await write_stream.aclose()
                await writer_done.wait()
                process.stdin.close()
                observed["stdin_closed"] = True
                # The SDK transport normally cleans up its own child, hiding
                # forced termination. Here the harness owns that distinction.
                await anyio.to_thread.run_sync(process.wait, abandon_on_cancel=True)
                await reader_done.wait()
                observed["returncode"] = process.returncode
                require(process.returncode == 0, "smoke-mcp-exit", f"MCP exited {process.returncode}.")
                require(not protocol_errors, "smoke-mcp-protocol", "MCP stdout contained non-protocol output: " + "; ".join(protocol_errors))
                require(bool(observed.get("roots_requested")) == expect_roots, "smoke-mcp-roots",
                        "The server's roots request disagrees with the published workspace contract.")
                require(not observed.get("elicitation_requested"), "smoke-mcp-elicitation", "The server requested input for the prepared fixture.")
            finally:
                group.cancel_scope.cancel()


def exchange_error(exc):
    if isinstance(exc, BaseExceptionGroup):
        return exchange_error(exc.exceptions[0])
    if isinstance(exc, QualificationError):
        return exc
    return QualificationError("smoke-mcp-timeout" if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired))
                              else "smoke-mcp-exchange", str(exc) or type(exc).__name__)


def mcp_check(checker, host, registration, request):
    def exercise():
        sandbox = checker.sandbox
        observed = checker.observe(f"{host}-mcp", {"registration": registration})
        metadata = observed["fixture_metadata"] = checker.probe("workspace-metadata")
        source, profile = workspace_fixture(sandbox, host, metadata, request["version"])
        observed["source_root"] = str(source)
        before = file_inventory(source.parent)
        with profile_environment(sandbox, host):
            sandbox.env.update(HOME=str(profile), USERPROFILE=str(profile))
            with sandbox.process(f"smoke-{host}-mcp", [registration["command"], *registration["args"]], interactive=True) as (process, log, record):
                try:
                    anyio.run(session_exchange, process, log, sandbox, source, request["version"], observed)
                except Exception as exc:
                    failure = exchange_error(exc)
                    record["timed_out"] = failure.code == "release-qualification.smoke-mcp-timeout"
                    raise failure from exc
                finally:
                    observed["returncode"] = process.poll()
        observed["fixture_unchanged"] = before == file_inventory(source.parent)
        require(observed["fixture_unchanged"], "smoke-mcp-mutation", "MCP changed the static fixture or produced model artifacts.")
        return observed

    if registration is not None:
        checker.check(f"{host}-mcp", exercise)
