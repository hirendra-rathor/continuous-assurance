"""Replace a controlled predecessor with the actual wheel through the activated ca.exe."""

import base64
import csv
import hashlib
import io
import json
import os
from importlib import metadata
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tomllib
from zipfile import ZipFile, ZIP_DEFLATED

import win32con
import win32file


def make_predecessor(candidate, directory, version, index, channel):
    """Change only distribution identity and index selection in a test-only predecessor."""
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
            if name in ("continuous_assurance/cli/upgrade.py", "continuous_assurance/managed_release.py"):
                old = b'PYPI_INDEX = "https://pypi.org/simple/"'
                assert data.count(old) == 1
                data = data.replace(old, f"PYPI_INDEX = {index!r}".encode())
            if name == "continuous_assurance/managed_release.py":
                old = b'CHANNEL = f"https://raw.githubusercontent.com/{REPOSITORY}/refs/heads/main/distribution/releases"'
                assert data.count(old) == 1
                data = data.replace(old, f"CHANNEL = {channel!r}".encode())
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


def run_printed_command(message, mode):
    lines = [line.strip() for line in message.splitlines() if line.startswith("  & ")]
    assert len(lines) == 1 and mode in lines[0], message
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command([str(powershell), "-NoProfile", "-NonInteractive", "-Command", lines[0] + "; exit $LASTEXITCODE"])


def release_fixture(root, candidate, version, index_root):
    """Use the actual Actions builder identities and the branch's PEP 751 runtime lock."""
    from continuous_assurance import managed_release

    channel = index_root.parent / "release records"
    channel.mkdir()
    temp = Path(os.environ["RUNNER_TEMP"])
    packages = index_root / "wheels"
    command([sys.executable, "-I", "-m", "pip", "--isolated", "download", "--no-deps", "--require-hashes",
             "--only-binary=:all:", "--dest", str(packages), "-r", str(temp / "runtime.txt")])
    for wheel in packages.glob("*.whl"):
        name = wheel.name.split("-")[0].replace("_", "-")
        listing = index_root / name
        listing.mkdir(exist_ok=True)
        with (listing / "index.html").open("a", encoding="utf-8") as page:
            page.write(f'<a href="{wheel.as_uri()}">{wheel.name}</a>\n')
    originals = json.loads(os.environ["BUILDER_ORIGINALS"])
    assert originals["wheels"]["Windows-x86_64"]["sha256"] == hashlib.sha256(candidate.read_bytes()).hexdigest()
    # Map the private build to the public-channel identity in this offline fixture only.
    source = {"repository": managed_release.REPOSITORY, "workflow": ".github/workflows/publish-testpypi.yml",
              "ref": "refs/heads/main", "revision": os.environ["GITHUB_SHA"],
              "run_id": int(os.environ["GITHUB_RUN_ID"]), "run_attempt": originals["run_attempt"]}
    record = {"source": source, "version": version, "package": "continuous-assurance", "wheels": originals["wheels"]}
    build = runpy.run_path(str(root / "tools/install_manifest.py"))["install_manifest"]
    lock = tomllib.loads((temp / "pylock.toml").read_text("utf-8"))
    (channel / (version + ".json")).write_text(json.dumps(build(record, lock)), encoding="utf-8")
    return channel


def check_development_upgrade(candidate):
    """Let real pip clone a benign Git origin and dispatch Git's helpers from a private cwd."""
    from continuous_assurance.cli.upgrade import release_urls
    from continuous_assurance.private_workspace import private_directory
    from continuous_assurance.process_executable import git_executable

    source_url = release_urls()[0] + ".git"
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
                      GIT_CONFIG_VALUE_0=source_url, PIP_CONFIG_FILE=os.devnull)
    with private_directory(prefix="ca-fixture-") as directory:
        command([sys.executable, "-I", "-m", "pip", "--isolated", "install", "--no-deps", "--force-reinstall",
                 f"continuous-assurance @ git+{source_url}@{commit}"], cwd=directory)
    result = command([str(Path(sys.executable).with_name("ca.exe")), "upgrade"], cwd=checkout)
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
        run_printed_command("  " + powershell_command([sys.executable, "-I", script, output, argument]), "capture.py")
        assert json.loads(output.read_text()) == [argument]
        print("PowerShell preserved paths and arguments containing all five single-quote characters.", flush=True)

    candidate, = (Path(__file__).resolve().parents[2] / "dist").glob("*.whl")
    version = metadata.version("continuous-assurance")
    # The original wheel was installed by path. Automatic source selection must
    # refuse it, before the separate two-version index exercise starts.
    refusal = command(["ca", "upgrade"], code=2)
    assert "PowerShell" in refusal.stderr and "separate virtual environment" in refusal.stderr
    project = Path.cwd() / "offline index" / "continuous-assurance"
    project.mkdir(parents=True)
    index = project.parent.as_uri() + "/"
    channel = release_fixture(Path(__file__).resolve().parents[2], candidate, version, project.parent)
    predecessor, previous = make_predecessor(candidate, project, version, index, channel.as_uri())
    (project / "index.html").write_text(
        f'<a href="{predecessor.as_uri()}">{predecessor.name}</a>\n'
        f'<a href="{candidate.as_uri()}">{candidate.name}</a>\n', encoding="utf-8")
    pip = [sys.executable, "-I", "-m", "pip", "--isolated", "install", "--no-deps", "--index-url", index]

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

    command([*pip, "--force-reinstall", str(predecessor)])
    local = command(["ca", "upgrade", "--version", version], code=2)
    run_printed_command(local.stderr, "--new")
    replacement = Path(sys.prefix).with_name(Path(sys.prefix).name + "-release") / "Scripts"
    assert command([str(replacement / "ca.exe"), "--version"]).stdout.strip() == version
    command([str(replacement / "python.exe"), "-I", "-m", "pip", "check"])
    print("The printed PowerShell replacement installed the verified release into a new environment.", flush=True)

    install_previous()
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
    run_printed_command(failed.stderr, "--repair")
    check_updated()
    print("Locked", held.name, "during replacement. The printed PowerShell repair restored both profiles.", flush=True)
    check_development_upgrade(candidate)
    # Restore the original local-wheel installation for the model lifecycle.
    command([*pip, "--force-reinstall", str(candidate)])
    command(["ca", "setup", "--refresh"])


if __name__ == "__main__":
    main()
