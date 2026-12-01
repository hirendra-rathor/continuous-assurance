"""Host configuration adapters for one project-independent MCP registration.

These adapters own installation locations and serialization. Workspace access
uses MCP capabilities in the server and has no assistant-specific branches.
"""

from dataclasses import dataclass
from collections.abc import Mapping
import json
import os
from pathlib import Path

from ._tools.runtime_checks import InstallationError, host_skill_root
from .setup_transaction import read_file, regular_path


SERVER_NAME = "continuous-assurance"


def json_object(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise InstallationError(f"setup.config: Duplicate JSON key {key!r}.")
            result[key] = value
        return result
    result = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(result, dict):
        raise InstallationError("setup.config: Expected a configuration object.")
    return result


@dataclass(frozen=True)
class Profile:
    assistant: str
    root: Path
    skills: Path
    config: Path

    @property
    def state(self):
        return self.root / f".continuous-assurance/registration-{self.assistant}.json"

    @property
    def transaction(self):
        return self.root / f".continuous-assurance/transaction-{self.assistant}"

    def record(self):
        return {"assistant": self.assistant, "profile_root": str(self.root),
                "skills_root": str(self.skills), "config_file": str(self.config)}


def profile(assistant, profile_root=None, *, default_profile=False, skills_root=None):
    if assistant not in ("codex", "claude"):
        raise InstallationError(f"setup.assistant: Unsupported assistant {assistant!r}.")
    variable = "CODEX_HOME" if assistant == "codex" else "CLAUDE_CONFIG_DIR"
    supplied = profile_root or (None if default_profile else os.environ.get(variable))
    root = regular_path(Path(supplied or Path.home() / ("." + assistant)).expanduser().absolute())
    if skills_root is not None:
        skills = Path(skills_root).expanduser().absolute()
    elif default_profile or profile_root is not None:
        skills = root / "skills"
    else:
        skills = host_skill_root(assistant)
    config = root / "config.toml" if assistant == "codex" else (root if supplied else Path.home()) / ".claude.json"
    return Profile(assistant, root, regular_path(skills), regular_path(config))


def registration(assistant, python):
    result = {"command": str(python), "args": ["-I", "-m", "continuous_assurance", "mcp", "serve"]}
    if assistant == "claude":
        result["type"] = "stdio"
    return result


def configured(profile, raw=None):
    if raw is None:
        raw = profile.config.read_text(encoding="utf-8") if profile.config.exists() else ""
    try:
        if profile.assistant == "codex":
            import tomlkit
            document = tomlkit.parse(raw)
            key = "mcp_servers"
        else:
            document = json_object(raw) if raw else {}
            key = "mcpServers"
    except ValueError as exc:
        format_name = "TOML" if profile.assistant == "codex" else "JSON"
        raise InstallationError(f"setup.config: Invalid {format_name} settings.\nFile: {profile.config}\n{exc}") from exc
    servers = document.get(key, {})
    if not isinstance(servers, Mapping):
        raise InstallationError(f"setup.config: {key} must be an object in {profile.config}.")
    return document, key, servers.get(SERVER_NAME)


def replacement(profile, desired, previous):
    """Preserve unrelated config and user options on an owned registration."""
    raw, before = read_file(profile.config)
    document, key, existing = configured(profile, raw.decode("utf-8"))
    if previous is not None and not isinstance(previous, Mapping):
        raise InstallationError("setup.ownership: The saved launcher receipt is malformed.")
    if existing is not None:
        if (not previous or not isinstance(existing, Mapping)
                or any(existing.get(name) != value for name, value in previous.items())):
            raise InstallationError(f"setup.ownership: The {SERVER_NAME} MCP server entry was created or changed outside setup.\nFile: {profile.config}\nRename or remove that entry before retrying.")
        if all(existing.get(name) == value for name, value in desired.items()):
            return raw, before
    if key not in document:
        document[key] = {}
    if existing is None:
        document[key][SERVER_NAME] = desired
    else:
        for name, value in desired.items():
            document[key][SERVER_NAME][name] = value
    if profile.assistant == "codex":
        import tomlkit
        return tomlkit.dumps(document).encode(), before
    return (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode(), before
