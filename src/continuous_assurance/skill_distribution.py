"""Assemble the portable and interpreter-bound editions of the MCP plugin."""

import hashlib
import json
import os
from pathlib import Path
import shutil

from ._tools.skill_packages import SKILLS, SKILL_RESOURCE_PATH, SkillPackageError, validate_package
from .protected_state import is_link
from .repository_files import software_release
from .runtime_resources import runtime_root

PLUGIN = "continuous-assurance-mcp"
SERVER_NAME = "continuous-assurance"
MANIFESTS = ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json")


def write_json(path, value):
    path.write_bytes((json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode())


def registration(release, python=None):
    template = runtime_root() / Path(SKILL_RESOURCE_PATH).parent / "mcp.json"
    document = json.loads(template.read_bytes())
    server = document["mcpServers"][SERVER_NAME]
    server["args"] = [arg.format(software_release=release) for arg in server["args"]]
    if python is not None:
        server["command"] = python
        server["args"] = ["-I", "-m", "continuous_assurance", *server["args"]]
    return document


def export_plugin(output: Path, *, python=None) -> Path:
    """Reserve a new directory and populate it from the running release's assets."""
    source = runtime_root() / SKILL_RESOURCE_PATH
    if not output.is_absolute() or output.resolve().is_relative_to(source.parent.resolve()):
        raise SkillPackageError("skill.destination: use an absolute output outside the source plugin")
    output.mkdir(parents=True, exist_ok=False)
    try:
        release = software_release()
        binding = {"software_release": release}
        if python is not None:
            binding["python"] = python
        for name in SKILLS:
            package = source / name
            validate_package(package, name)
            target = output / "skills" / name
            shutil.copytree(package, target, symlinks=True)
            write_json(target / "runtime.json", binding)
        guide = "install-toolkit-on-windows.md" if os.name == "nt" else "install-toolkit-on-macos-and-linux.md"
        shutil.copyfile(runtime_root() / "docs/user" / guide, output / "README.md")
        shutil.copyfile(runtime_root() / "LICENSE", output / "LICENSE")
        # Codex selects the portable format when root plugin.json exists. Its
        # command must be bare or plugin-relative. Native manifests support
        # the selected virtual environment's absolute interpreter on both hosts.
        for filename in (MANIFESTS if python is None else MANIFESTS[1:]):
            manifest = json.loads((source.parent / filename).read_bytes())
            (output / filename).parent.mkdir(exist_ok=True)
            write_json(output / filename, {**manifest, "version": release})
        declaration = registration(release, python)
        if python is None:
            write_json(output / "mcp.json", declaration)
        write_json(output / ".mcp.json", {"mcpServers": declaration["mcpServers"]})
    except BaseException:
        shutil.rmtree(output)
        raise
    return output


def check_plugin_registration(output, *, python=None):
    expected = registration(software_release(), python)
    configs = {".mcp.json": {"mcpServers": expected["mcpServers"]}}
    if python is None:
        configs["mcp.json"] = expected
    for name, document in configs.items():
        if json.loads((output / name).read_bytes()) != document:
            raise SkillPackageError(f"skill.runtime: {output / name} differs from this runtime's plugin launcher.")
    return {"server": SERVER_NAME, "config_file": str(output / (".mcp.json" if python else "mcp.json"))}


def bundle_digest(root):
    """Identify the files an assistant can load, independent of cache permissions."""
    if not root.is_dir() or is_link(root):
        return None
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if is_link(path) or not (path.is_file() or path.is_dir()):
            raise SkillPackageError(f"skill.package: unexpected plugin member {path}")
        if path.is_file() and path.name != ".DS_Store":
            digest.update(path.relative_to(root).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()
