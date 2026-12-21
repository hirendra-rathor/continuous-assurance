"""Exercise native setup, publication and refresh with real wheel assets and temporary profiles.

Only wheel identity, its installation directory and the external plugin executables
are substituted. The real host qualification checks plugin discovery and live stdio.
"""

import base64
import csv
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
from types import SimpleNamespace
import sys

import pytest

from continuous_assurance import assistant_config as config, assistant_setup as setup, process_executable
from continuous_assurance._tools.runtime_checks import InstallationError
from continuous_assurance.cli import main
from continuous_assurance.repository_files import software_release
from continuous_assurance.skill_distribution import PLUGIN, bundle_digest
from continuous_assurance.toolkit_marketplace import CATALOG, MARKETPLACE, PLUGIN_ID, plugin_source
from tests import native_plugin_test_support as native


@pytest.fixture
def installation(tmp_path, monkeypatch):
    market = tmp_path / "venv with spaces/share/continuous-assurance/marketplace"
    catalog = market / ".claude-plugin/marketplace.json"
    catalog.parent.mkdir(parents=True)
    catalog.write_bytes((Path(__file__).parents[3] / "distribution/toolkit-marketplace/.claude-plugin/marketplace.json").read_bytes())
    wheel = {"python": sys.executable, "release": software_release()}
    monkeypatch.setattr(setup, "selected_wheel", lambda: wheel)
    monkeypatch.setattr(setup, "registry_path", lambda: tmp_path / "venv with spaces/.continuous-assurance/native-plugins.json")
    monkeypatch.setattr(setup, "marketplace_root", lambda: market)
    monkeypatch.setattr(config, "host_command", lambda name: [sys.executable, native.__file__, name])
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    return market


@pytest.mark.parametrize("host", ("claude", "codex"))
def test_setup_registers_once_and_checks_the_loaded_bundle(installation, host):
    selected = config.profile(host)
    result = setup.install(host)
    active = Path(result["installed_path"])
    assert result["status"] == "enabled" and result["changed"]
    assert (active == plugin_source(installation)) == (host == "claude")
    assert sorted(p.name for p in (active / "skills").iterdir()) == sorted(result["skills"])
    assert json.loads((active / ".mcp.json").read_bytes())["mcpServers"]["continuous-assurance"] == {
        "type": "stdio", "command": sys.executable,
        "args": ["-I", "-m", "continuous_assurance", "mcp", "serve", "--expected-release", software_release()]}
    assert not (active / "plugin.json").exists()  # The native manifest supports an absolute Python.
    assert setup.checked_plugin(host) == active
    assert not setup.install(host)["changed"] and len(native.fixture_state(selected.root)["calls"]) == 2
    assert not (selected.root / "skills").exists()
    assert setup.refresh()["integrations"][0]["changed"] is False


@pytest.mark.parametrize("host", ("claude", "codex"))
@pytest.mark.parametrize("public_catalog", ("continuous-assurance-plugins", "directory"))
def test_disabled_public_plugin_blocks_setup_and_doctor_but_catalog_alone_is_allowed(installation, host, public_catalog):
    selected = config.profile(host)
    state = native.fixture_state(selected.root)
    state["markets"][public_catalog] = "/public"
    state["installed"][f"continuous-assurance@{public_catalog}"] = {"enabled": False}
    native.save_state(selected.root, state)
    if host == "codex" and public_catalog == "directory":
        (selected.root / "plugins/cache/directory/continuous-assurance/1").mkdir(parents=True)
        settings = selected.root / "config.toml"
        settings.write_text('[plugins."continuous-assurance@directory"]\nenabled = false\n')
    with pytest.raises(InstallationError, match="setup.edition:.*Uninstall"):
        setup.install(host)
    with pytest.raises(InstallationError, match="setup.edition:"):
        setup.checked_plugin(host)
    assert not native.fixture_state(selected.root)["calls"] and not plugin_source(installation).exists()
    state["installed"].clear()
    native.save_state(selected.root, state)
    if host == "codex" and public_catalog == "directory":
        settings.write_text("")  # A leftover cache alone is not an installation.
    assert setup.install(host)["status"] == "enabled"


@pytest.mark.parametrize("settings,diagnostic", [
    (None, None),
    ('[plugins."another@directory"]\nenabled = true', None),
    ('plugins = []', "setup.host: Invalid plugin settings"),
    ('[plugins', "setup.host: Cannot read Codex plugin settings"),
])
def test_codex_requires_registration_to_treat_a_custom_cache_as_installed(installation, settings, diagnostic):
    selected = config.profile("codex")
    (selected.root / "plugins/cache/directory/continuous-assurance/1").mkdir(parents=True)
    if settings is not None:
        (selected.root / "config.toml").write_text(settings)
    if diagnostic:
        with pytest.raises(InstallationError, match=diagnostic):
            setup.install("codex")
        assert not plugin_source(installation).exists()
    else:
        assert config.PluginManager(selected).installed() is None


def test_codex_scopes_every_inventory_read_to_the_two_distribution_marketplaces(installation, monkeypatch):
    queries = []
    run = config.PluginManager.run

    def observe(manager, *args, **kwargs):
        if args[0] == "list":
            queries.append(args)
        return run(manager, *args, **kwargs)

    monkeypatch.setattr(config.PluginManager, "run", observe)
    pair = [("list", "--marketplace", "continuous-assurance-plugins"),
            ("list", "--marketplace", "continuous-assurance-toolkit")]
    active = setup.install("codex")["installed_path"]
    assert queries == pair * 2  # Before registration and after install.
    queries.clear()
    assert setup.checked_plugin("codex") == Path(active)
    assert queries == pair
    queries.clear()
    assert setup.refresh()["outcome"] == "ready"
    assert queries == pair


@pytest.mark.parametrize("invalid", [[], {}, {"installed": "unknown"}, {"installed": [{}]}])
def test_codex_requires_a_valid_inventory_from_each_marketplace(installation, monkeypatch, invalid):
    def inventory(manager, *args, **kwargs):
        return {"installed": []} if args[-1] == "continuous-assurance-plugins" else invalid

    monkeypatch.setattr(config.PluginManager, "run", inventory)
    with pytest.raises(InstallationError, match="setup.host: .*([Ii]nventory|qualified ID)"):
        setup.install("codex")
    assert not plugin_source(installation).exists() and not setup.registry_path().exists()


def test_setup_reports_stages_to_stderr_and_keeps_json_quiet(installation, capsys):
    assert main(["setup", "--assistant", "codex"]) == 0
    output = capsys.readouterr()
    assert output.err.splitlines() == [
        "Checking installed plugins in Codex...",
        "Registering the Continuous Assurance marketplace in Codex...",
        "Installing Continuous Assurance MCP in Codex...",
        "Verifying the installed plugin in Codex...",
    ]
    assert output.out.startswith("Setup complete for Codex.")
    assert main(["setup", "--refresh", "--format", "json"]) == 0
    output = capsys.readouterr()
    assert not output.err and json.loads(output.out)["outcome"] == "ready"


@pytest.mark.parametrize("refresh", [False, True])
def test_broken_progress_after_native_install_preserves_verification_and_completion(
        installation, monkeypatch, capsys, refresh):
    if refresh:
        active = Path(setup.install("codex")["installed_path"])
        (active / "skills/design-graph/SKILL.md").write_text("stale")
    writes = []

    def write(message):
        if message.startswith("Verifying the installed plugin"):
            writes.append(message)
            raise BrokenPipeError("progress reader closed")

    args = ["--refresh"] if refresh else ["--assistant", "codex"]
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stderr", SimpleNamespace(write=write, flush=lambda: None))
        result = main(["setup", *args])
    assert len(writes) == 1 and result == 0
    assert ("REFRESHED" if refresh else "Setup complete for Codex") in capsys.readouterr().out
    record, = setup.registry(setup.registry_path())
    assert not record["pending"] and Path(record["installed_path"]) == setup.checked_plugin("codex")


def test_closed_stderr_pipe_does_not_change_the_exit_status_at_python_shutdown():
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as pipe:
        result = subprocess.run(
            [sys.executable, "-c", "from continuous_assurance.cli.setup import setup_progress\n"
             "with setup_progress('text') as report:\n"
             "    report('codex', 'Checking installed plugins')\n"
             "print('completed')"],
            stdout=subprocess.PIPE, stderr=pipe, text=True, timeout=10)
    assert result.stdout == "completed\n"
    assert result.returncode == 0


@pytest.mark.parametrize("host,variable,folder", [
    ("codex", "CODEX_HOME", ".codex"), ("claude", "CLAUDE_CONFIG_DIR", ".claude"),
])
@pytest.mark.parametrize("default", [True, False])
def test_timeout_identifies_the_child_profile_despite_an_exported_override(
        installation, monkeypatch, tmp_path, capsys, host, variable, folder, default):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    inherited = tmp_path / "ignored profile"
    monkeypatch.setenv(variable, str(inherited))
    expected = tmp_path / folder if default else tmp_path / "custom profile"
    options = ["--default-profile"] if default else ["--profile-root", str(expected)]

    def timeout(command, **kwargs):
        assert kwargs["env"].get(variable) == (None if default else str(expected))
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(config.subprocess, "run", timeout)
    assert main(["setup", "--assistant", host, *options]) == 2
    diagnostic = capsys.readouterr().err.split("After resolving")[0]
    assert f"setup.host: {host} timed out after 120 seconds" in diagnostic
    assert str(inherited) not in diagnostic and str(expected) in diagnostic
    setting = f"{variable} was unset" if default else f"{variable} was set to {expected}"
    assert setting in diagnostic


@pytest.mark.parametrize("market", ["continuous-assurance-plugins", "continuous-assurance-toolkit"])
def test_codex_timeout_names_the_scoped_command_and_stops_before_publication(installation, monkeypatch, market):
    calls = []

    def inventory(command, **kwargs):
        args = command[command.index("plugin"):]
        calls.append(args)
        if market in args:
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        return subprocess.CompletedProcess(command, 0, '{"installed": []}')

    monkeypatch.setattr(config.subprocess, "run", inventory)
    with pytest.raises(InstallationError, match=f"setup.host: codex timed out after 120 seconds .*plugin list --marketplace {market} --json"):
        setup.install("codex")
    assert calls[-1] == ["plugin", "list", "--marketplace", market, "--json"]
    assert not plugin_source(installation).exists() and not setup.registry_path().exists()


@pytest.mark.parametrize("row,diagnostic", [
    ({"root": "wheel"}, None),
    ({"root": "wheel", "marketplaceSource": {"sourceType": "local", "source": "wheel"}}, None),
    ({}, "setup.source:"),
    ({"root": "other"}, "setup.source:"),
    ({"root": "other", "marketplaceSource": {"sourceType": "local", "source": "wheel"}}, "setup.source:"),
    ({"root": "wheel", "marketplaceSource": {"sourceType": "local", "source": "other"}}, "setup.source:"),
    ({"root": "wheel", "marketplaceSource": {"sourceType": "git", "source": "wheel"}}, "setup.source:"),
    ({"root": "wheel", "marketplaceSource": None}, "setup.host:"),
])
def test_codex_verifies_effective_root_and_every_reported_origin(installation, monkeypatch, row, diagnostic):
    root = {"wheel": str(installation), "other": str(installation.parent / "other")}
    entry = {"name": MARKETPLACE, **row}
    if "root" in row:
        entry["root"] = root[row["root"]]
    if isinstance(row.get("marketplaceSource"), dict):
        origin = row["marketplaceSource"]
        entry["marketplaceSource"] = {**origin, "source": root[origin["source"]]}
    manager = config.PluginManager(config.profile("codex"))
    monkeypatch.setattr(manager, "run", lambda *args, **kwargs: {"marketplaces": [entry]})
    if diagnostic:
        with pytest.raises(InstallationError, match=diagnostic):
            manager.registered(installation)
    else:
        assert manager.registered(installation)


def test_windows_verbatim_paths_match_the_wheel_root_and_installed_cache(installation, monkeypatch):
    manager = config.PluginManager(config.profile("codex"))
    market = PureWindowsPath(r"D:\wheel\share\continuous-assurance\marketplace")
    selected = config.Profile("codex", PureWindowsPath(r"D:\profiles\codex"))
    cache = selected.root / "plugins/cache" / MARKETPLACE / PLUGIN / "1"
    # Exercise Windows path comparisons on all test runners. The Windows wheel
    # job exercises protected filesystem access against the actual cache.
    monkeypatch.setattr(process_executable, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(process_executable, "Path", PureWindowsPath)
    verbatim = "\\\\?\\"
    inventory = {"marketplaces": [{"name": MARKETPLACE, "root": verbatim + str(market)}]}
    monkeypatch.setattr(manager, "run", lambda *args, **kwargs: inventory)
    assert manager.registered(market)
    monkeypatch.setattr(setup, "regular_path", lambda path: path)
    installed = config.Installed(True, "1", None)
    assert setup.active_path(selected, market, installed, verbatim + str(cache)) == cache


def test_codex_rejects_duplicate_marketplace_roots(installation, monkeypatch):
    manager = config.PluginManager(config.profile("codex"))
    entries = [{"name": MARKETPLACE, "root": str(path)} for path in (installation, installation.parent)]
    monkeypatch.setattr(manager, "run", lambda *args, **kwargs: {"marketplaces": entries})
    with pytest.raises(InstallationError, match="setup.source: Multiple marketplace roots"):
        manager.registered(installation)


@pytest.mark.parametrize("host", ("codex", "claude"))
def test_foreign_source_is_preserved_and_registration_failure_can_be_retried(installation, host):
    selected = config.profile(host)
    state = native.fixture_state(selected.root)
    state["markets"][MARKETPLACE] = str(selected.root / "other")
    native.save_state(selected.root, state)
    with pytest.raises(InstallationError, match="setup.source:"):
        setup.install(host)
    assert native.fixture_state(selected.root) == state
    state["markets"].clear()
    state["deny_install"] = True
    native.save_state(selected.root, state)
    with pytest.raises(InstallationError, match="installation denied"):
        setup.install(host)
    assert setup.refresh()["outcome"] == "incomplete"
    assert "setup.pending:" in setup.refresh()["failures"][0]["diagnostic"]
    state = native.fixture_state(selected.root)
    assert state["markets"][MARKETPLACE] == str(installation)
    state["deny_install"] = False
    native.save_state(selected.root, state)
    setup.install(host)
    assert sum(cmd[:2] == ["marketplace", "add"] for cmd in native.fixture_state(selected.root)["calls"]) == 1


def test_same_release_refresh_repairs_codex_cache_and_respects_disable_and_uninstall(installation):
    selected = config.profile("codex")
    active = Path(setup.install("codex")["installed_path"])
    entry = active / "skills/design-graph/SKILL.md"
    entry.write_text("stale cached edition")
    state = native.fixture_state(selected.root)
    state["installed"][PLUGIN_ID]["enabled"] = False
    native.save_state(selected.root, state)
    result = setup.refresh()
    assert result["integrations"][0]["status"] == "disabled" and entry.read_text() == "stale cached edition"
    with pytest.raises(InstallationError, match="setup.disabled:"):
        setup.checked_plugin("codex")
    state["installed"][PLUGIN_ID]["enabled"] = True
    native.save_state(selected.root, state)
    with pytest.raises(InstallationError, match="setup.stale:"):
        setup.checked_plugin("codex")
    assert setup.refresh()["integrations"][0]["changed"]
    assert bundle_digest(active) == bundle_digest(plugin_source(installation))
    state = native.fixture_state(selected.root)
    state["installed"].clear()
    native.save_state(selected.root, state)
    assert setup.refresh()["integrations"][0]["status"] == "uninstalled"
    assert not native.fixture_state(selected.root)["installed"]
    assert native.fixture_state(selected.root)["calls"] == state["calls"]
    # An explicit reinstall through the native manager works before another ca setup.
    manager = config.PluginManager(selected)
    manager.install(updating=False)
    assert setup.checked_plugin("codex") == active
    state = native.fixture_state(selected.root)
    state["installed"].clear()
    state["markets"].clear()
    native.save_state(selected.root, state)
    assert setup.refresh()["forgotten"][0]["profile_root"] == str(selected.root)
    assert setup.refresh()["integrations"] == []


def test_refresh_isolates_failures_and_preserves_profile_in_repair(installation, capsys):
    for host in ("claude", "codex"):
        setup.install(host)
    selected = config.profile("claude")
    state = native.fixture_state(selected.root)
    state["installed"]["continuous-assurance@continuous-assurance-plugins"] = {"enabled": True}
    native.save_state(selected.root, state)
    assert main(["setup", "--refresh", "--format", "json"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert [row["assistant"] for row in result["integrations"]] == ["codex"]
    failure, = result["failures"]
    assert failure["repair"] == setup.repair_command(selected) and "setup.edition:" in failure["diagnostic"]


def test_setup_protects_unowned_bundle_and_rejects_unexpected_cache(installation):
    source = plugin_source(installation)
    source.mkdir(parents=True)
    keep = source / "keep"
    keep.write_text("owner")
    with pytest.raises(InstallationError, match="setup.ownership:"):
        setup.install("codex")
    assert keep.read_text() == "owner"
    with pytest.raises(InstallationError, match="setup.path:"):
        setup.active_path(config.profile("codex"), installation, config.Installed(True, "1", "/foreign/path"), None)


@pytest.fixture
def other_wheel(tmp_path, installation):
    prefix = tmp_path / "second toolkit"
    catalog = prefix / CATALOG
    catalog.parent.mkdir(parents=True)
    catalog.write_bytes((installation / ".claude-plugin/marketplace.json").read_bytes())
    (prefix / "pyvenv.cfg").write_text("home = base-python")
    site = prefix / ("Lib/site-packages" if os.name == "nt" else "lib/python3.11/site-packages")
    info = site / "continuous_assurance-1.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Name: continuous-assurance\nVersion: 1\n")
    digest = base64.urlsafe_b64encode(hashlib.sha256(catalog.read_bytes()).digest()).decode().rstrip("=")
    with (info / "RECORD").open("w", newline="") as stream:
        csv.writer(stream).writerow([Path(os.path.relpath(catalog, site)).as_posix(), f"sha256={digest}", catalog.stat().st_size])
    return catalog


@pytest.mark.parametrize("host", ("codex", "claude"))
@pytest.mark.parametrize("fault", (None, "changed catalog", "ambiguous wheel"))
def test_refresh_verifies_new_owner_and_only_changes_old_runtime_record(installation, other_wheel, host, fault):
    selected = config.profile(host)
    setup.install(host)
    record = setup.registry_path().read_bytes()
    state = native.fixture_state(selected.root)
    state["markets"][MARKETPLACE] = str(other_wheel.parent.parent)
    native.save_state(selected.root, state)
    if fault == "changed catalog":
        other_wheel.write_bytes(b"changed after wheel installation")
    if fault == "ambiguous wheel":
        prefix = other_wheel.parents[len(CATALOG.parts) - 1]
        info, = prefix.glob("**/continuous_assurance-1.dist-info")
        info.with_name("continuous_assurance-2.dist-info").mkdir()
    contents = other_wheel.read_bytes()
    for operation in (setup.install, setup.checked_plugin):
        with pytest.raises(InstallationError, match="setup.source:"):
            operation(host)
    report = setup.refresh()
    if fault is None:
        assert report["forgotten"][0]["profile_root"] == str(selected.root) and not report["failures"]
        assert setup.registry(setup.registry_path()) == []
    else:
        assert "setup.source:" in report["failures"][0]["diagnostic"] and not report["forgotten"]
        assert setup.registry_path().read_bytes() == record
    assert native.fixture_state(selected.root) == state and other_wheel.read_bytes() == contents


@pytest.mark.parametrize("host", ("codex", "claude"))
def test_refresh_retires_pending_registration_only_after_confirming_absence(installation, monkeypatch, host):
    def denied(*args, **kwargs):
        raise InstallationError("registration denied")

    with monkeypatch.context() as patch:
        patch.setattr(config.PluginManager, "register", denied)
        with pytest.raises(InstallationError, match="registration denied"):
            setup.install(host)
    record = setup.registry_path().read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(config.PluginManager, "run", denied)
        assert "registration denied" in setup.refresh()["failures"][0]["diagnostic"]
        assert setup.registry_path().read_bytes() == record
    selected = config.profile(host)
    state = native.fixture_state(selected.root)
    state["installed"]["continuous-assurance@public"] = {"enabled": False}
    native.save_state(selected.root, state)
    report = setup.refresh()
    assert report["forgotten"][0]["profile_root"] == str(selected.root) and not report["failures"]
    assert setup.registry(setup.registry_path()) == [] and native.fixture_state(selected.root) == state


@pytest.mark.parametrize("entries", [[{}], [{"name": MARKETPLACE, "root": "/one"}, {"name": MARKETPLACE, "root": "/two"}],
                                    [{"name": MARKETPLACE, "root": "../relative"}]])
def test_refresh_retains_its_record_when_native_ownership_is_uncertain(installation, monkeypatch, entries):
    setup.install("codex")
    saved = setup.registry_path().read_bytes()
    monkeypatch.setattr(config.PluginManager, "run", lambda *args, **kwargs: {"marketplaces": entries})
    result = setup.refresh()
    assert result["failures"] and not result["forgotten"]
    assert setup.registry_path().read_bytes() == saved


def test_checkout_retry_completes_pending_setup_and_refreshes_another_profile(installation, monkeypatch, capsys):
    from tools import runtime_install

    codex = Path(setup.install("codex")["installed_path"])
    skill = codex / "skills/design-graph/SKILL.md"
    original = skill.read_bytes()
    skill.write_bytes(b"old cached skill")
    selected = config.profile("claude")
    state = native.fixture_state(selected.root)
    state["deny_install"] = True
    native.save_state(selected.root, state)
    with pytest.raises(InstallationError, match="installation denied"):
        setup.install("claude")
    state = native.fixture_state(selected.root)
    state["deny_install"] = False
    native.save_state(selected.root, state)

    def run_installed_cli(command):
        code = main(command[command.index("setup"):])
        output = capsys.readouterr()
        if code:
            raise InstallationError(output.err or output.out)
        return output.out

    monkeypatch.setenv("CA_ASSISTANT", "claude")
    monkeypatch.setenv("CA_PROFILE_ROOT", str(selected.root))
    monkeypatch.setattr(runtime_install, "run", run_installed_cli)
    assert Path(runtime_install.setup_plugin(installation)) == setup.checked_plugin("claude")
    assert skill.read_bytes() == original and setup.checked_plugin("codex") == codex


def test_empty_refresh_does_not_require_an_assistant(installation, monkeypatch):
    monkeypatch.setattr(config, "host_command", lambda name: pytest.fail(name))
    assert setup.refresh() == {"operation": "assistant.setup.refresh", "outcome": "ready",
                               "integrations": [], "forgotten": [], "failures": []}


@pytest.mark.parametrize("host", ("claude", "codex"))
def test_retry_after_native_install_succeeded_but_response_was_lost(installation, host, monkeypatch):
    native_install = config.PluginManager.install

    def lose_response(manager, *, updating):
        native_install(manager, updating=updating)
        raise InstallationError("lost response")

    with monkeypatch.context() as patch:
        patch.setattr(config.PluginManager, "install", lose_response)
        with pytest.raises(InstallationError, match="lost response"):
            setup.install(host)
    selected = config.profile(host)
    before = native.fixture_state(selected.root)["calls"]
    assert setup.install(host)["status"] == "enabled"
    assert setup.checked_plugin(host).is_dir()
    assert native.fixture_state(selected.root)["calls"] == before


@pytest.mark.parametrize("inventory,diagnostic", [
    ({}, "unrecognized plugin inventory"),
    ([{}], "no qualified ID"),
    ([{"id": PLUGIN_ID, "scope": "project"}], "setup.scope:"),
    ([{"id": PLUGIN_ID, "scope": "user"}], "Missing enablement"),
    ([{"id": PLUGIN_ID, "scope": "user", "enabled": True}] * 2, "Multiple installations"),
])
def test_malformed_or_ambiguous_native_state_stops_before_publication(installation, monkeypatch, inventory, diagnostic):
    monkeypatch.setattr(config.PluginManager, "run", lambda *args, **kwargs: inventory)
    with pytest.raises(InstallationError, match=diagnostic):
        setup.install("claude")
    assert not plugin_source(installation).exists()


def test_doctor_accepts_an_interpreter_alias_in_the_same_environment(installation, monkeypatch, tmp_path):
    scripts = tmp_path / "runtime/bin"
    scripts.mkdir(parents=True)
    python = scripts / "python"
    python.symlink_to(sys.executable)
    alias = scripts / "python3"
    alias.symlink_to(python)
    monkeypatch.setattr(setup, "selected_wheel", lambda: {"python": str(python), "release": software_release()})
    installed = setup.install("codex")
    monkeypatch.setattr(sys, "executable", str(alias))
    assert setup.checked_plugin("codex") == Path(installed["installed_path"])


def test_replaced_profile_does_not_prevent_other_native_refreshes(installation):
    setup.install("claude")
    setup.install("codex")
    selected = config.profile("claude")
    moved = selected.root.rename(selected.root.with_name("moved-profile"))
    selected.root.symlink_to(moved, target_is_directory=True)
    refresh = setup.refresh()
    assert [entry["assistant"] for entry in refresh["integrations"]] == ["codex"]
    failure, = refresh["failures"]
    assert failure["assistant"] == "claude" and "setup.path:" in failure["diagnostic"]

@pytest.mark.parametrize("host,relative", [
    ("claude", "@anthropic-ai/claude-code/bin/claude.exe"), ("codex", "@openai/codex/bin/codex.js"),
])
def test_windows_npm_entry_points_keep_native_arguments_out_of_the_batch_shell(tmp_path, monkeypatch, host, relative):
    prefix = tmp_path / "npm & tools"
    entry = prefix / "node_modules" / relative
    entry.parent.mkdir(parents=True)
    entry.write_text("package entry point")
    entry.chmod(0o755)
    monkeypatch.setattr(config, "executable_directories", lambda: [prefix])
    monkeypatch.setattr(config, "find_executable", lambda name: sys.executable if name == "node" else name)
    expected = [str(entry)] if host == "claude" else [sys.executable, str(entry)]
    assert config.windows_npm_command(host) == expected
