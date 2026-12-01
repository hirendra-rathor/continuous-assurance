"""Exercise setup, interrupted publication, Doctor and the saved Windows host profiles."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib


def ca(*args, env=None):
    result = subprocess.run(["ca", *args, "--format", "json"], env=env, capture_output=True, timeout=90)
    assert result.returncode == 0, (args, result.stdout, result.stderr)
    return json.loads(result.stdout)


def setup():
    codex = Path(os.environ["CODEX_HOME"])
    claude = Path(os.environ["CLAUDE_CONFIG_DIR"])
    for profile in (codex, claude):
        profile.mkdir(parents=True)
    settings = claude / ".claude.json"
    original = '{"example":"Préférences λ"}\n'.encode()
    settings.write_bytes(original)
    (codex / "config.toml").write_text('# User settings λ\n', encoding="utf-8")

    # Interrupt a real first install immediately after it publishes the settings.
    # The only injection is process death. Recovery uses the ordinary installed CLI.
    interrupt = """
import os, sys
from pathlib import Path
from continuous_assurance import setup_transaction
from continuous_assurance.cli import main
publish = setup_transaction.publish
def stop_after_settings(source, target, token, **options):
    publish(source, target, token, **options)
    if target == Path(sys.argv[1]):
        os._exit(78)
setup_transaction.publish = stop_after_settings
raise SystemExit(main(["setup", "--assistant", "claude"]))
"""
    exit_code = subprocess.run([sys.executable, "-I", "-c", interrupt, str(settings)], timeout=90).returncode
    assert exit_code == 78 and settings.read_bytes() != original
    journal = Path(sys.prefix, ".continuous-assurance", "setup-transaction")
    assert journal.is_dir()
    assert ca("setup", "--refresh")["outcome"] == "ready"
    assert settings.read_bytes() == original and not journal.exists()
    print("Interrupted first setup recovered the original Claude settings.", flush=True)

    for host in ("codex", "claude"):
        installed = ca("setup", "--assistant", host)
        assert installed["outcome"] == "ready" and len(installed["skills"]) == 4
        report = ca("modeler", "doctor", "--assistant", host)
        assert report["outcome"] == "pass" and Path(report["python"]) == Path(sys.executable)
        assert Path(report["opa"]).is_relative_to(Path(sys.prefix))
        print(host, "Doctor:", report["checks"], "OPA:", report["opa"], flush=True)
    assert json.loads(settings.read_bytes())["example"] == "Préférences λ"
    check_profile_repairs()


def check_profile_repairs():
    variables = ("CODEX_HOME", "CODEX_SKILLS_INSTALL_ROOT", "CLAUDE_CONFIG_DIR")
    with tempfile.TemporaryDirectory(prefix="repairs & profiles ") as directory:
        work = Path(directory)
        active = dict(os.environ, USERPROFILE=str(work / "home"))
        active.update({key: str(work / "other" / key) for key in variables})
        batch = work / "retry.cmd"
        for assistant, location in (("claude", "default"), ("claude", "explicit"), ("codex", "split")):
            original = active.copy()
            root = work / location
            skills = root / "skills"
            args = ["ca", "setup", "--assistant", assistant]
            if location == "default":
                original.pop("CLAUDE_CONFIG_DIR")
                root = Path(active["USERPROFILE"])
                config = root / ".claude.json"
                skills = root / ".claude" / "skills"
            elif location == "explicit":
                args.extend(["--profile-root", str(root)])
                config = root / ".claude.json"
            else:
                skills = work / "separate & packages" / "skills"
                original.update(CODEX_HOME=str(root), CODEX_SKILLS_INSTALL_ROOT=str(skills))
                config = root / "config.toml"
            config.parent.mkdir()
            config.write_text("{broken", encoding="utf-8")
            failed = subprocess.run(args, env=original, capture_output=True, timeout=90)
            assert failed.returncode == 2 and b"setup.config:" in failed.stderr, failed.stderr
            retry = os.fsdecode(failed.stderr).splitlines()[-1].strip()
            config.write_text("{}" if assistant == "claude" else "", encoding="utf-8")
            batch.write_text("@echo off\n" + retry + " --format json > repaired.json || exit /b 1\n"
                             + "".join("set " + key + "\n" for key in variables), encoding="utf-8")
            result = subprocess.run([os.environ["COMSPEC"], "/d", "/v:off", "/c", batch.name],
                                    cwd=work, env=active, capture_output=True, timeout=90)
            assert result.returncode == 0, (retry, result.stderr)
            assert set(os.fsdecode(result.stdout).splitlines()) == {f"{key}={active[key]}" for key in variables}
            report = json.loads((work / "repaired.json").read_bytes())
            assert Path(report["config_file"]) == config and Path(report["skills_root"]) == skills, report
            assert (skills / "design-graph/SKILL.md").is_file()
            print("Command Prompt repaired the", location, assistant, "profile and preserved the calling environment.", flush=True)
    # Refresh with the same home so it can recognize and forget the deleted test profiles.
    assert len(ca("setup", "--refresh", env=active)["forgotten"]) == 3


def registered_launcher(host):
    if host == "codex":
        with Path(os.environ["CODEX_HOME"], "config.toml").open("rb") as stream:
            return tomllib.load(stream)["mcp_servers"]["continuous-assurance"]
    return json.loads(Path(os.environ["CLAUDE_CONFIG_DIR"], ".claude.json").read_bytes())["mcpServers"]["continuous-assurance"]


if __name__ == "__main__":
    setup()
