"""Assistant setup integration uses real bundles, profiles, and filesystem transactions.

Only installed-wheel identity and the runtime registry location are substituted;
all destinations are disposable, including host configuration and ownership state.
"""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest
import tomlkit

from continuous_assurance import assistant_config as config, assistant_setup as setup
from continuous_assurance._tools.runtime_checks import InstallationError
from continuous_assurance._tools.skill_packages import SKILLS, OWNER
from continuous_assurance.repository_files import software_release
from continuous_assurance.runtime_resources import runtime_root


@pytest.fixture
def installation(tmp_path, monkeypatch):
    state = tmp_path / "runtime/integrations.json"
    wheel = {"python": str(Path(sys.executable).absolute()), "release": software_release()}
    monkeypatch.setattr(setup, "selected_wheel", lambda: wheel)
    monkeypatch.setattr(setup, "registry_path", lambda: state)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.delenv("CODEX_SKILLS_INSTALL_ROOT", raising=False)
    return state, wheel


def profile_bytes(selected):
    paths = [selected.config, selected.state, *selected.skills.rglob("*")]
    return {str(p): p.read_bytes() for p in paths if p.is_file() and p.suffix != ".lock"}


@pytest.mark.parametrize("assistant", ["codex", "claude"])
def test_setup_installs_four_skills_and_one_generic_server(installation, assistant):
    state, wheel = installation
    selected = config.profile(assistant)
    selected.config.parent.mkdir(parents=True)
    if assistant == "codex":
        selected.config.write_text('# Keep this comment\nmodel = "chosen-model"\n[mcp_servers.unrelated]\ncommand = "other"\n')
    else:
        selected.config.write_text('{"theme":"dark","mcpServers":{"unrelated":{"command":"other"}}}')
    unrelated = selected.skills / "unrelated/SKILL.md"
    unrelated.parent.mkdir(parents=True)
    unrelated.write_text("User skill")
    previous_names = ("ca-design-graph", "ca-design-proposal", "ca-explore-design", "ca-trace-modeling")
    for name in previous_names:
        previous = selected.skills / name
        previous.mkdir()
        (previous / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Previous installation\n---\n")
        (previous / OWNER).write_text(f"{name}:v1\n")
    initial = setup.install(assistant)
    assert initial["outcome"] == "ready" and initial["changed"]
    document, key, server = config.configured(selected)
    assert server == config.registration(assistant, wheel["python"])
    assert document[key]["unrelated"]["command"] == "other"
    assert document.get("model", document.get("theme")) in ("chosen-model", "dark")
    if assistant == "codex":
        assert "# Keep this comment" in selected.config.read_text()
    assert unrelated.read_text() == "User skill"
    assert all(not (selected.skills / name).exists() for name in previous_names)
    for name in SKILLS:
        package = selected.skills / name
        assert (package / OWNER).is_file()
        assert json.loads((package / "runtime.json").read_text())["python"] == wheel["python"]
    for name in ("explore-design", "design-proposal"):
        package = selected.skills / name
        source = runtime_root() / "plugins/continuous-assurance-mcp/skills" / name
        for relative in ("SKILL.md", "agents/openai.yaml", "references/using-source-evidence.md"):
            assert (package / relative).read_bytes() == (source / relative).read_bytes()
    assert json.loads(state.read_text())["integrations"] == [selected.record()]
    assert setup.check(assistant)["server"] == config.SERVER_NAME
    before = profile_bytes(selected)
    assert not setup.install(assistant)["changed"]
    assert profile_bytes(selected) == before
    assert not selected.transaction.exists()


def test_owned_server_options_survive_refresh_and_changed_launcher_is_refused(installation):
    setup.install("codex")
    selected = config.profile("codex")
    document = tomlkit.parse(selected.config.read_text())
    document["mcp_servers"][config.SERVER_NAME]["tool_timeout_sec"] = 90
    selected.config.write_text(tomlkit.dumps(document))
    setup.refresh()
    assert config.configured(selected)[2]["tool_timeout_sec"] == 90
    document["mcp_servers"][config.SERVER_NAME]["command"] = "/another/runtime/python"
    selected.config.write_text(tomlkit.dumps(document))
    before = profile_bytes(selected)
    with pytest.raises(InstallationError, match="setup.ownership"):
        setup.install("codex")
    assert profile_bytes(selected) == before


@pytest.mark.parametrize("formatting", [{"separators": (",", ":")}, {"indent": 4, "sort_keys": True}])
def test_refresh_preserves_equivalent_claude_config_bytes(installation, formatting):
    setup.install("claude")
    selected = config.profile("claude")
    document = json.loads(selected.config.read_text())
    document["theme"] = "dark"
    document["mcpServers"][config.SERVER_NAME]["env"] = {"USER_OPTION": "kept"}
    original = json.dumps(document, **formatting).encode()
    selected.config.write_bytes(original)
    result = setup.refresh()
    assert result["outcome"] == "ready"
    assert not result["integrations"][0]["changed"]
    assert selected.config.read_bytes() == original


@pytest.mark.parametrize("assistant", ["codex", "claude"])
@pytest.mark.parametrize("existing", [False, True])
def test_setup_preserves_config_changed_after_parsing(installation, monkeypatch, assistant, existing):
    state, _ = installation
    selected = config.profile(assistant)
    selected.config.parent.mkdir(parents=True)
    original = '# original\n' if assistant == "codex" else '{"original": true}'
    concurrent = 'theme = "new"\n' if assistant == "codex" else '{"theme": "new"}'
    if existing:
        selected.config.write_text(original)
    prepare = setup._prepared_source

    def edit_during_preparation(*args, **kwargs):
        selected.config.write_text(concurrent)
        return prepare(*args, **kwargs)

    monkeypatch.setattr(setup, "_prepared_source", edit_during_preparation)
    with pytest.raises(InstallationError, match="setup.concurrent-edit"):
        setup.install(assistant)
    assert selected.config.read_text() == concurrent
    assert not selected.state.exists() and not state.exists()
    assert not selected.transaction.exists()
    assert not any((selected.skills / name).exists() for name in SKILLS)


@pytest.mark.parametrize("fault", ["unknown-server", "unowned-skill", "malformed-config", "duplicate-json", "config-link"])
def test_setup_refuses_conflicts_before_changing_bundle(installation, tmp_path, fault):
    assistant = "claude" if fault == "duplicate-json" else "codex"
    selected = config.profile(assistant)
    selected.config.parent.mkdir(parents=True)
    selected.config.write_text("{}" if assistant == "claude" else "# user settings\n")
    keep = selected.skills / "design-graph/SKILL.md"
    if fault == "unowned-skill":
        keep.parent.mkdir(parents=True)
        keep.write_text("User owned")
    elif fault == "unknown-server":
        selected.config.write_text('[mcp_servers.continuous-assurance]\ncommand = "mine"\n')
    elif fault == "malformed-config":
        selected.config.write_text("[malformed")
    elif fault == "duplicate-json":
        selected.config.write_text('{"mcpServers":{},"mcpServers":{}}')
    else:
        target = tmp_path / "linked-config"
        selected.config.rename(target)
        selected.config.symlink_to(target)
    before = selected.config.read_bytes()
    with pytest.raises(ValueError):
        setup.install(assistant)
    assert selected.config.read_bytes() == before
    assert not selected.state.exists()
    if fault == "unowned-skill":
        assert keep.read_text() == "User owned"
    else:
        assert not keep.exists()


def test_refresh_remembers_both_profiles_and_will_not_rebind_a_moved_runtime(installation, tmp_path):
    state, wheel = installation
    for assistant in ("codex", "claude"):
        setup.install(assistant)
    result = setup.refresh()
    assert {item["assistant"] for item in result["integrations"]} == {"codex", "claude"}
    selected = config.profile("codex")
    wheel["python"] = str(tmp_path / "different-runtime/bin/python")
    before = profile_bytes(selected)
    result = setup.refresh()
    assert len(result["forgotten"]) == 2 and not result["failures"]
    assert json.loads(state.read_text())["integrations"] == []
    assert profile_bytes(selected) == before
    setup.install("codex")  # An explicit setup may select the new runtime.
    assert config.configured(selected)[2]["command"] == wheel["python"]
    assert len(json.loads(state.read_text())["integrations"]) == 1


@pytest.mark.parametrize("stale", ["deleted", "missing-receipt", "rebound"])
def test_stale_profile_is_forgotten_without_blocking_another_profile(installation, stale):
    state, _ = installation
    for assistant in ("codex", "claude"):
        setup.install(assistant)
    selected, healthy = config.profile("codex"), config.profile("claude")
    if stale == "deleted":
        shutil.rmtree(selected.root)
    elif stale == "missing-receipt":
        selected.state.unlink()
    else:
        owner = json.loads(selected.state.read_text())
        owner["registration"]["command"] = "/another/runtime/bin/python"
        selected.state.write_text(json.dumps(owner))
    before = profile_bytes(selected)
    result = setup.refresh()
    assert result["outcome"] == "ready" and not result["failures"]
    assert [item["assistant"] for item in result["integrations"]] == ["claude"]
    assert [item["assistant"] for item in result["forgotten"]] == ["codex"]
    assert json.loads(state.read_text())["integrations"] == [healthy.record()]
    assert profile_bytes(selected) == before
    if stale == "deleted":
        assert not selected.root.exists()
    assert setup.refresh()["forgotten"] == []


def test_refresh_reports_each_conflict_and_refreshes_remaining_profiles(installation, capsys):
    from continuous_assurance.cli import setup as setup_cli
    state, _ = installation
    for assistant in ("codex", "claude"):
        setup.install(assistant)
    selected = config.profile("codex")
    selected.config.write_text("[malformed")
    assert setup_cli.main(["--refresh"]) == 2
    output = capsys.readouterr()
    assert "Claude Code" in output.out and "CURRENT" in output.out
    assert "Could not update Codex setup" in output.err
    assert str(selected.config) in output.err
    assert output.err.splitlines()[-1].strip() == setup.repair_command(selected)
    assert len(json.loads(state.read_text())["integrations"]) == 2


@pytest.mark.parametrize("assistant,location", [("claude", "default"), ("claude", "explicit"),
                                                ("codex", "explicit"), ("codex", "split")])
def test_profile_repair_selects_original_destinations_with_another_profile_active(
        installation, monkeypatch, tmp_path, capsys, assistant, location):
    from continuous_assurance.cli import setup as setup_cli
    from continuous_assurance import shell_commands
    from types import SimpleNamespace

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    root = tmp_path / "recorded & profile"
    skills = tmp_path / "separate & packages" / "skills"
    if location == "default":
        monkeypatch.delenv("CLAUDE_CONFIG_DIR")
        expected_args = ["--default-profile"]
    else:
        monkeypatch.setenv("CLAUDE_CONFIG_DIR" if assistant == "claude" else "CODEX_HOME", str(root))
        expected_args = ["--profile-root", str(root)]
    if location == "split":
        monkeypatch.setenv("CODEX_SKILLS_INSTALL_ROOT", str(skills))
        expected_args.extend(["--skills-root", str(skills)])
    selected = config.profile(assistant)
    for key in ("CODEX_HOME", "CODEX_SKILLS_INSTALL_ROOT", "CLAUDE_CONFIG_DIR"):
        monkeypatch.setenv(key, str(tmp_path / "other" / key))
    arguments = ["--assistant", assistant, *expected_args]
    python = str(Path(sys.executable).absolute())
    monkeypatch.setattr(shell_commands, "os", SimpleNamespace(name="nt"))
    assert setup.repair_command(selected) == subprocess.list2cmdline(
        [python, "-I", "-m", "continuous_assurance", "setup", *arguments])
    assert setup_cli.main([*arguments, "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert {key: report[key] for key in selected.record()} == selected.record()
    assert selected.config.is_file() and (selected.skills / "design-graph" / "SKILL.md").is_file()
    assert not (tmp_path / "other").exists()


def test_explicit_default_codex_profile_ignores_both_host_overrides(installation, monkeypatch, tmp_path, capsys):
    from continuous_assurance.cli import setup as setup_cli

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("CODEX_SKILLS_INSTALL_ROOT", str(tmp_path / "other" / "skills"))
    assert setup_cli.main(["--assistant", "codex", "--default-profile", "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert Path(report["config_file"]) == tmp_path / ".codex" / "config.toml"
    assert Path(report["skills_root"]) == tmp_path / ".codex" / "skills"


def test_damaged_registry_blocks_setup_without_partial_installation(installation):
    state, _ = installation
    state.parent.mkdir(parents=True)
    state.write_text('{"version":1,"integrations":[null]}')
    with pytest.raises(InstallationError, match="setup.state"):
        setup.install("codex")
    assert not config.profile("codex").config.exists()


def test_explicit_profiles_own_separate_receipts_in_one_directory(installation, tmp_path):
    root = tmp_path / "shared-profile"
    for assistant in ("codex", "claude"):
        setup.install(assistant, profile_root=root)
    assert len(set(config.profile(assistant, root).state for assistant in ("codex", "claude"))) == 2
    assert len(setup.refresh()["integrations"]) == 2


def test_refresh_help_is_public_and_empty_setup_is_clear(installation, capsys):
    from continuous_assurance.cli import setup as setup_cli
    with pytest.raises(SystemExit) as result:
        setup_cli.main(["--help"])
    assert result.value.code == 0
    assert "Update assistants configured" in capsys.readouterr().out
    assert setup_cli.main(["--refresh"]) == 0
    output = capsys.readouterr()
    assert "No coding assistants are configured for this installation." in output.out
    assert "ca setup --assistant codex" in output.out
    assert not output.err


@pytest.mark.parametrize("assistant", ["codex", "claude"])
@pytest.mark.parametrize("damage", ["none", "skill", "mcp"])
def test_refresh_reports_actual_changes_and_only_then_requests_restart(installation, capsys, assistant, damage):
    from continuous_assurance.cli import setup as setup_cli
    setup.install(assistant)
    selected = config.profile(assistant)
    if damage == "skill":
        (selected.skills / "design-graph/runtime.json").write_text("{}")
    elif damage == "mcp":
        selected.config.unlink()
    assert setup_cli.main(["--refresh"]) == 0
    output = capsys.readouterr()
    assert not output.err
    assert ("REFRESHED" in output.out) == (damage != "none")
    assert ("CURRENT" in output.out) == (damage == "none")
    assert ("Start a new session" in output.out) == (damage != "none")
    assert setup.check(assistant)["server"] == config.SERVER_NAME


def test_profile_journal_cannot_restore_installation_registry(installation):
    state, _ = installation
    setup.install("claude")
    selected = config.profile("claude")
    before = state.read_bytes()
    selected.transaction.mkdir()
    (selected.transaction / "owner").write_text("continuous-assurance-setup:v1\n")
    (selected.transaction / "journal.json").write_text('{"version":1,"phase":"prepared","entries":[]}')
    result = setup.refresh()
    assert result["outcome"] == "incomplete"
    assert "Profile-local journal" in result["failures"][0]["diagnostic"]
    assert state.read_bytes() == before
    assert selected.transaction.exists()


@pytest.mark.parametrize("assistant", ["codex", "claude"])
def test_registry_cannot_name_an_arbitrary_config_destination(installation, tmp_path, assistant):
    state, _ = installation
    selected = config.profile(assistant)
    entry = selected.record() | {"config_file": str(tmp_path / "victim")}
    state.parent.mkdir(parents=True)
    state.write_bytes(setup.encoded({"version": 1, "integrations": [entry]}))
    with pytest.raises(InstallationError, match="setup.state"):
        setup.refresh()
    assert not (tmp_path / "victim").exists()


@pytest.mark.parametrize("published", ["config", "registry"])
@pytest.mark.parametrize("mask", [0o022, 0o002])
def test_interrupted_first_setup_recovers_before_registry_discovery(installation, tmp_path, published, mask):
    state, _ = installation
    selected = config.profile("claude")
    script = '''
import os, sys
from pathlib import Path
from continuous_assurance import assistant_setup as setup, setup_transaction as transaction
setup.registry_path = lambda: Path(sys.argv[1])
setup.selected_wheel = lambda: {"python": sys.executable, "release": "test"}
publish = transaction.publish
target = Path(sys.argv[1]) if sys.argv[3] == "registry" else Path(sys.argv[2])
def interrupt(source, destination, token, **options):
    publish(source, destination, token, **options)
    if destination == target:
        os._exit(78)
transaction.publish = interrupt
os.umask(int(sys.argv[4]))
setup.install("claude")
'''
    result = subprocess.run([sys.executable, "-c", script, str(state), str(selected.config), published, str(mask)], timeout=60)
    assert result.returncode == 78 and selected.config.exists()
    if os.name != "nt":
        assert (state.parent / "pending-profile.json").stat().st_mode & 0o777 == 0o600
        transaction = state.parent / "setup-transaction"
        assert transaction.stat().st_mode & 0o777 == 0o700
        for name in ("owner", "journal.json"):
            assert (transaction / name).stat().st_mode & 0o777 == 0o600
    assert setup.refresh()["outcome"] == "ready"
    assert not selected.config.exists() and not selected.state.exists() and not state.exists()
    assert not any((selected.skills / name).exists() for name in SKILLS)
    assert not (state.parent / "pending-profile.json").exists()
    setup.install("claude")
    assert setup.check("claude")["server"] == config.SERVER_NAME


@pytest.mark.parametrize("assistant", ["codex", "claude"])
def test_setup_and_refresh_under_group_writable_umask(installation, assistant):
    state, _ = installation
    script = """
import os, sys
from pathlib import Path
from continuous_assurance import assistant_setup as setup
setup.registry_path = lambda: Path(sys.argv[1])
setup.selected_wheel = lambda: {"python": sys.executable, "release": "test"}
os.umask(0o002)
assert setup.install(sys.argv[2])["outcome"] == "ready"
assert setup.refresh()["outcome"] == "ready"
assert not (Path(sys.argv[1]).parent / "pending-profile.json").exists()
assert not (Path(sys.argv[1]).parent / "setup-transaction").exists()
"""
    result = subprocess.run([sys.executable, "-c", script, str(state), assistant], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert setup.check(assistant)["server"] == config.SERVER_NAME


@pytest.mark.parametrize("assistant", ["codex", "claude"])
def test_cli_setup_defaults_to_actionable_text_with_explicit_json(installation, capsys, assistant):
    from continuous_assurance.cli import setup as setup_cli
    assert setup_cli.main(["--assistant", assistant]) == 0
    output = capsys.readouterr()
    assert "Setup complete" in output.out and "4 Design Graph skills" in output.out
    assert "Continuous Assurance MCP server" in " ".join(output.out.split())
    assert '"Create a Design Graph for this project."' in output.out
    assert "Python:" not in output.out and not output.err
    assert setup_cli.main(["--assistant", assistant, "--format", "json"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["outcome"] == "ready" and not output.err
    assert setup_cli.main(["--assistant", assistant, "--verbose"]) == 0
    assert str(config.profile(assistant).config) in capsys.readouterr().out


@pytest.mark.parametrize("assistant", ["codex", "claude"])
def test_config_error_names_actual_file_and_copyable_profile_retry(installation, tmp_path, capsys, assistant):
    from continuous_assurance.cli import setup as setup_cli
    root = tmp_path / "user's test profile"
    selected = config.profile(assistant, root)
    root.mkdir()
    selected.config.write_text("[broken" if assistant == "codex" else "{broken")
    assert setup_cli.main(["--assistant", assistant, "--profile-root", str(root)]) == 2
    output = capsys.readouterr()
    assert "setup.config:" in output.err and str(selected.config) in output.err
    assert output.err.splitlines()[-1].strip() == setup.repair_command(selected)
    assert selected.config.read_text() in ("[broken", "{broken")


def test_refresh_json_reports_partial_success_without_prose(installation, capsys):
    from continuous_assurance.cli import setup as setup_cli
    for assistant in ("codex", "claude"):
        setup.install(assistant)
    config.profile("codex").config.write_text("[broken")
    assert setup_cli.main(["--refresh", "--format", "json"]) == 2
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert report["outcome"] == "incomplete"
    assert report["failures"][0]["assistant"] == "codex"
    assert report["integrations"][0]["assistant"] == "claude"
    assert not output.err


def test_unreadable_refresh_registry_gives_same_runtime_retry(installation, capsys):
    from continuous_assurance.cli import setup as setup_cli
    state, _ = installation
    state.parent.mkdir(parents=True)
    state.write_text("{broken")
    assert setup_cli.main(["--refresh"]) == 2
    output = capsys.readouterr()
    command = next(line.strip() for line in output.err.splitlines() if line.startswith("  "))
    assert shlex.split(command) == [sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"]
