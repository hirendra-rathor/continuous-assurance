"""Run installed Mermaid and Chromium with configuration owned by the renderer."""

from dataclasses import dataclass
from functools import lru_cache
import json
import os
from pathlib import Path
import subprocess

from continuous_assurance.private_workspace import private_directory
from continuous_assurance.process_execution import OutputLimitError, run_bounded
from continuous_assurance.process_executable import executable_directories, external_path, find_executable
from .errors import MermaidRenderError


@dataclass(frozen=True)
class _Tools:
    command: tuple[str, ...]
    search_path: str
    browser: str | None
    cache: Path
    disable_sandbox: bool


def _windows_npm_entry(command, roots):
    # npm's global prefix contains node_modules beside mmdc.cmd. A local
    # install puts the shim in node_modules/.bin. Never run the shell shim.
    selector = Path(command)
    if selector.name.lower() not in ("mmdc", "mmdc.cmd") or not (selector.is_absolute() or command == selector.name):
        return None
    directories = (selector.parent,) if selector.is_absolute() else executable_directories(roots)
    for directory in directories:
        shim = external_path(directory / "mmdc.cmd", roots)
        if shim is None or not shim.is_file():
            continue
        modules = directory.parent if directory.name.lower() == ".bin" else directory / "node_modules"
        entry = external_path(modules / "@mermaid-js/mermaid-cli/src/cli.js", roots)
        if entry is not None and entry.is_file():
            return entry
    return None


def _tools(command, roots):
    command = command if command is not None else os.environ.get("MMDC", "mmdc")
    executable = find_executable(command, excluded_roots=roots)
    entry = None
    selected = external_path(Path(command), roots)
    if selected is not None and selected.suffix == ".js" and selected.is_file():
        entry = selected
    elif executable and Path(executable).resolve().suffix == ".js":
        entry = Path(executable).resolve()
    elif not executable and os.name == "nt":
        entry = _windows_npm_entry(command, roots)
    if entry:
        override = os.environ.get("CA_NODE_EXECUTABLE")
        if override is not None and not Path(override).is_absolute():
            raise MermaidRenderError("CA_NODE_EXECUTABLE must be an absolute installed Node.js path outside the selected workspace.")
        node = find_executable(override if override is not None else "node", excluded_roots=roots)
        if not node:
            raise MermaidRenderError("Install Node.js outside the selected workspace and set CA_NODE_EXECUTABLE to its absolute path or put it on PATH.")
        argv = (node, str(entry))
    elif executable:
        argv = (executable,)
    else:
        raise MermaidRenderError(
            "Mermaid CLI executable was not found outside the selected workspace. "
            "Install Node.js and @mermaid-js/mermaid-cli in a trusted tools directory on PATH."
        )
    cache = external_path(Path(os.environ.get("PUPPETEER_CACHE_DIR", Path.home() / ".cache/puppeteer")), roots)
    if cache is None:
        raise MermaidRenderError("Set PUPPETEER_CACHE_DIR to an absolute browser cache outside the selected workspace.")
    browser = os.environ.get("PUPPETEER_EXECUTABLE_PATH")
    if browser:
        browser = find_executable(browser, excluded_roots=roots) if Path(browser).is_absolute() else None
        if browser is None:
            raise MermaidRenderError("Set PUPPETEER_EXECUTABLE_PATH to an installed browser outside the selected workspace.")
    return _Tools(argv, os.pathsep.join(map(str, executable_directories(roots))), browser, cache,
                  os.environ.get("CI") == "true" and os.environ.get("CA_CI_DISABLE_CHROMIUM_SANDBOX") == "1")


def render_mermaid_source(source: str, mmdc: str | None = None, excluded_roots: tuple[Path, ...] = ()) -> str:
    try:
        roots = tuple(dict.fromkeys(Path(root).resolve() for root in excluded_roots))
        tools = _tools(mmdc, roots)
    except (OSError, RuntimeError) as exc:
        raise MermaidRenderError(f"Cannot locate the installed Mermaid tools: {exc}") from exc
    return _render_source_cached(source, tools, roots)


@lru_cache(maxsize=256)
def _render_source_cached(source, tools, roots):
    try:
        with private_directory(prefix="mermaid-render-") as directory:
            if external_path(directory, roots) is None:
                raise MermaidRenderError("The selected workspace contains the renderer's temporary directory.")
            return _render(source, tools, directory)
    except FileNotFoundError as exc:
        raise MermaidRenderError("A required Mermaid tool or output was not found. Check the Mermaid installation.") from exc
    except (OSError, UnicodeError) as exc:
        raise MermaidRenderError(f"Mermaid rendering failed: {exc}") from exc
    except OutputLimitError as exc:
        raise MermaidRenderError("Mermaid rendering exceeded its diagnostic output limit.") from exc
    except subprocess.TimeoutExpired as exc:
        raise MermaidRenderError("Mermaid rendering timed out") from exc


def _render(source, tools, directory):
    # The installed Puppeteer also searches for configuration when its module
    # loads, before Mermaid passes the explicit launch options to Chromium.
    (directory / ".puppeteerrc.json").write_text('{"logLevel":"warn"}', encoding="utf-8")
    config = directory / "mermaid.json"
    config.write_text('{"securityLevel":"strict"}', encoding="utf-8")
    # A pipe connects Puppeteer directly to its browser, including GUI-subsystem
    # executables on Windows that do not announce a debugging port on stderr.
    launch: dict = {"userDataDir": str(directory / "profile"), "pipe": True}
    if tools.browser:
        launch.update(executablePath=tools.browser, headless=True)
    if tools.disable_sandbox:
        launch["args"] = ["--no-sandbox", "--disable-setuid-sandbox"]
    puppeteer = directory / "launch.json"
    puppeteer.write_text(json.dumps(launch), encoding="utf-8")
    input_path, output = directory / "diagram.mmd", directory / "diagram.svg"
    input_path.write_text(source, encoding="utf-8")
    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "LANG", "LC_ALL", "DISPLAY")
           if key in os.environ}
    env.update({key: str(directory) for key in ("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR",
                                                "PUPPETEER_TMP_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                                "APPDATA", "LOCALAPPDATA")})
    env.update(PATH=tools.search_path, PUPPETEER_CACHE_DIR=str(tools.cache))
    result = run_bounded(
        [*tools.command, "-i", str(input_path), "-o", str(output), "--configFile", str(config),
         "--puppeteerConfigFile", str(puppeteer)],
        cwd=str(directory), env=env, timeout=60, stdout_limit=1024 * 1024, stderr_limit=1024 * 1024,
    )
    if result.returncode or not output.is_file():
        lines = (result.stderr or result.stdout or b"").decode("utf-8", "replace").splitlines()
        detail = next((line.strip() for line in lines if line.strip()), "")
        raise MermaidRenderError("Mermaid rendering failed" + (f": {detail[:240]}" if detail else "")
                                 + ". For home-dependent tool shims, set MMDC to the installed cli.js and CA_NODE_EXECUTABLE to the installed Node.js binary.")
    return output.read_text(encoding="utf-8")
