"""Select a native plugin manager and read its user-profile plugin inventory."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess

from ._tools.runtime_checks import HOSTS, InstallationError
from .private_workspace import private_directory
from .process_executable import executable_directories, find_executable, ordinary_path
from .setup_transaction import regular_path
from .toolkit_marketplace import MARKETPLACE, PLUGIN_ID, other_wheel_owns_marketplace

PUBLIC_EDITION = "continuous-assurance"


@dataclass(frozen=True)
class Profile:
    assistant: str
    root: Path

    def record(self):
        return {"assistant": self.assistant, "profile_root": str(self.root)}


def profile(assistant, profile_root=None, *, default_profile=False):
    variable, default = HOSTS[assistant]
    supplied = profile_root or (None if default_profile else os.environ.get(variable))
    return Profile(assistant, regular_path(Path(supplied or Path.home() / default).expanduser().absolute()))


def windows_npm_command(name):
    # npm exposes batch shims on Windows. Run the package's executable or Node
    # entry point directly so profile and marketplace paths remain argv values.
    node = find_executable("node") if name == "codex" else None
    for directory in executable_directories():
        packages = directory / "node_modules"
        if name == "claude":
            binary = find_executable(str(packages / "@anthropic-ai/claude-code/bin/claude.exe"))
            if binary:
                return [binary]
        elif node:
            entry = packages / "@openai/codex/bin/codex.js"
            if entry.is_file():
                return [node, str(entry)]
    return None


def host_command(name):
    executable = find_executable(name)
    if executable:
        return [executable]
    if os.name == "nt":
        command = windows_npm_command(name)
        if command:
            return command
    raise InstallationError(f"setup.host: Install {name} and put its native plugin manager on PATH.")


def rows(value, key=None):
    if key is not None and isinstance(value, dict):
        value = value.get(key)
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise InstallationError("setup.host: The assistant returned an unrecognized plugin inventory.")
    return value


@dataclass(frozen=True)
class Installed:
    enabled: bool
    version: str
    path: str | None


class PluginManager:
    def __init__(self, selected):
        self.profile = selected
        self.claude = selected.assistant == "claude"
        self.command = host_command(selected.assistant)

    def run(self, *args, structured=False):
        env = os.environ.copy()
        variable, default = HOSTS[self.profile.assistant]
        if self.profile.root == Path.home() / default:
            env.pop(variable, None)
        else:
            env[variable] = str(self.profile.root)
        command = [*self.command, "plugin", *map(str, args)]
        if structured:
            command.append("--json")
        with private_directory(prefix="ca-plugin-host-") as cwd:
            try:
                result = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            except subprocess.TimeoutExpired as exc:
                raise InstallationError(f"setup.host: {self.profile.assistant} timed out during {' '.join(map(str, args))}.") from exc
        if result.returncode:
            detail = (result.stderr.strip() or result.stdout.strip())
            raise InstallationError(f"setup.host: {self.profile.assistant} plugin {' '.join(map(str, args))} failed. {detail}")
        if structured:
            try:
                return json.loads(result.stdout)
            except ValueError as exc:
                raise InstallationError(f"setup.host: {self.profile.assistant} did not return JSON for {args[0]}.") from exc

    def registered(self, market, *, refreshing=False):
        def local_path(location, *, local):
            path = ordinary_path(location) if isinstance(location, str) else None
            if not local or path is None or not path.is_absolute() or ".." in path.parts:
                raise InstallationError(f"setup.source: {MARKETPLACE} has an invalid local origin ({location}).")
            return path

        values = self.run("marketplace", "list", structured=True)
        inventory = rows(values, None if self.claude else "marketplaces")
        if any(not isinstance(row.get("name"), str) or not row["name"].strip() for row in inventory):
            raise InstallationError("setup.host: A marketplace has no name in the native inventory.")
        entries = [row for row in inventory if row["name"] == MARKETPLACE]
        if not entries:
            return False
        if len(entries) != 1:
            raise InstallationError(f"setup.source: Multiple marketplace roots use the name {MARKETPLACE}.")
        entry, = entries
        if self.claude:
            root = local_path(entry.get("path"), local=entry.get("source") == "directory")
        else:
            # Codex always reports the effective root. On Windows its configured
            # source lookup can omit marketplaceSource for the same drive path.
            root = local_path(entry.get("root"), local=True)
            if "marketplaceSource" in entry:
                origin = entry["marketplaceSource"]
                if not isinstance(origin, dict):
                    raise InstallationError(f"setup.host: Invalid marketplace source for {MARKETPLACE}.")
                source = local_path(origin.get("source"), local=origin.get("sourceType") == "local")
                if source != root:
                    raise InstallationError(f"setup.source: {MARKETPLACE} lists root {root} with conflicting source {source}.")
        if root == market:
            return True
        if refreshing and other_wheel_owns_marketplace(root):
            return False
        raise InstallationError(f"setup.source: {MARKETPLACE} is registered from another source ({root}). "
                                f"Inspect it in {self.profile.assistant} before selecting {market}.")

    def installed(self):
        values = self.run("list", structured=True)
        installed = None
        for entry in rows(values, None if self.claude else "installed"):
            key = entry.get("id" if self.claude else "pluginId")
            if not isinstance(key, str) or not key:
                raise InstallationError("setup.host: An installed plugin has no qualified ID.")
            if key.partition("@")[0] == PUBLIC_EDITION:
                raise InstallationError(f"setup.edition: {key} is installed in {self.profile.root}. "
                                        f"Uninstall the Continuous Assurance skills-only plugin or select another {self.profile.assistant} profile.")
            if key == PLUGIN_ID:
                if installed is not None:
                    raise InstallationError(f"setup.host: Multiple installations of {PLUGIN_ID} appear in this profile.")
                if self.claude and entry.get("scope") != "user":
                    raise InstallationError(f"setup.scope: {key} is already installed at {entry.get('scope')} scope.")
                if not isinstance(entry.get("enabled"), bool):
                    raise InstallationError(f"setup.host: Missing enablement state for {key}.")
                installed = Installed(entry["enabled"], entry.get("version", ""),
                                      entry.get("readFromFolder") or entry.get("installPath"))
        return installed

    def register(self, market):
        scope = ["--scope", "user"] if self.claude else []
        self.run("marketplace", "add", market, *scope)

    def install(self, *, updating):
        if self.claude:
            self.run("update" if updating else "install", PLUGIN_ID, "--scope", "user")
            return None
        result = self.run("add", PLUGIN_ID, structured=True)
        if (not isinstance(result, dict) or result.get("pluginId") != PLUGIN_ID
                or not isinstance(result.get("installedPath"), str) or not result["installedPath"]):
            raise InstallationError("setup.host: Codex did not report the installed MCP plugin path.")
        return result["installedPath"]
