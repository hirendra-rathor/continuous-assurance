"""Exercise Explorer startup and shutdown through subprocesses and client guards in units.

Launch-file rejection cases substitute the network opener to prove that invalid
handoffs fail before transport creation. Process tests use the real loopback API. The clone workflow exercises CLI creation
and association followed by Explorer selection from the calling worktree.
"""

from __future__ import annotations

import json
import os
import selectors
import stat
import signal
import subprocess
import sys
import time
from pathlib import Path
import pytest
from urllib.error import HTTPError
from urllib.request import urlopen
from xml.etree import ElementTree

from continuous_assurance_design_explorer.client import ExplorerSession


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_browse_help_loads_without_optional_feature_imports() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "continuous_assurance", "browse", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "usage: ca browse" in result.stdout
    assert "--no-open" in result.stdout
    assert "--source-root" in result.stdout
    assert "--modeler-root" in result.stdout
    assert "--settings" not in result.stdout
    assert "--continuous-assurance-lenses" not in result.stdout
    assert "--continuous-assurance-facet-order" not in result.stdout
    assert "--mmdc" not in result.stdout
    assert "--continuous-assurance-system-model" not in result.stdout
    assert "causal-scenarios" not in result.stdout


@pytest.mark.parametrize("arguments, returncode, diagnostic", [
    (["continuous_assurance", "design-explorer"], 2, "Unknown command: design-explorer"),
    (["continuous_assurance_design_explorer"], 1, "No module named continuous_assurance_design_explorer.__main__"),
])
def test_alternative_browser_launchers_are_rejected(arguments, returncode, diagnostic):
    result = subprocess.run([sys.executable, "-m", *arguments],
                            cwd=REPO_ROOT, capture_output=True, text=True, timeout=15)
    assert result.returncode == returncode
    assert diagnostic in result.stderr


@pytest.mark.parametrize("option", ["--corpus-root", "--settings", "--repo-root", "--area-root", "--semantic-sources", "--model-sources", "--problem-sources", "--continuous-assurance-system-model", "--continuous-assurance-lenses", "--continuous-assurance-facet-order", "--mmdc"])
def test_inactive_reader_options_are_rejected_instead_of_ignored(option):
    result = subprocess.run([sys.executable, "-m", "continuous_assurance", "browse", option, "unused"],
                            cwd=REPO_ROOT, capture_output=True, text=True, timeout=15)
    assert result.returncode == 2
    assert f"unrecognized arguments: {option}" in result.stderr


def test_process_defaults_to_current_source_directory_and_stops_on_interrupt(tmp_path, monkeypatch) -> None:
    checkout_tool = tmp_path / "mmdc.exe"
    checkout_tool.touch()
    checkout_tool.chmod(0o755)
    monkeypatch.setenv("MMDC", str(checkout_tool))
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "continuous_assurance",
            "browse",
            "--host",
            "127.0.0.1",
            "--no-open",
            "--no-port-fallback",
        ],
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdout is not None
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + 15
    first_line = ""
    try:
        while time.monotonic() < deadline and not first_line:
            if selector.select(timeout=0.2):
                first_line = process.stdout.readline()
                break
            if process.poll() is not None:
                break
        assert "Design Explorer serving" in first_line
        assert "http://127.0.0.1:" in first_line

        origin = first_line.split()[-1]
        launch_line = process.stdout.readline()
        assert launch_line.startswith("Launch file: ")
        path = Path(launch_line.removeprefix("Launch file: ").rstrip("\n"))
        assert path.is_absolute() and path.is_file()
        if os.name == "posix":
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
            assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
        ticket = ElementTree.parse(path).find(".//input[@name='ticket']").attrib["value"]
        with pytest.raises(HTTPError) as rejected:
            urlopen(origin + "/api/design-explorer/workspace")
        assert rejected.value.code == 401
        client = ExplorerSession(path)
        with client.open("/api/design-explorer/workspace") as response:
            assert json.load(response)["source_root"] == str(tmp_path)
        with client.open("/api/design-explorer/semantic-areas") as response:
            assert len(json.load(response)["areas"]) == 6
        graph = "/api/design-explorer/semantic-areas/graph?area_id=area:domain&graph_id=intentions"
        with client.open(graph, timeout=30) as response:
            page = json.load(response)
            assert page["source"] and page["diagram"] is None
            assert page["diagnostics"][0]["code"] == "design-explorer.graph-unavailable"
            assert "outside the selected workspace" in page["diagnostics"][0]["message"]
        with pytest.raises(HTTPError) as replay:
            ExplorerSession(path)
        assert replay.value.code == 401

        process.send_signal(signal.SIGINT)
        stdout, stderr = process.communicate(timeout=10)
    finally:
        selector.close()
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=5)

    assert process.returncode == 0, stderr
    assert "Design Explorer stopped." in stdout

    assert not path.parent.exists()
    output = first_line + launch_line + stdout + stderr
    assert ticket not in output and client._credential not in output


@pytest.mark.unit
def test_desktop_opener_receives_only_the_local_file_path(tmp_path, monkeypatch):
    from continuous_assurance_design_explorer import launch
    calls = []
    path = tmp_path / "private launch.html"
    path.write_text("fixture ticket")
    if os.name == "nt":
        monkeypatch.setattr(os, "startfile", lambda file: calls.append([file]))
        expected = [path]
    else:
        monkeypatch.setenv("DISPLAY", ":0")
        monkeypatch.setattr(launch.shutil, "which", lambda name, *, path: "/usr/bin/xdg-open")
        monkeypatch.setattr(launch.subprocess, "run", lambda args, **kwargs: calls.append(args))
        expected = ["/usr/bin/open" if sys.platform == "darwin" else "/usr/bin/xdg-open", str(path)]
    launch.open_desktop(path)
    assert calls == [expected]


@pytest.mark.unit
@pytest.mark.parametrize("action", [
    "https://127.0.0.1:8000/launch#open",
    "http://192.0.2.1:8000/launch#open",
    "http://localhost:8000/launch#open",
    "http://user:password@127.0.0.1:8000/launch#open",
    "http://127.0.0.1:8000/other#open",
    "http://127.0.0.1:8000/launch?selection=fixture#open",
    "http://127.0.0.1:8000/launch",
])
def test_client_rejects_invalid_launch_origins_before_network(tmp_path, monkeypatch, action):
    from continuous_assurance_design_explorer import client
    root = ElementTree.Element("html")
    form = ElementTree.SubElement(root, "form", id="launch", action=action)
    ElementTree.SubElement(form, "input", name="ticket", value="fixture")
    path = tmp_path / "launch.html"
    ElementTree.ElementTree(root).write(path)
    monkeypatch.setattr(client, "build_opener", lambda *a: pytest.fail("Network client constructed"))
    with pytest.raises(ValueError):
        ExplorerSession(path)


@pytest.mark.unit
@pytest.mark.parametrize("markup", [
    "<html/>",
    '<html><form id="launch" action="http://127.0.0.1:8000/launch#open"/></html>',
])
def test_client_requires_a_launch_form_and_ticket(tmp_path, monkeypatch, markup):
    from continuous_assurance_design_explorer import client
    path = tmp_path / "launch.html"
    path.write_text(markup)
    monkeypatch.setattr(client, "build_opener", lambda *a: pytest.fail("Network client constructed"))
    with pytest.raises(ValueError, match="Select the launch file"):
        ExplorerSession(path)


@pytest.mark.unit
def test_printed_launch_path_preserves_unicode_spaces_and_backslashes():
    from continuous_assurance.cli.terminal import terminal_text
    path = r"C:\Users\Zoë Martin\ca-browse-fixture\open-explorer.html"
    assert terminal_text(path) == path
    assert Path(("Launch file: " + terminal_text(path) + "\n").removeprefix("Launch file: ").rstrip("\n")) == Path(path)


def test_creation_in_linked_worktree_and_reassociation_through_public_clients(tmp_path):
    from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
    from tests.end_to_end.workspace_preparation.test_command import TOOLING, arguments, files, invoke
    from tests.lifecycle_test_support import git
    from continuous_assurance.model_workspace.registry import ca_home
    source, feature = tmp_path / "flask", tmp_path / "feature"
    source.mkdir()
    git(source, "init", "-qb", "main")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=test@example.org", "commit", "--allow-empty", "-qm", "Source")
    git(source, "worktree", "add", "--detach", "-q", str(feature))
    args = arguments(feature, "compact")
    del args[args.index("--branch"):args.index("--branch") + 2]
    result = invoke(args, feature)
    assert result.returncode == 0, result.stdout
    personal = Path(json.loads(result.stdout)["model_root"])
    assert personal.parent == ca_home() / "models"
    for tree in (source, feature):
        location = invoke(["modeler", "workspace", "locate"], tree)
        assert location.returncode == 0, location.stdout
        assert json.loads(location.stdout)["model_root"] == str(personal)
        explorer = DesignExplorerRuntime(TOOLING, source_root=tree)
        assert (explorer.workspace.source_root, explorer.workspace.model_root) == (tree, personal)
        assert not (tree / ".assurance").exists()
    git(source, "worktree", "remove", str(feature))
    assert DesignExplorerRuntime(TOOLING, source_root=source).workspace.model_root == personal
    second = tmp_path / "second"
    git(source, "clone", "-q", str(source), str(second))
    assert DesignExplorerRuntime(TOOLING, source_root=second).workspace is None
    missing = invoke(["modeler", "workspace", "locate"], second)
    assert json.loads(missing.stdout)["diagnostics"][0]["code"] == "corpus.workspace-unassociated"
    shared = tmp_path / "team-model"
    created = invoke([*arguments(second, "compact"), "--model-directory", str(shared)], second)
    assert created.returncode == 0, created.stdout
    before = files(shared)
    associated = invoke(["associate-model", str(shared)], source)
    assert associated.returncode == 0, associated.stdout
    assert json.loads(associated.stdout)["clone_id"] == personal.name
    assert files(shared) == before
    assert DesignExplorerRuntime(TOOLING, source_root=source).workspace.model_root == shared
    assert explorer.workspace.model_root == personal and personal.is_dir()
