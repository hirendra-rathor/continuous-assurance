"""Install the wheel's MCP plugin through its assistant and refresh remembered profiles."""

import json
from pathlib import Path
import sys

from .assistant_config import PluginManager, Profile, profile
from ._tools.runtime_checks import HOSTS, InstallationError, same_interpreter, selected_wheel
from ._tools.skill_packages import SKILLS
from .process_executable import ordinary_path
from .repository_files import atomic_write
from .setup_transaction import locked, regular_path, trusted_directory, trusted_file
from .shell_commands import shell_command
from .skill_distribution import PLUGIN, bundle_digest
from .toolkit_marketplace import MARKETPLACE, PLUGIN_ID, marketplace_root, plugin_source, prepared_bundle, publish_bundle


def registry_path():
    return Path(sys.prefix).absolute() / ".continuous-assurance/native-plugins.json"


def registry(path):
    if not path.parent.exists():
        return []
    trusted_file(path)
    if not path.exists():
        return []
    records = json.loads(path.read_bytes())
    if not isinstance(records, list):
        raise InstallationError(f"setup.state: Invalid native plugin registry at {path}.")
    for entry in records:
        if (not isinstance(entry, dict) or entry.get("assistant") not in HOSTS
                or not isinstance(entry.get("profile_root"), str) or not Path(entry["profile_root"]).is_absolute()
                or ".." in Path(entry["profile_root"]).parts
                or not isinstance(entry.get("pending"), bool) or entry.get("plugin") != PLUGIN_ID):
            raise InstallationError(f"setup.state: Invalid native plugin record at {path}.")
    return records


def matches(entry, selected):
    return entry["assistant"] == selected.assistant and Path(entry["profile_root"]) == selected.root


def remember(records, selected, entry):
    previous = next((item for item in records if matches(item, selected)), None)
    if entry == previous:
        return
    updated = [item for item in records if not matches(item, selected)]
    if entry is not None:
        updated.append(entry)
    atomic_write(registry_path(), (json.dumps(updated, indent=2) + "\n").encode(), replace=True, creation_mode=0o600)
    records[:] = updated


def repair_command(selected):
    return shell_command([str(Path(sys.executable).absolute()), "-I", "-m", "continuous_assurance",
                          "setup", "--assistant", selected.assistant, "--profile-root", str(selected.root)])


def active_path(selected, market, installed, reported=None):
    cache = selected.root / "plugins/cache" / MARKETPLACE / PLUGIN
    raw = installed.path or reported
    if raw is None and selected.assistant == "codex":
        # Codex list reports the active installed version. A user can reinstall
        # through Codex even after a toolkit refresh observed an empty cache.
        version = installed.version
        if not isinstance(version, str) or version in ("", ".", "..") or Path(version).name != version:
            raise InstallationError(f"setup.host: Codex did not identify the installed version of {PLUGIN_ID}.")
        raw = str(cache / version)
    if not isinstance(raw, str) or not raw:
        raise InstallationError(f"setup.host: Missing installed path for {PLUGIN_ID}.")
    path = ordinary_path(raw)
    if (selected.assistant == "claude" and path == plugin_source(market)) or path.parent == cache:
        return regular_path(path)
    raise InstallationError(f"setup.path: Unexpected installed path for {PLUGIN_ID}: {path}")


def reconcile(selected, wheel, market, records, *, refreshing, progress=None):
    def report(action):
        if progress is not None:
            progress(selected.assistant, action)

    previous = next((entry for entry in records if matches(entry, selected)), {})
    manager = PluginManager(selected)
    report("Checking installed plugins")
    installed = None if refreshing else manager.installed()
    registered = manager.registered(market, refreshing=refreshing)
    if refreshing:
        if not registered:
            remember(records, selected, None)
            return {**selected.record(), "status": "forgotten",
                    "reason": "marketplace removed or registered to another toolkit environment"}
        installed = manager.installed()
        if installed is None and previous.get("pending"):
            raise InstallationError("setup.pending: A native installation was interrupted. Retry the explicit setup command.")

    wanted = publish_bundle(market, registry_path().parent, wheel["python"])
    entry = {**selected.record(), "marketplace": str(market), "plugin": PLUGIN_ID, "python": wheel["python"],
             "software_release": wheel["release"], "bundle_digest": wanted, "pending": False}
    path = active_path(selected, market, installed) if installed else None
    changed = previous.get("bundle_digest") != wanted
    if refreshing and installed is None:
        status = "uninstalled"
    else:
        enabled = installed is None or installed.enabled
        stale = path is None or bundle_digest(path) != wanted
        needs_install = installed is None or ((enabled or manager.claude) and
                        (stale or (manager.claude and installed.version != wheel["release"])))
        if needs_install or not registered:
            # Record intent before either external side effect. A retry reads
            # the manager again, including a completed add with a lost reply.
            remember(records, selected, {**previous, **entry, "pending": True})
            if not registered:
                report("Registering the Continuous Assurance marketplace")
                manager.register(market)
                if not manager.registered(market):
                    raise InstallationError(f"setup.host: {MARKETPLACE} was not registered from {market}.")
            if needs_install:
                report("Updating Continuous Assurance MCP" if installed else "Installing Continuous Assurance MCP")
                cache = manager.install(updating=installed is not None)
                report("Verifying the installed plugin")
                installed = manager.installed()
                if installed is None:
                    raise InstallationError(f"setup.host: The assistant did not install {PLUGIN_ID}.")
                path = active_path(selected, market, installed, cache)
                if installed.enabled != enabled:
                    raise InstallationError(f"setup.host: The enablement of {PLUGIN_ID} changed during installation.")
                changed = True
        if installed.enabled and (path is None or bundle_digest(path) != wanted):
            raise InstallationError(f"setup.stale: The active plugin at {path} differs from the wheel.")
        status = "enabled" if installed.enabled else "disabled"
    entry["installed_path"] = str(path) if path else None
    remember(records, selected, entry)
    return {**entry, "operation": "assistant.setup", "outcome": "ready", "status": status,
            "skills": list(SKILLS), "changed": changed}


def install(assistant, *, profile_root=None, selection=None, progress=None):
    wheel = selected_wheel()
    market = marketplace_root()
    selected = selection or profile(assistant, profile_root)
    trusted_directory(selected.root, create=True)
    with locked([registry_path().parent / "setup.lock", selected.root / ".continuous-assurance/setup.lock"]):
        return reconcile(selected, wheel, market, registry(registry_path()), refreshing=False, progress=progress)


def refresh(*, progress=None):
    results, forgotten, failures = [], [], []
    with locked([registry_path().parent / "setup.lock"]):
        records = registry(registry_path())
        if records:
            wheel, market = selected_wheel(), marketplace_root()
        for entry in records.copy():
            selected = Profile(entry["assistant"], Path(entry["profile_root"]))
            try:
                regular_path(selected.root)
                if not selected.root.exists():
                    remember(records, selected, None)
                    forgotten.append({**selected.record(), "reason": "assistant profile removed"})
                    continue
                with locked([selected.root / ".continuous-assurance/setup.lock"]):
                    result = reconcile(selected, wheel, market, records, refreshing=True, progress=progress)
                (forgotten if result["status"] == "forgotten" else results).append(result)
            except (OSError, ValueError, ImportError) as exc:
                failures.append({**selected.record(), "diagnostic": str(exc), "repair": repair_command(selected)})
    return {"operation": "assistant.setup.refresh", "outcome": "incomplete" if failures else "ready",
            "integrations": results, "forgotten": forgotten, "failures": failures}


def checked_plugin(assistant):
    """Observe the native source, enablement and effective installation without repairing it."""
    selected = profile(assistant)
    market = marketplace_root()
    manager = PluginManager(selected)
    installed = manager.installed()
    if not manager.registered(market) or installed is None:
        raise InstallationError(f"setup.missing: {PLUGIN_ID} is not installed from {market}.")
    if not installed.enabled:
        raise InstallationError(f"setup.disabled: Enable {PLUGIN_ID} in {assistant} to use the plugin.")
    path = active_path(selected, market, installed)
    binding = json.loads((plugin_source(market) / "skills/design-graph/runtime.json").read_bytes())
    python = binding.get("python") if isinstance(binding, dict) else None
    if not same_interpreter(python, str(Path(sys.executable).absolute())):
        raise InstallationError(f"setup.stale: The published plugin is bound to a different interpreter: {python}")
    with prepared_bundle(python) as prepared:
        wanted = bundle_digest(prepared)
    if bundle_digest(path) != wanted or bundle_digest(plugin_source(market)) != wanted:
        raise InstallationError(f"setup.stale: The plugin at {path} differs from this wheel's bound bundle.")
    return path
