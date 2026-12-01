"""Exercise setup, interrupted publication, Doctor and the saved Windows host profiles."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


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

    # Stop after the first native side effect. Explicit setup resumes from the
    # assistant's inventory even when the toolkit never received the response.
    interrupt = """
import os
from continuous_assurance.assistant_config import PluginManager
from continuous_assurance.cli import main
register = PluginManager.register
def stop_after_registration(self, market):
    register(self, market)
    os._exit(78)
PluginManager.register = stop_after_registration
raise SystemExit(main(["setup", "--assistant", "claude"]))
"""
    assert subprocess.run([sys.executable, "-I", "-c", interrupt], timeout=120).returncode == 78
    incomplete = subprocess.run(["ca", "setup", "--refresh", "--format", "json"], capture_output=True, timeout=120)
    assert incomplete.returncode == 2 and "setup.pending:" in json.loads(incomplete.stdout)["failures"][0]["diagnostic"]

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
    variables = ("CODEX_HOME", "CLAUDE_CONFIG_DIR")
    with tempfile.TemporaryDirectory(prefix="repairs & profiles ") as directory:
        work = Path(directory)
        active = dict(os.environ, USERPROFILE=str(work / "home"))
        active.update({key: str(work / "other" / key) for key in variables})
        batch = work / "retry.cmd"
        for assistant, location in (("claude", "default"), ("claude", "explicit"), ("codex", "explicit")):
            args = [sys.executable, "-I", "-m", "continuous_assurance", "setup", "--assistant", assistant]
            root = work / (assistant + " & profile")
            if location == "default":
                args.append("--default-profile")
                root = Path(active["USERPROFILE"]) / ".claude"
            else:
                args.extend(["--profile-root", str(root)])
            failed = subprocess.run(args, env={**active, "PATH": str(work)}, capture_output=True, timeout=90)
            assert failed.returncode == 2 and b"setup.host:" in failed.stderr, failed.stderr
            retry = os.fsdecode(failed.stderr).splitlines()[-1].strip()
            batch.write_text("@echo off\n" + retry + " --format json > repaired.json || exit /b 1\n"
                             + "".join("set " + key + "\n" for key in variables), encoding="utf-8")
            result = subprocess.run([os.environ["COMSPEC"], "/d", "/v:off", "/c", batch.name],
                                    cwd=work, env=active, capture_output=True, timeout=120)
            assert result.returncode == 0, (retry, result.stderr)
            assert set(os.fsdecode(result.stdout).splitlines()) == {f"{key}={active[key]}" for key in variables}
            report = json.loads((work / "repaired.json").read_bytes())
            assert Path(report["profile_root"]) == root and report["status"] == "enabled", report
            assert (Path(report["installed_path"]) / "skills/design-graph/SKILL.md").is_file()
    assert len(ca("setup", "--refresh", env=active)["forgotten"]) == 3


def registered_launcher(host):
    report = ca("modeler", "doctor", "--assistant", host)
    return json.loads(Path(report["mcp"]["config_file"]).read_bytes())["mcpServers"]["continuous-assurance"]


if __name__ == "__main__":
    setup()
