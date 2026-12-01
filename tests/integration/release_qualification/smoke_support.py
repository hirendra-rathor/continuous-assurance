"""Build substitute application wheels for package/binary smoke integration tests.

Real venv, pip, generated scripts, resource lookup and OPA selection are exercised.
Application commands are deliberately tiny substitutes. Existing packaging journeys
exercise the shipped application; these fixtures establish qualification behavior.
"""

from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

from tools.release_qualification.contracts import ROOT
from tools.release_qualification.installed_probe import RESOURCE_FILES, DESIGN_EXPLORER_FILES, SKILLS
from tools.release_qualification.sandbox import Sandbox
from tests.integration.release_qualification.index_support import VERSION, wheel


def smoke_wheel(directory, *, version=VERSION, explorer="continuous_assurance_design_explorer", platform="any", extra=None):
    path = wheel(directory, version=version, explorer=explorer, platform=platform)
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    info = f"continuous_assurance-{version}.dist-info/"
    files[info + "entry_points.txt"] = (
        "[console_scripts]\nca = continuous_assurance.command:main\n"
        "agent-tools = continuous_assurance.command:main\n"
        "corpus-mcp = continuous_assurance.command:main\n"
    ).encode()
    files["continuous_assurance/command.py"] = '''
import argparse
from importlib.metadata import version
import sys
def main():
    if sys.argv[1:] == ["--version"]:
        print(version("continuous-assurance"))
    elif sys.argv[1:] == ["version"]:
        print("Package: continuous-assurance " + version("continuous-assurance"))
        print("Semantic areas:\\n  domain: 0.1.0\\nModeler: Compact modeler, revision 1")
    else:
        argparse.ArgumentParser().parse_args()
'''.encode()
    files["continuous_assurance/repository_files.py"] = b'''
from importlib.metadata import version
class ToolingConfigurationError(ValueError):
    pass
def software_release():
    return version("continuous-assurance")
'''
    files["continuous_assurance/runtime_resources.py"] = (
        ROOT / "src/continuous_assurance/runtime_resources.py").read_bytes()
    for relative in RESOURCE_FILES:
        files["continuous_assurance_resources/" + relative] = b"fixture resource\n"
    skill_root = "plugins/continuous-assurance-mcp/skills"
    names = SKILLS
    if version in ("0.10.0rc1", "0.10.0rc2", "0.11.0"):
        skill_root = "distribution/skills"
        names = ("ca-design-graph", "ca-explore-design", "ca-design-proposal", "ca-trace-modeling")
    for name in names:
        files[f"continuous_assurance_resources/{skill_root}/{name}/SKILL.md"] = b"fixture skill\n"
    for relative in DESIGN_EXPLORER_FILES:
        files[explorer + "/" + relative] = b"fixture asset\n"
    files.update(extra or {})
    files[info + "RECORD"] = "".join(f"{name},,\n" for name in files).encode()
    with ZipFile(path, "w") as archive:
        for name, content in files.items():
            entry = ZipInfo(name)
            entry.external_attr = (0o100755 if name.endswith("/_bin/opa") else 0o100644) << 16
            archive.writestr(entry, content)
    return path


def installed_sandbox(tmp_path, **wheel_options):
    sandbox = Sandbox(tmp_path / "runs", timeout=30)
    sandbox.create_environment(sys.executable)
    path = smoke_wheel(tmp_path / "wheels", **wheel_options)
    sandbox.run("fixture-install", [sandbox.python, "-I", "-m", "pip", "install", "--no-deps", path])
    site = Path(sandbox.run("fixture-site", [sandbox.python, "-I", "-c",
               "import sysconfig; print(sysconfig.get_path('purelib'))"]).strip())
    return sandbox, site
