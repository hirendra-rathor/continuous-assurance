"""Exercise native setup, publication and refresh with real wheel assets and temporary profiles.

Only wheel identity, its installation directory and the external plugin executables
are substituted. The real host qualification checks plugin discovery and live stdio.
"""

import json
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
import sys

import pytest

from continuous_assurance import assistant_config as config, assistant_setup as setup, process_executable
from continuous_assurance._tools.runtime_checks import InstallationError
from continuous_assurance.cli import main
from continuous_assurance.repository_files import software_release
from continuous_assurance.skill_distribution import PLUGIN, bundle_digest
from continuous_assurance.toolkit_marketplace import MARKETPLACE, PLUGIN_ID, plugin_source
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
    with pytest.raises(InstallationError, match="setup.edition:.*Uninstall"):
        setup.install(host)
    with pytest.raises(InstallationError, match="setup.edition:"):
        setup.checked_plugin(host)
    assert not native.fixture_state(selected.root)["calls"] and not plugin_source(installation).exists()
    state["installed"].clear()
    native.save_state(selected.root, state)
    assert setup.install(host)["status"] == "enabled"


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
