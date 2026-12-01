"""Install and export the public Design Graph skills for Codex and Claude Code."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile

from continuous_assurance._tools.skill_packages import (
    SKILLS, SKILL_RESOURCE_PATH, SkillPackageError, install_skills, installation_destination, validate_package,
)

from .assistant_config import SERVER_NAME
from .repository_files import software_release
from .runtime_resources import runtime_root

PLUGIN = "continuous-assurance-mcp"
DISPLAY_NAME = "Continuous Assurance MCP"


def _prepared_source(directory: Path, *, bind_runtime: bool) -> Path:
    binding = {"software_release": software_release()}
    if bind_runtime:
        # Resolving the executable's symlink would escape its virtual environment.
        binding["python"] = str(Path(sys.executable).absolute())
    for name in SKILLS:
        target = directory / name
        source = runtime_root() / SKILL_RESOURCE_PATH / name
        if source.is_symlink():
            raise SkillPackageError(f"skill.package: expected a regular directory: {source}")
        shutil.copytree(source, target, symlinks=True)
        validate_package(target, name)
        (target / "runtime.json").write_text(json.dumps(binding, indent=2) + "\n")
    return directory


def install(install_root: str) -> dict[str, Path]:
    """Install all four public skills in one recoverable replacement."""
    for name in SKILLS:
        installation_destination(install_root, runtime_root() / SKILL_RESOURCE_PATH / name, name)
    with tempfile.TemporaryDirectory(prefix="assurance-skill-") as temporary:
        source = _prepared_source(Path(temporary), bind_runtime=True)
        return install_skills(SKILLS, install_root, source)


def export_plugin(output: Path) -> Path:
    """Export four skills and the generic MCP launcher with portable release bindings."""
    source = runtime_root() / SKILL_RESOURCE_PATH
    if not output.is_absolute() or output.resolve().is_relative_to(source.resolve()):
        raise SkillPackageError("skill.destination: use an absolute output outside the source skills")
    # mkdir reserves the destination and refuses every existing file, link, or directory.
    output.mkdir(parents=True, exist_ok=False)
    try:
        with tempfile.TemporaryDirectory(prefix="assurance-skill-") as temporary:
            prepared = _prepared_source(Path(temporary), bind_runtime=False)
            install_skills(SKILLS, str(output / "skills"), prepared)
        shutil.copyfile(runtime_root() / "docs/install-skills.md", output / "README.md")
        shutil.copyfile(runtime_root() / "LICENSE", output / "LICENSE")
        manifest = {"name": PLUGIN, "version": software_release(),
                    "description": "Create and maintain a Design Graph, propose changes, "
                                   "explore the design, and trace modeling"}
        (output / "plugin.json").write_text(json.dumps({
            "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
            **manifest, "extensions": {"com.openai": {"requires_local_executor": True}},
        }, indent=2) + "\n")
        claude = output / ".claude-plugin"
        claude.mkdir()
        (claude / "plugin.json").write_text(json.dumps({
            **manifest, "displayName": DISPLAY_NAME, "author": {"name": "Hirendra Rathor"}, "license": "MIT",
        }, indent=2) + "\n")
        registration = {"mcpServers": {SERVER_NAME: {
            "type": "stdio", "command": "ca", "args": ["mcp", "serve", "--expected-release", software_release()]}}}
        (output / "mcp.json").write_text(json.dumps({
            "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json", **registration}, indent=2) + "\n")
        (output / ".mcp.json").write_text(json.dumps(registration, indent=2) + "\n")
        codex = output / ".codex-plugin"
        codex.mkdir()
        (codex / "plugin.json").write_text(json.dumps({**manifest, "skills": "./skills/",
            "interface": {"displayName": DISPLAY_NAME}, "mcpServers": "./.mcp.json", "requires_local_executor": True}, indent=2) + "\n")
    except BaseException:
        shutil.rmtree(output)
        raise
    return output


def check_plugin_registration(output):
    """Verify both portable MCP declarations against the running release."""
    expected = {"type": "stdio", "command": "ca",
                "args": ["mcp", "serve", "--expected-release", software_release()]}
    for name in ("mcp.json", ".mcp.json"):
        value = json.loads((output / name).read_text())
        if value.get("mcpServers", {}).get(SERVER_NAME) != expected:
            raise SkillPackageError("skill.runtime: Export this plugin again from the selected runtime release.")
    return {"server": SERVER_NAME, "config_file": str(output / "mcp.json")}
