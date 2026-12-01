"""Install a complete assistant integration and remember it for runtime upgrades."""

from collections.abc import Mapping
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile

from . import assistant_config as config
from ._tools.runtime_checks import InstallationError, selected_wheel, same_interpreter
from ._tools.skill_packages import SKILLS, SKILL_RESOURCE_PATH, PREVIOUS_NAMES, OWNER, install_skills, installation_destination
from .runtime_resources import runtime_root
from .repository_files import atomic_write
from .shell_commands import shell_command
from .skill_distribution import _prepared_source
from .setup_transaction import Transaction, locked, regular_path, trusted_directory, trusted_file


def registry_path():
    return Path(sys.prefix).absolute() / ".continuous-assurance/integrations.json"


def registry(path):
    trusted_file(path)
    value = config.json_object(path.read_text()) if path.exists() else {"version": 1, "integrations": []}
    if value.get("version") != 1 or not isinstance(value.get("integrations"), list):
        raise InstallationError(f"setup.state: Invalid integration registry {path}.")
    for entry in value["integrations"]:
        remembered_profile(entry)
    return value


def remembered_profile(entry):
    """Remembered paths cannot grant a new configuration destination."""
    fields = {"assistant", "profile_root", "skills_root", "config_file"}
    if (not isinstance(entry, dict) or set(entry) != fields
            or not all(isinstance(v, str) and v for v in entry.values())
            or entry["assistant"] not in ("codex", "claude")):
        raise InstallationError("setup.state: Invalid remembered profile.")
    selected = config.Profile(entry["assistant"], *(regular_path(Path(entry[field]))
                              for field in ("profile_root", "skills_root", "config_file")))
    allowed = {selected.root / ("config.toml" if selected.assistant == "codex" else ".claude.json")}
    if selected.assistant == "claude" and selected.root == Path.home() / ".claude":
        allowed.add(Path.home() / ".claude.json")
    if selected.config not in allowed:
        raise InstallationError("setup.state: Remembered configuration is not a supported profile location.")
    return selected


def profile_paths(selected):
    names = {*SKILLS, *(name for old in PREVIOUS_NAMES.values() for name in old)}
    return {selected.config, selected.state, registry_path(), *(selected.skills / name for name in names)}


def profile_locks(selected):
    return [selected.root / ".continuous-assurance/setup.lock", selected.skills / ".continuous-assurance-setup.lock"]


def trust_profile(selected, *, create=False):
    remembered_profile(selected.record())
    for directory in {selected.root, selected.skills, selected.config.parent}:
        if create or directory.exists():
            trusted_directory(directory, create=create)
    if selected.state.parent.exists():
        trusted_file(selected.state)
    if selected.config.parent.exists():
        trusted_file(selected.config)
    if selected.transaction.exists():
        raise InstallationError(f"setup.recovery: Profile-local journal {selected.transaction} cannot authorize recovery. Inspect it before retrying.")


@contextmanager
def installation_lock():
    """Recover the one coordinated transaction before consulting the registry.

    The pending profile is durable before the journal and is removed after it.
    This also finds an interrupted first installation with no registry entry.
    """
    directory = registry_path().parent
    with locked([directory / "setup.lock"]):
        pending = directory / "pending-profile.json"
        root = directory / "setup-transaction"
        trusted_file(pending)
        if pending.exists():
            selected = remembered_profile(config.json_object(pending.read_text()))
            trust_profile(selected)
            with locked(profile_locks(selected)):
                Transaction(root, profile_paths(selected)).recover()
            pending.unlink()
        elif root.exists():
            raise InstallationError(f"setup.recovery: Missing profile selection for {root}; inspect before retrying.")
        yield root, pending


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def owned_registration(selected):
    trust_profile(selected)
    if not selected.state.exists():
        return None
    owner = config.json_object(selected.state.read_text())
    if owner.get("owner") != "continuous-assurance:v1" or owner.get("profile") != selected.record():
        raise InstallationError(f"setup.ownership: Unrecognized integration ownership at {selected.state}.")
    previous = owner.get("registration")
    if not isinstance(previous, dict) or not isinstance(previous.get("command"), str):
        raise InstallationError(f"setup.ownership: Invalid launcher receipt at {selected.state}.")
    return previous


def forget_stale(selected, python):
    """Forget missing or rebound receipts without writing to the profile."""
    path = registry_path()
    with installation_lock():
        previous = owned_registration(selected)
        if previous is not None and same_interpreter(previous["command"], python):
            return None
        remembered = registry(path)
        remembered["integrations"] = [entry for entry in remembered["integrations"] if entry != selected.record()]
        atomic_write(path, encoded(remembered), replace=True)
    return "ownership receipt is missing" if previous is None else "profile belongs to another runtime"


def repair_command(selected):
    """Keep the recorded profile and any separate skill destination in the remedy."""
    command = [str(Path(sys.executable).absolute()), "-I", "-m", "continuous_assurance",
               "setup", "--assistant", selected.assistant]
    if selected.assistant == "claude" and selected.config.parent != selected.root:
        return shell_command([*command, "--default-profile"])
    command.extend(["--profile-root", str(selected.root)])
    if selected.skills != selected.root / "skills":
        command.extend(["--skills-root", str(selected.skills)])
    return shell_command(command)


def install(assistant, *, profile_root=None, selection=None, refreshing=False):
    """Stage skills, config, ownership, and upgrade registration before publishing."""
    wheel = selected_wheel()
    selected = selection or config.profile(assistant, profile_root)
    state_path = registry_path()
    trust_profile(selected, create=True)
    with installation_lock() as (transaction_root, pending), locked(profile_locks(selected)):
        transaction = Transaction(transaction_root, profile_paths(selected))
        previous = owned_registration(selected)
        if refreshing and (not isinstance(previous, dict) or not same_interpreter(previous.get("command"), wheel["python"])):
            raise InstallationError(f"setup.ownership: {selected.config} is no longer bound to this runtime. Select its runtime explicitly with assistant setup.")
        desired = config.registration(assistant, wheel["python"])
        config_bytes, config_before = config.replacement(selected, desired, previous)
        remembered = registry(state_path)
        remembered["integrations"] = [entry for entry in remembered["integrations"]
                                       if entry.get("config_file") != str(selected.config)]
        remembered["integrations"].append(selected.record())
        source = runtime_root() / SKILL_RESOURCE_PATH
        destinations = {name: installation_destination(str(selected.skills), source / name, name) for name in SKILLS}
        retired = {}
        for name, predecessors in PREVIOUS_NAMES.items():
            for old in predecessors:
                destination = selected.skills / old
                if destination.is_dir() and not destination.is_symlink() and (destination / OWNER).exists():
                    retired[destination] = None
                    installation_destination(str(selected.skills), source / name, old)
        with tempfile.TemporaryDirectory(prefix="assurance-setup-") as temporary:
            staging = Path(temporary).resolve()
            prepared = _prepared_source(staging / "source", bind_runtime=True)
            staged = install_skills(SKILLS, str(staging / "skills"), prepared)
            replacements = {destinations[name]: staged[name] for name in SKILLS}
            replacements.update(retired)
            replacements.update({selected.config: config_bytes,
                selected.state: encoded({"owner": "continuous-assurance:v1", "profile": selected.record(),
                                         "registration": desired, "software_release": wheel["release"]}),
                state_path: encoded(remembered)})
            atomic_write(pending, encoded(selected.record()), replace=False, creation_mode=0o600)
            try:
                changed_paths = transaction.apply(replacements, expected={selected.config: config_before})
            finally:
                if not transaction.root.exists():
                    pending.unlink()
    return {"operation": "assistant.setup", "outcome": "ready", **selected.record(),
            "server": config.SERVER_NAME, "python": wheel["python"], "software_release": wheel["release"],
            "skills": list(SKILLS), "changed": bool(changed_paths - {state_path})}


def refresh():
    """Called by a fresh interpreter after an upgrade reconciles dependencies."""
    with installation_lock():
        records = registry(registry_path())["integrations"]
    python = selected_wheel()["python"]
    results, forgotten, failures = [], [], []
    for entry in records:
        selected = remembered_profile(entry)
        try:
            reason = forget_stale(selected, python)
            if reason:
                forgotten.append({**entry, "reason": reason})
            else:
                results.append(install(selected.assistant, selection=selected, refreshing=True))
        except (OSError, ValueError, ImportError) as exc:
            failures.append({**entry, "diagnostic": str(exc), "repair": repair_command(selected)})
    return {"operation": "assistant.setup.refresh", "outcome": "incomplete" if failures else "ready",
            "integrations": results, "forgotten": forgotten, "failures": failures}


def check(assistant):
    """Diagnose installed registration and ownership without changing settings."""
    selected = config.profile(assistant)
    trust_profile(selected)
    if not selected.state.is_file():
        raise InstallationError("setup.missing: The Continuous Assurance MCP server has not been set up for this assistant.")
    owner = config.json_object(selected.state.read_text())
    expected = config.registration(assistant, str(Path(sys.executable).absolute()))
    previous = owner.get("registration")
    if isinstance(previous, dict) and same_interpreter(previous.get("command"), expected["command"]):
        expected["command"] = previous["command"]
    _, _, actual = config.configured(selected)
    if (owner.get("owner") != "continuous-assurance:v1" or owner.get("registration") != expected
            or owner.get("profile") != selected.record() or not isinstance(actual, Mapping) or any(actual.get(k) != value for k, value in expected.items())):
        raise InstallationError("setup.stale: The Continuous Assurance MCP server configuration does not match "
                                f"this installation.\nFile: {selected.config}")
    return {"server": config.SERVER_NAME, "config_file": str(selected.config)}
