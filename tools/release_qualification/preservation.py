"""Seed and compare unrelated profile content across qualification journeys."""

import json
from pathlib import Path
import tomllib

import tomlkit

from .package_smoke import require
from .skills_smoke import SERVER, file_inventory

HOSTS = ("codex", "claude")
RETAINED_OPTIONS = {"codex": {"startup_timeout_sec": 45}, "claude": {"timeout": 45000}}


def profile_root(sandbox, host):
    return sandbox.workspace / "profiles" / host


def config_path(root, host):
    return root / ("config.toml" if host == "codex" else ".claude.json")


def read_config(root, host):
    text = config_path(root, host).read_text()
    return tomllib.loads(text) if host == "codex" else json.loads(text)


def server_key(host):
    return "mcp_servers" if host == "codex" else "mcpServers"


def seed_profiles(sandbox):
    for host in HOSTS:
        root = profile_root(sandbox, host)
        skill = root / "skills" / "personal-note"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("# Personal note\nPreserve these unrelated bytes.\n")
        settings = {"qualification_preference": "keep this value", server_key(host): {
            "unrelated-server": {"command": "/never-executed", "args": ["personal"]}}}
        config_path(root, host).write_text(tomlkit.dumps(settings) if host == "codex" else json.dumps(settings))
    return snapshot(sandbox)


def snapshot(sandbox):
    result = {}
    for host in HOSTS:
        root = profile_root(sandbox, host)
        settings = read_config(root, host)
        require(isinstance(settings, dict) and isinstance(settings.get(server_key(host)), dict),
                "journey-preservation", "Profile settings or the MCP server table is malformed.")
        owned = settings.get(server_key(host), {}).pop(SERVER, {})
        result[host] = {"settings": settings, "skill_files": file_inventory(root / "skills" / "personal-note"),
                        "owned_options": {key: owned[key] for key in RETAINED_OPTIONS[host] if key in owned}}
    return result


def retain_options(sandbox):
    """Simulate user-owned timeout options after the first successful setup."""
    for host in HOSTS:
        root = profile_root(sandbox, host)
        path = config_path(root, host)
        settings = tomlkit.parse(path.read_text()) if host == "codex" else json.loads(path.read_text())
        settings[server_key(host)][SERVER].update(RETAINED_OPTIONS[host])
        path.write_text(tomlkit.dumps(settings) if host == "codex" else json.dumps(settings))
    return snapshot(sandbox)


def compare_profiles(sandbox, before):
    observed = snapshot(sandbox)
    require(observed == before, "journey-preservation", "Unrelated profile content or retained server options changed.")
    return observed


def plugin_inventory(root: Path):
    return file_inventory(root)
