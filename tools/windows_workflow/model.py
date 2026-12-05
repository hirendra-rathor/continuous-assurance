"""Qualify registry recovery, then author and read an installed model on NTFS."""

import asyncio
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from queue import Queue
from threading import Thread

from continuous_assurance_design_explorer.client import ExplorerSession

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def files(directory):
    return {p.relative_to(directory): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob("*") if p.is_file()}


@contextmanager
def explorer_launch(source):
    with subprocess.Popen(["ca", "browse", "--no-open"], cwd=source, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}) as process:
        path = None
        try:
            lines = Queue()

            def read_launch():
                lines.put((process.stdout.readline(), process.stdout.readline()))

            Thread(target=read_launch, daemon=True).start()
            serving, handoff = lines.get(timeout=90)
            assert serving.startswith("Design Explorer serving http://127.0.0.1:"), "Browse did not start"
            assert handoff.startswith("Launch file: ")
            path = Path(handoff.removeprefix("Launch file: ").rstrip("\n"))
            yield path
        finally:
            # ca.exe supervises a separate Python process on Windows.
            if process.poll() is None:
                killed = subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True,
                                        timeout=20)
                if killed.returncode and process.poll() is None:
                    killed.check_returncode()
            process.wait(timeout=15)
            # Forced teardown skips the CLI's ordinary Ctrl+C cleanup.
            if path is not None and path.exists():
                path.unlink()
                path.parent.rmdir()


def browse(source, *, qualified, render=False):
    with explorer_launch(source) as path:
        client = ExplorerSession(path)
        with client.open("/api/design-explorer/continuous-assurance/system") as response:
            model = json.load(response)
        assert len(model["reading"]) == 6
        if qualified:
            assert model["qualification"]["validation"]["outcome"] == "pass", model["validation"]
            assert not model["qualification"]["preparation"]["diagnostics"]
        else:
            assert model["qualification"] is None and model["reported_validation"]["outcome"] == "pass"
        print("Browse:", client.origin, source.name, "locally verified" if qualified else "author-reported", flush=True)
    if render:
        # Edge and the API client each redeem their own one-use launch file.
        with explorer_launch(source) as path:
            edge = Path(os.environ["ProgramFiles(x86)"], "Microsoft/Edge/Application/msedge.exe")
            page = subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-first-run",
                                   "--disable-background-networking", "--virtual-time-budget=5000",
                                   f"--user-data-dir={source.parent / 'edge-profile'}", "--dump-dom", path.as_uri()],
                                  capture_output=True, timeout=90)
            assert page.returncode == 0 and b"ca-snapshot-status" in page.stdout, page.stderr[-1500:]
            assert ("<title>" + model["reading"][0]["system"]["label"]).encode() in page.stdout
            print("Edge rendered the Job Runner system overview.", flush=True)


async def query(source, launcher):
    # The host process starts independently of activation. Only its saved absolute
    # interpreter can reach the product. The registered clone selects its model.
    environment = dict(os.environ)
    environment.pop("VIRTUAL_ENV", None)
    environment["PATH"] = os.pathsep.join(p for p in os.get_exec_path() if Path(p) != Path(sys.executable).parent)
    assert shutil.which("ca", path=environment["PATH"]) is None
    assert Path(launcher["command"]) == Path(sys.executable)
    parameters = StdioServerParameters(command=launcher["command"], args=launcher["args"], cwd=source, env=environment)
    async with stdio_client(parameters) as streams:
        async with ClientSession(*streams, read_timeout_seconds=90) as session:
            await session.initialize()
            opened = await session.call_tool("open_workspace", {"source_root": str(source)})
            assert not opened.is_error, opened
            status = opened.structured_content["status"]
            assert status["model_status"]["qualification"] == "locally-verified", status
            request = {"request": {"snapshot_id": status["snapshot_id"], "operation": "select", "limit": 1}}
            page = await session.call_tool("graph_query", request)
            assert not page.is_error and len(page.structured_content["records"]) == 1
            closed = await session.call_tool("close_workspace", {"workspace_id": opened.structured_content["workspace_id"]})
            assert not closed.is_error and closed.structured_content["closed"]
            for tool, args in (("graph_query", request), ("corpus_status", {"workspace_id": opened.structured_content["workspace_id"]})):
                revoked = await session.call_tool(tool, args)
                assert revoked.is_error and revoked.structured_content["error"]["code"] == "snapshot-mismatch", revoked


def inspect_baseline(source):
    from assistants import ca, registered_launcher

    selected = json.loads(subprocess.check_output(["ca", "modeler", "workspace", "locate"], cwd=source))
    model = Path(selected["model_root"])
    store = Path.home() / ".continuous-assurance" / "state" / "validation" / selected["clone_id"]
    assert len(files(store)) == 3 and not list(model.rglob("*.receipt"))
    before = files(store)
    browse(source, qualified=True, render=True)
    assert files(store) == before
    for host in ("codex", "claude"):
        asyncio.run(query(source, registered_launcher(host)))
        print(host, "registered launcher read a graph record and retired both handles on close.", flush=True)

    # A second checkout of the same commit carries the model history, but has
    # different directory identities. Even the original operator cannot reuse its receipts.
    copied = source.parent / "copy" / source.name
    subprocess.run(["git", "clone", "-q", "--no-local", "--config", "core.autocrlf=false", str(source), str(copied)], check=True)
    subprocess.run(["git", "-C", str(copied), "remote", "remove", "origin"], check=True)
    root = copied.parent / "assurance-model"
    shutil.copytree(model, root)
    associate = ["ca", "associate-model", str(root)]
    subprocess.run(associate, cwd=copied, check=True, capture_output=True)
    records = files(root)
    before = files(store)
    browse(copied, qualified=False)
    assert files(store) == before
    previous = os.environ["USERPROFILE"]
    os.environ["USERPROFILE"] = str(source.parent / "receiving operator")
    Path.home().mkdir()
    try:
        selection = json.loads(subprocess.check_output(associate, cwd=copied))
        fresh = Path.home() / ".continuous-assurance" / "state" / "validation" / selection["clone_id"]
        report = ca("validate-model", "--source-root", str(copied))
        assert (report["outcome"], report["coverage"], report["diagnostics"]) == ("pass", "complete", [])
        browse(copied, qualified=False)
        assert not fresh.exists()
        args = ["ca", "modeler", "lifecycle", "verify-local", "--source-root", str(copied), "--exclusive"]
        result = json.loads(subprocess.check_output(args, timeout=120))
        assert result["baseline_verified"] and not result["model_records_changed"]
        verified = files(fresh)
        assert len(verified) == 2
        browse(copied, qualified=True)
        assert files(fresh) == verified
        # A correctly named receipt with different contents grants no authority.
        for receipt in fresh.glob("*.receipt"):
            receipt.write_bytes(b"0" * 64 + b"\n")
        mismatch = files(fresh)
        browse(copied, qualified=False)
        assert files(fresh) == mismatch and files(root) == records
        refused = subprocess.run(["ca", "modeler", "lifecycle", "maintenance-plan", "--source-root", str(copied)],
                                 capture_output=True, timeout=90)
        assert refused.returncode == 2 and b"lifecycle.local-validation-unverified" in refused.stderr, refused
        print("Copied model: fresh validation, read-only Browse, explicit baseline verification and mismatched receipt rejection.", flush=True)
    finally:
        os.environ["USERPROFILE"] = previous


def main():
    checkout = Path(__file__).resolve().parents[2]
    sandbox = Path.cwd() / "installed workflow"
    sandbox.mkdir()
    # Import only copied test inputs. All product modules, CLI children and OPA
    # come from the pip-installed wheel, including when the fixture uses Python APIs.
    module = Path("apps/agent-tools/tests/test_lifecycle_job_runner.py")
    registry = Path("tests/component/workspace/test_clone_registry.py")
    for name in (module, registry, Path("tests/__init__.py"), Path("tests/lifecycle_test_support.py")):
        (sandbox / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(checkout / name, sandbox / name)
    fixture = Path("tests/integration/modeling_deployment_fixture")
    shutil.copytree(checkout / fixture, sandbox / fixture)
    sys.path.extend([str(sandbox), str(Path(__file__).parent)])
    # Load the copied fixture helpers without the checkout's pytest plugins.
    config = sandbox / "pytest.ini"
    config.write_text("[pytest]\npythonpath = .\n", encoding="utf-8")
    subprocess.run(
        [sys.executable, "-I", "-m", "pytest", "-v", "-c", str(config),
         f"{registry.as_posix()}::test_model_directory_respects_platform_staging_name_aliases",
         f"{registry.as_posix()}::test_registry_lock_excludes_another_process_and_recovers_after_exit"],
        cwd=sandbox, check=True,
    )
    exercise = runpy.run_path(str(sandbox / module))["exercise_job_runner"]
    exercise(sandbox, after_reconciliation=inspect_baseline)
    print("Job Runner completed construction, reconciliation, changed-commit and same-commit maintenance.", flush=True)


if __name__ == "__main__":
    main()
