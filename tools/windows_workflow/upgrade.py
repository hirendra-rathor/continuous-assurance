"""Replace a controlled predecessor with the actual wheel through the activated ca.exe."""

import base64
import csv
import hashlib
import io
import json
import os
from importlib import metadata
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

import win32con
import win32file


def make_predecessor(candidate, directory, version):
    """Change only distribution identity in a test-only predecessor."""
    previous = "0.0.0.dev0"
    prefix = f"continuous_assurance-{version}.dist-info/"
    info = f"continuous_assurance-{previous}.dist-info/"
    wheel = directory / candidate.name.replace(f"-{version}-", f"-{previous}-")
    records = io.StringIO(newline="")
    writer = csv.writer(records)
    with ZipFile(candidate) as source, ZipFile(wheel, "w", compression=ZIP_DEFLATED) as target:
        for name in source.namelist():
            if name == prefix + "RECORD":
                continue
            data = source.read(name)
            if name == prefix + "METADATA":
                old = f"\nVersion: {version}\n".encode()
                assert data.count(old) == 1
                data = data.replace(old, f"\nVersion: {previous}\n".encode())
            if name.startswith(prefix):
                name = info + name[len(prefix):]
            elif name.startswith(f"continuous_assurance-{version}.data/"):
                name = name.replace(f"-{version}.data/", f"-{previous}.data/", 1)
            target.writestr(name, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            writer.writerow((name, "sha256=" + digest, len(data)))
        writer.writerow((info + "RECORD", "", ""))
        target.writestr(info + "RECORD", records.getvalue().encode())
    return wheel, previous


def command(args, *, code=0, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=180)
    assert result.returncode == code, (args, result.stdout, result.stderr)
    return result


def run_printed_commands(message, *expected):
    lines = [line.strip() for line in message.splitlines() if line.startswith("  & ")]
    assert len(lines) == len(expected), message
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    for line, fragment in zip(lines, expected, strict=True):
        assert fragment in line, message
        command([str(powershell), "-NoProfile", "-NonInteractive", "-Command", line + "; exit $LASTEXITCODE"])


def check_development_upgrade(candidate):
    """Let real pip clone a benign Git origin and dispatch Git's helpers from a private cwd."""
    from continuous_assurance.cli.upgrade import git_source
    from continuous_assurance.process_executable import git_executable

    source_url = git_source() + ".git"
    checkout = Path.cwd() / "development origin"
    checkout.mkdir()
    shutil.copy2(candidate, checkout / candidate.name)
    (checkout / "pyproject.toml").write_text(
        '[build-system]\nrequires=[]\nbuild-backend="backend"\nbackend-path=["."]\n', encoding="utf-8")
    (checkout / "backend.py").write_text(
        'from pathlib import Path\nimport shutil\ndef build_wheel(wheel_directory, config_settings=None, metadata_directory=None):\n'
        '    wheel, = Path(".").glob("*.whl")\n    shutil.copy2(wheel, wheel_directory)\n    return wheel.name\n',
        encoding="utf-8")
    git = git_executable()
    command([git, "-C", str(checkout), "init", "-b", "main"])
    command([git, "-C", str(checkout), "add", "."])
    command([git, "-C", str(checkout), "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
             "commit", "-m", "Prepare verified wheel fixture"])
    commit = command([git, "-C", str(checkout), "rev-parse", "HEAD"]).stdout.strip()
    os.environ.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.{checkout.as_uri()}.insteadOf",
                      GIT_CONFIG_VALUE_0=source_url)
    launcher = str(Path(sys.executable).with_name("ca.exe"))
    result = command([launcher, "upgrade", "--dev"], cwd=checkout)
    assert "Git commit: " + commit in result.stdout, result.stdout
    result = command([launcher, "upgrade"], cwd=checkout)
    assert "Git commit: " + commit in result.stdout, result.stdout
    print("The installed ca upgraded its Git origin with pip from a source directory containing spaces.")


def main():
    from continuous_assurance.cli.upgrade import powershell_command
    from continuous_assurance.private_workspace import private_directory

    with private_directory(prefix="ca-quoting-") as private:
        quoted = private / "D'Angelo \u2018\u2019\u201a\u201b tools"
        quoted.mkdir()
        script = quoted / "capture.py"
        output = quoted / "arguments.json"
        script.write_text("import json,sys; from pathlib import Path; Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:]))", encoding="utf-8")
        argument = "literal $value ' \u2018 \u2019 \u201a \u201b"
        run_printed_commands("  " + powershell_command([sys.executable, "-I", script, output, argument]), "capture.py")
        assert json.loads(output.read_text()) == [argument]
        print("PowerShell preserved paths and arguments containing all five single-quote characters.", flush=True)

    candidate, = (Path(__file__).resolve().parents[2] / "dist").glob("*.whl")
    version = metadata.version("continuous-assurance")
    # The original wheel was installed by path. Automatic source selection must
    # refuse it, before the separate two-version index exercise starts.
    refusal = command(["ca", "upgrade"], code=2)
    assert "Cannot upgrade this installation automatically" in refusal.stderr
    project = Path.cwd() / "offline index" / "continuous-assurance"
    project.mkdir(parents=True)
    index = project.parent.as_uri() + "/"
    originals = json.loads(os.environ["BUILDER_ORIGINALS"])
    assert originals["wheels"]["Windows-x86_64"]["sha256"] == hashlib.sha256(candidate.read_bytes()).hexdigest()
    predecessor, previous = make_predecessor(candidate, project, version)
    (project / "index.html").write_text(
        f'<a href="{predecessor.as_uri()}">{predecessor.name}</a>\n'
        f'<a href="{candidate.as_uri()}">{candidate.name}</a>\n', encoding="utf-8")
    # Dependencies are already installed from the verified runtime lock.
    # The two-version index supplies only the project. Exercise real site configuration.
    for key in list(os.environ):
        if key.startswith("PIP_"):
            del os.environ[key]
    os.environ["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    config = Path(sys.prefix) / "pip.ini"
    with config.open("x", encoding="utf-8") as stream:
        stream.write(f"[global]\nindex-url = {index}\n")
    pip = [sys.executable, "-I", "-m", "pip", "install", "--no-deps"]

    def install_previous():
        command([*pip, "--force-reinstall", f"continuous-assurance=={previous}"])
        refreshed = json.loads(command(["ca", "setup", "--refresh", "--format", "json"]).stdout)
        assert {entry["assistant"] for entry in refreshed["integrations"]} == {"claude", "codex"}
        for entry in refreshed["integrations"]:
            binding = Path(entry["installed_path"]) / "skills/design-graph/runtime.json"
            assert json.loads(binding.read_bytes())["software_release"] == previous

    def check_updated():
        assert command(["ca", "--version"]).stdout.strip() == version
        bundled_opa = metadata.distribution("continuous-assurance").locate_file("continuous_assurance/_bin/opa.exe")
        for host in ("codex", "claude"):
            result = command(["ca", "modeler", "doctor", "--assistant", host, "--format", "json"])
            report = json.loads(result.stdout)
            assert report["outcome"] == "pass" and Path(report["opa"]) == bundled_opa, report
            assert json.loads((Path(report["skill_directory"]) / "design-graph/runtime.json").read_bytes())["software_release"] == version
        command([sys.executable, "-m", "pip", "check"])

    install_previous()
    os.environ["PIP_INDEX_URL"] = (project.parent / "unavailable").as_uri() + "/"
    for arguments in (["--check"], []):
        failure = command(["ca", "upgrade", *arguments], code=2)
        assert "The package was not changed" in failure.stderr and "up to date" not in failure.stdout
    del os.environ["PIP_INDEX_URL"]
    preview = command(["ca", "upgrade", "--check", "--version", version])
    assert f"Would install continuous-assurance {version}" in preview.stdout, preview.stdout
    assert command(["ca", "--version"]).stdout.strip() == previous
    assert "REFRESHED" not in preview.stdout and "CURRENT" not in preview.stdout
    result = command(["ca", "upgrade", "--version", version])
    assert "Updated package:" in result.stdout and result.stdout.count("REFRESHED") == 2, result.stdout
    check_updated()
    print("Activated ca upgraded", previous, "to", version, "and refreshed both configured hosts.", flush=True)

    install_previous()
    held = Path(sys.executable).with_name("agent-tools.exe")
    handle = win32file.CreateFile(str(held), win32con.GENERIC_READ, win32con.FILE_SHARE_READ, None,
                                  win32con.OPEN_EXISTING, 0, None)
    try:
        failed = command(["ca", "upgrade", "--version", version], code=2)
    finally:
        handle.Close()
    assert "Package installation may be incomplete" in failed.stderr and "Close assistant sessions" in failed.stderr, failed.stderr
    assert held.name in failed.stderr and ("WinError 32" in failed.stderr or "WinError 5" in failed.stderr), failed.stderr
    run_printed_commands(failed.stderr, "--force-reinstall", f"continuous-assurance=={version}", "--refresh")
    check_updated()
    print("Locked", held.name, "during replacement. The printed PowerShell repair restored both profiles.", flush=True)
    check_development_upgrade(candidate)
    # Restore the original local-wheel installation for the model lifecycle.
    command([*pip, "--force-reinstall", str(candidate)])
    command(["ca", "setup", "--refresh"])
    config.unlink()


if __name__ == "__main__":
    main()
