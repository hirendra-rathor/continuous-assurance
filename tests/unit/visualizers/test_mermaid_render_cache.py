"""Verify Mermaid retry and success reuse with a substituted CLI subprocess.

These units cover cache failure semantics; Mermaid smoke tests qualify the real
executable and browser renderer.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import venv
from types import SimpleNamespace

import pytest

from continuous_assurance._tools.visualizers.mermaid import renderer
from continuous_assurance.process_executable import find_executable
from continuous_assurance._tools.visualizers.mermaid.errors import MermaidRenderError


@pytest.mark.parametrize("failure,detail", [
    ("missing", "not found"), ("timeout", "timed out"), ("output", "output limit"), ("exit", "Temporary failure"),
])
def test_render_failure_is_retryable_and_only_success_is_cached(monkeypatch, failure, detail):
    calls = []
    renderer._render_source_cached.cache_clear()
    def render(args, **kwargs):
        calls.append(args)
        if len(calls) == 1:
            if failure == "missing":
                raise FileNotFoundError()
            if failure == "timeout":
                raise subprocess.TimeoutExpired(args, 60)
            if failure == "output":
                raise renderer.OutputLimitError("diagnostic stream exceeded")
            return SimpleNamespace(returncode=1, stderr=b"Temporary failure\n  at cli.js", stdout=b"")
        Path(args[args.index("-o") + 1]).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(renderer, "run_bounded", render)
    try:
        with pytest.raises(MermaidRenderError, match=detail):
            renderer.render_mermaid_source("graph LR; A --> B", sys.executable)
        expected = renderer.render_mermaid_source("graph LR; A --> B", sys.executable)
        assert expected.startswith("<svg")
        assert renderer.render_mermaid_source("graph LR; A --> B", sys.executable) == expected
        assert len(calls) == 2
    finally:
        renderer._render_source_cached.cache_clear()


@pytest.mark.parametrize("ci,opt_in,disabled", [("", "1", False), ("true", "", False), ("true", "1", True)])
def test_launch_uses_only_installed_tools_and_private_configuration(tmp_path, monkeypatch, ci, opt_in, disabled):
    model = tmp_path / "model"
    model.mkdir()
    monkeypatch.chdir(model)
    installed = tmp_path / "tools"
    installed.mkdir()
    name = "mmdc.exe" if os.name == "nt" else "mmdc"
    for location in (model, installed):
        (location / name).touch()
        (location / name).chmod(0o755)
    monkeypatch.delenv("PUPPETEER_EXECUTABLE_PATH", raising=False)
    monkeypatch.setenv("PUPPETEER_CACHE_DIR", str(tmp_path / "browser-cache"))
    monkeypatch.setenv("PATH", os.pathsep.join(("", ".", "relative", str(model), str(installed))))
    monkeypatch.setenv("CI", ci)
    monkeypatch.setenv("CA_CI_DISABLE_CHROMIUM_SANDBOX", opt_in)
    monkeypatch.setenv("NODE_OPTIONS", "--version")
    directories = []

    def inspect(args, *, cwd, env, **kwargs):
        cwd = Path(cwd)
        directories.append(cwd)
        assert Path(args[0]) == installed / name
        assert cwd.is_absolute() and not cwd.is_relative_to(model)
        assert env["PATH"] == str(installed) and "NODE_OPTIONS" not in env
        assert env["HOME"] == env["USERPROFILE"] == env["PUPPETEER_TMP_DIR"] == str(cwd)
        assert env["PUPPETEER_CACHE_DIR"] == str(tmp_path / "browser-cache")
        assert (cwd / ".puppeteerrc.json").is_file()
        paths = {flag: Path(args[args.index(flag) + 1]) for flag in ("-i", "-o", "--configFile", "--puppeteerConfigFile")}
        assert all(path.parent == cwd for path in paths.values())
        assert paths["-i"].read_text() == "graph LR; Source --> Target"
        assert json.loads(paths["--configFile"].read_text())["securityLevel"] == "strict"
        launch = json.loads(paths["--puppeteerConfigFile"].read_text())
        assert Path(launch["userDataDir"]).parent == cwd
        assert launch["pipe"] is True
        assert ("--no-sandbox" in launch.get("args", [])) == disabled
        paths["-o"].write_text("<svg/>")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(renderer, "run_bounded", inspect)
    assert renderer.render_mermaid_source("graph LR; Source --> Target", "mmdc", (model,)) == "<svg/>"
    assert len(directories) == 1 and not directories[0].exists()


@pytest.mark.parametrize("setting", ["PUPPETEER_CACHE_DIR", "PUPPETEER_EXECUTABLE_PATH"])
def test_browser_settings_cannot_select_checkout_content(tmp_path, monkeypatch, setting):
    browser = tmp_path / "chrome.exe"
    browser.touch()
    browser.chmod(0o755)
    monkeypatch.setenv(setting, str(tmp_path if setting == "PUPPETEER_CACHE_DIR" else browser))
    monkeypatch.setattr(renderer, "run_bounded", lambda *a, **kw: pytest.fail("launched with checkout settings"))
    with pytest.raises(MermaidRenderError, match=setting):
        renderer.render_mermaid_source("flowchart LR\n Browser --> Check", sys.executable, (tmp_path,))


def test_executable_discovery_ignores_implicit_and_relative_search(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    name = "ca-tool.exe" if os.name == "nt" else "ca-tool"
    (tmp_path / name).touch()
    (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join(("", ".", "bin")))
    assert find_executable(name) is None
    assert find_executable("./" + name) is None
    assert find_executable(str(tmp_path / name), excluded_roots=(tmp_path,)) is None


@pytest.mark.skipif(os.name == "nt", reason="unprivileged POSIX symlinks")
def test_tool_link_cannot_reenter_the_model(tmp_path, monkeypatch):
    model = tmp_path / "model"
    model.mkdir()
    executable = model / "mmdc"
    executable.touch()
    executable.chmod(0o755)
    (tmp_path / "mmdc").symlink_to(executable)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert find_executable("mmdc", excluded_roots=(model,)) is None
    alias = tmp_path / "alias"
    alias.symlink_to(model, target_is_directory=True)
    installed = tmp_path / "installed"
    installed.mkdir()
    (installed / "legitimate").touch()
    (installed / "legitimate").chmod(0o755)
    (model / "back-out").symlink_to(installed, target_is_directory=True)
    assert find_executable(str(alias / "back-out/legitimate"), excluded_roots=(model,)) is None
    (model / "file-link").symlink_to(installed / "legitimate")
    (installed / "indirect").symlink_to(model / "file-link")
    assert find_executable(str(installed / "indirect"), excluded_roots=(model,)) is None
    (installed / "directory-link").symlink_to(model / "back-out", target_is_directory=True)
    assert find_executable(str(installed / "directory-link/legitimate"), excluded_roots=(model,)) is None
    (installed / "cycle").symlink_to("cycle")
    assert find_executable(str(installed / "cycle"), excluded_roots=(model,)) is None


@pytest.mark.skipif(os.name == "nt", reason="POSIX symlink invocation")
def test_selection_preserves_dispatcher_name_and_virtual_environment(tmp_path, monkeypatch):
    dispatcher = tmp_path / "dispatcher"
    dispatcher.write_text('#!/bin/sh\nprintf "%s" "$0"\n')
    dispatcher.chmod(0o755)
    alias = tmp_path / "node"
    alias.symlink_to(dispatcher)
    monkeypatch.setenv("PATH", str(tmp_path))
    command = find_executable("node", excluded_roots=(tmp_path / "model",))
    assert subprocess.check_output([command], text=True) == str(alias)
    environment = tmp_path / "venv"
    venv.EnvBuilder(symlinks=True).create(environment)
    python = environment / "bin/python"
    command = find_executable(str(python), excluded_roots=(tmp_path / "model",))
    assert subprocess.check_output([command, "-c", "import sys; print(sys.prefix)"], text=True).strip() == str(environment)


@pytest.mark.parametrize("selection", ["installed", "relative", "model"])
def test_explicit_node_and_mermaid_entry_use_the_same_trust_boundary(tmp_path, monkeypatch, selection):
    model = tmp_path / "model"
    model.mkdir()
    entry = tmp_path / "cli.js"
    entry.touch()
    node = model / "node.exe"
    node.touch()
    node.chmod(0o755)
    chosen = {"installed": sys.executable, "relative": "node", "model": str(node)}[selection]
    monkeypatch.setenv("CA_NODE_EXECUTABLE", chosen)
    monkeypatch.delenv("PUPPETEER_EXECUTABLE_PATH", raising=False)
    if selection == "installed":
        assert renderer._tools(str(entry), (model,)).command == (sys.executable, str(entry))
    else:
        with pytest.raises(MermaidRenderError, match="CA_NODE_EXECUTABLE"):
            renderer._tools(str(entry), (model,))
