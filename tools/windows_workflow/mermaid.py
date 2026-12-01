"""Exercise the installed wheel, global npm Mermaid CLI and its Chromium build on Windows."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from continuous_assurance._tools.visualizers.mermaid.renderer import _tools, render_mermaid_source
from continuous_assurance.process_executable import find_executable


def main():
    original = Path.cwd()
    node = Path(shutil.which("node.exe") or "")
    prefix = Path(os.environ["RUNNER_TEMP"]) / "mermaid-tools"
    assert node.is_file() and (prefix / "mmdc.cmd").is_file()
    with TemporaryDirectory() as fixture:
        checkout = Path(fixture) / "modeled checkout"
        checkout.mkdir()
        # These empty files distinguish the selected installation from cwd lookup.
        for name in ("node.exe", "mmdc.exe", "mmdc.cmd"):
            (checkout / name).touch()
            assert find_executable(str(checkout / name), excluded_roots=(checkout.resolve(),)) is None
        extended = "\\\\?\\" + str(checkout / "node.exe")
        assert find_executable(extended, excluded_roots=(checkout,)) is None
        installed = Path(fixture) / "installed"
        installed.mkdir()
        (installed / "tool.exe").touch()
        model_link = checkout / "tool-link"
        alias = Path(fixture) / "alias"
        for link, target in ((model_link, installed), (alias, model_link)):
            subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32/cmd.exe"),
                            "/d", "/c", "mklink", "/J", str(link), str(target)], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert find_executable(str(alias / "tool.exe"), excluded_roots=(checkout,)) is None
        (checkout / ".puppeteerrc.json").write_text("invalid json")
        os.environ["PATH"] = os.pathsep.join((".", str(checkout), str(prefix), str(node.parent),
                                             str(Path(os.environ["SystemRoot"]) / "System32")))
        os.chdir(checkout)
        try:
            selected = _tools("mmdc", (checkout.resolve(),)).command
            entry = prefix / "node_modules/@mermaid-js/mermaid-cli/src/cli.js"
            assert selected == (str(node), str(entry)), selected
            svg = render_mermaid_source("flowchart LR\n Native --> Windows", "mmdc", (checkout,))
            assert "Native" in svg and "Windows" in svg
            os.environ["CA_NODE_EXECUTABLE"] = str(node)
            svg = render_mermaid_source("flowchart LR\n Direct --> Node", str(entry), (checkout,))
            assert "Direct" in svg and "Node" in svg
            print("Rendered a flowchart with the installed Windows npm package and its sandboxed Chromium.")
        finally:
            os.chdir(original)


if __name__ == "__main__":
    main()
