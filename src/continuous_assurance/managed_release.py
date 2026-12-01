"""Prepare a release's checked wheels before creating or changing its Python environment.

The POSIX bootstrap also runs this file with an isolated, uninstalled Python.
Keep imports in the standard library and let the target's pip select wheel tags.
"""

import argparse
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
from urllib.parse import quote
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


REPOSITORY = "hirendra-rathor/continuous-assurance"
CHANNEL = f"https://raw.githubusercontent.com/{REPOSITORY}/refs/heads/main/distribution/releases"
PYPI_INDEX = "https://pypi.org/simple/"
VERSION_PATTERN = (r"v?(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*"
                   r"(?:[-_.]?(?:alpha|beta|preview|pre|rc|a|b|c)[-_.]?[0-9]*)?"
                   r"(?:(?:-[0-9]+)|(?:[-_.]?(?:post|rev|r)[-_.]?[0-9]*))?"
                   r"(?:[-_.]?dev[-_.]?[0-9]*)?(?:\+[a-z0-9]+(?:[-_.][a-z0-9]+)*)?")
RECOVERY = ("Obtain a compatible wheel from the maintainer, compare its SHA-256 with the protected "
            "release record, and install that verified wheel in a separate virtual environment.")


class PreparationError(ValueError):
    """An installation prerequisite with its own recovery guidance."""


def read_record(name):
    url = CHANNEL + "/" + name
    try:
        with urlopen(url, timeout=30) as response:
            if response.geturl() != url:
                raise ValueError("Unexpected redirect from the release channel.")
            data = response.read(4 * 1024 * 1024 + 1)
    except OSError as exc:
        if isinstance(getattr(exc, "reason", exc), ssl.SSLCertVerificationError):
            raise PreparationError("Cannot verify the release channel's TLS certificate. Install this interpreter's "
                                   "CA certificates (Install Certificates.command for python.org macOS Python), "
                                   "or set SSL_CERT_FILE to an approved CA bundle and retry.") from exc
        raise
    if len(data) > 4 * 1024 * 1024:
        raise ValueError("Release metadata exceeds the supported size.")
    return json.loads(data)


def _version(value):
    if not isinstance(value, str) or not re.fullmatch(VERSION_PATTERN, value, re.IGNORECASE):
        raise ValueError("Invalid version in release metadata.")
    return value


def release_requirements(record, version, directory):
    """Validate the builder identities and write pip's complete hash-checked input."""
    source = record["source"]
    if (record["package"] != "continuous-assurance" or record["version"] != version
            or source["repository"] != REPOSITORY or source["ref"] != "refs/heads/main"
            or source["workflow"] != ".github/workflows/publish-testpypi.yml"
            or not re.fullmatch(r"[0-9a-f]{40}", source["revision"])
            or any(type(source[key]) is not int or source[key] < 1 for key in ("run_id", "run_attempt"))):
        raise ValueError("The release record has a different package, version or build source.")
    files = {}
    lines = []

    def pin(package, number, wheels, marker=""):
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", package) or not wheels
                or not isinstance(marker, str) or re.search(r"[\r\n\\#]", marker)):
            raise ValueError(f"Invalid requirement or missing wheel hashes for {package}.")
        requirement = package + "==" + _version(number)
        if marker:
            requirement += " ; " + marker
        for filename, sha in wheels.items():
            if (not re.fullmatch(r"[A-Za-z0-9_.!+-]+\.whl", filename) or filename in files
                    or not re.fullmatch(r"[0-9a-f]{64}", sha)):
                raise ValueError(f"Invalid wheel filename or SHA-256 for {package}.")
            files[filename] = sha
            requirement += " --hash=sha256:" + sha
        lines.append(requirement)

    project = {}
    identities = set()
    for wheel in record["wheels"].values():
        identifier = wheel["artifact_id"]
        name = wheel["filename"]
        if (type(identifier) is not int or identifier < 1 or identifier in identities or name in project
                or wheel["version"] != version or name != f"continuous_assurance-{version}-py3-none-{wheel['platform']}.whl"):
            raise ValueError("Invalid or duplicate builder wheel identity.")
        identities.add(identifier)
        project[name] = wheel["sha256"]
    pin("continuous-assurance", version, project)
    (directory / "project.txt").write_text(lines[0] + "\n", encoding="utf-8")
    for dependency in record["dependencies"]:
        pin(dependency["name"], dependency["version"], dependency["wheels"], dependency.get("marker", ""))
    (directory / "requirements.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return files


def pip_environment():
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("PIP_")}
    env["PIP_CONFIG_FILE"] = os.devnull
    return env


def pip_command(python):
    return [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-input"]


def execute(command, *, cwd, env, verbose=False):
    result = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, errors="replace")
    if verbose:
        print(result.stdout + result.stderr, file=sys.stderr, end="")
    if result.returncode:
        # On Windows the standalone bootstrap and repair program live in the
        # retained private folder allocated by the installed CLI.
        parent = Path(__file__).resolve().parent if os.name == "nt" else Path("/tmp")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=parent,
                                         prefix="ca-install-", suffix=".log", delete=False) as log:
            log.write(result.stdout + result.stderr)
        errors = [line for line in result.stderr.splitlines() if line.lstrip().startswith("ERROR:")]
        detail = "\n".join(errors[-3:]) or f"Package command exited with status {result.returncode}."
        if command[1:4] in (["-I", "-m", "venv"], ["-I", "-m", "ensurepip"]):
            detail = (result.stdout + result.stderr).strip() or detail
        raise RuntimeError(f"{detail}\nDetails: {log.name}")


def create_environment(python, target, *, cwd, env, verbose):
    try:
        execute([str(python), "-I", "-m", "venv", str(target)], cwd=cwd, env=env, verbose=verbose)
    except (OSError, RuntimeError) as exc:
        raise PreparationError("Cannot create a virtual environment. Install venv/ensurepip support for the selected "
                               "Python (python3-venv on Debian/Ubuntu) and retry. An incomplete environment may remain "
                               f"at {target}. Remove that failed new environment or select an unused destination.\n{exc}") from exc


def select_version(python, requested, current, *, cwd, env):
    # A fresh bootstrap may lack packaging. pip's private probe supplies its
    # bundled PEP 440 implementation without downloading or installing code.
    script = ("import json,sys\ntry:\n from packaging.version import Version\n"
              "except ImportError:\n from pip._vendor.packaging.version import Version\n"
              "selected=Version(sys.argv[1])\n"
              "print(json.dumps([str(selected), bool(sys.argv[2]) and Version(sys.argv[2]) > selected]))")
    result = subprocess.run([str(python), "-I", "-c", script, requested, current or ""],
                            cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def environment_python(runtime):
    return runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def offline_args(directory, *, project_only=False):
    options = ["--no-index", "--find-links", (directory / "wheels").as_uri(),
               "--only-binary=:all:", "--require-hashes", "--no-cache-dir"]
    if project_only:
        return [*options, "--force-reinstall", "--no-deps", "-r", str(directory / "project.txt")]
    return [*options, "-r", str(directory / "requirements.txt")]


def prepare(python, directory, version, *, index, env, run=execute, verbose=False, current_version=None):
    """Resolve for this interpreter, verify each filename and digest, and check closure offline."""
    try:
        env = dict(env, TMPDIR=str(directory), TEMP=str(directory), TMP=str(directory))
        explicit = bool(version)
        version = _version(version or read_record("stable.json")["version"])
        available = subprocess.run([*pip_command(python), "--version"], cwd=directory, env=env,
                                   stdin=subprocess.DEVNULL, capture_output=True)
        if available.returncode:
            # Probe from a disposable sibling with the same interpreter and wheel tags.
            scratch = directory / "probe"
            create_environment(python, scratch, cwd=directory, env=env, verbose=verbose)
            python = environment_python(scratch)
        version, downgrade = select_version(python, version, current_version, cwd=directory, env=env)
        if not explicit:
            if not re.fullmatch(r"(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*(?:\.post[0-9]+)?", version):
                raise ValueError("The stable channel must identify a final or post release.")
            if downgrade:
                raise PreparationError(f"Installed release {current_version} is newer than approved stable {version}. "
                                       "Use --version to select an approved release explicitly.")
        record = read_record(quote(version, safe="") + ".json")
        expected = release_requirements(record, version, directory)
        pip = pip_command(python)
        wheels = directory / "wheels"
        wheels.mkdir()
        run([*pip, "download", "--no-cache-dir", "--no-deps", "--only-binary=:all:", "--require-hashes",
             "--index-url", index, "--dest", str(wheels), "-r", str(directory / "requirements.txt")],
            cwd=directory, env=env, verbose=verbose)
        for path in wheels.iterdir():
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected.get(path.name):
                    raise ValueError(f"Wheel filename or digest differs from the release record: {path.name}")
            with ZipFile(path) as wheel:
                info, = [name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")]
                metadata = BytesParser().parsebytes(wheel.read(info))
                if any("@" in req.partition(";")[0] for req in metadata.get_all("Requires-Dist", [])):
                    raise ValueError("A managed wheel cannot require a direct URL.")
        # Include dependencies in this pass so an omitted pin cannot reach the installation.
        run([*pip, "install", "--dry-run", "--ignore-installed", "--target", str(directory / "probe-install"),
             *offline_args(directory)],
            cwd=directory, env=env, verbose=verbose)
        return version
    except PreparationError as exc:
        raise PreparationError(f"Cannot prepare the installation. The package was not changed.\n{exc}") from exc
    except (OSError, KeyError, TypeError, AttributeError, ValueError, RuntimeError, BadZipFile,
            subprocess.SubprocessError) as exc:
        raise ValueError(f"Cannot prepare the verified release. The package was not changed.\n{exc}\n{RECOVERY}") from exc


def bootstrap(runtime_python, directory, version, *, verbose=False):
    runtime = runtime_python.parent.parent
    exists = runtime.exists()
    if exists and (not (runtime / "pyvenv.cfg").is_file() or not runtime_python.is_file()):
        raise ValueError("Select an unused destination or an existing virtual environment.")
    env = dict(pip_environment(), TMPDIR=str(directory), TEMP=str(directory), TMP=str(directory))
    current = None
    if exists:
        script = ("from importlib.metadata import version,PackageNotFoundError\n"
                  "try:\n print(version('continuous-assurance'))\nexcept PackageNotFoundError:\n print('')")
        current = subprocess.check_output([str(runtime_python), "-I", "-c", script], cwd=directory, env=env,
                                          stdin=subprocess.DEVNULL, text=True).strip()
    selected = prepare(runtime_python if exists else sys.executable, directory, version,
                       index=PYPI_INDEX, env=env, verbose=verbose, current_version=current)
    if not exists:
        print(f"Creating virtual environment: {runtime}", flush=True)
        create_environment(sys.executable, runtime, cwd=directory, env=env, verbose=verbose)
    probe = [*pip_command(runtime_python), "--version"]
    if subprocess.run(probe, cwd=directory, env=env, capture_output=True).returncode:
        execute([str(runtime_python), "-I", "-m", "ensurepip", "--default-pip"], cwd=directory, env=env, verbose=verbose)
    install = [*pip_command(runtime_python), "install", "--require-virtualenv"]
    execute([*install, *offline_args(directory)], cwd=directory, env=env, verbose=verbose)
    cli = runtime_python.with_name("ca.exe" if os.name == "nt" else "ca")

    def installed_release_matches():
        script = ("from importlib.metadata import distribution; import sys; d = distribution('continuous-assurance'); "
                  "sys.exit(d.version != sys.argv[1] or d.read_text('direct_url.json') is not None)")
        try:
            metadata = subprocess.run([str(runtime_python), "-I", "-c", script, selected], cwd=directory, env=env,
                                      stdin=subprocess.DEVNULL, capture_output=True)
            output = subprocess.check_output([str(cli), "--version"], cwd=directory, env=env,
                                             stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
            return metadata.returncode == 0 and output.strip() == selected
        except (OSError, subprocess.CalledProcessError):
            return False

    if not installed_release_matches():
        print(f"Repairing Continuous Assurance {selected}.", flush=True)
        try:
            execute([*install, *offline_args(directory, project_only=True)], cwd=directory, env=env, verbose=verbose)
            if not installed_release_matches():
                raise RuntimeError("The installed command, version or origin differs from the selected release.")
        except RuntimeError as exc:
            raise ValueError(f"Package repair failed. Close processes using this environment and retry.\n{exc}") from exc


def repair(python, directory):
    """Restore a partially replaced Windows runtime using the plan saved before cleanup."""
    plan = json.loads((directory / "repair.json").read_bytes())
    if str(python) != sys.executable or plan["python"] != sys.executable or sys.prefix == sys.base_prefix:
        raise ValueError("Use the absolute virtual-environment interpreter printed by ca upgrade.")
    env = pip_environment()
    env.update(TMPDIR=str(directory), TEMP=str(directory), TMP=str(directory))
    install = [*pip_command(python), "install", "--require-virtualenv"]
    if plan["git_requirement"]:
        env.update(PATH=plan["git_path"], NoDefaultCurrentDirectoryInExePath="1")
        for key in ("GIT_EXEC_PATH", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CONFIG"):
            env.pop(key, None)
        requirement = plan["git_requirement"]
        install += ["--index-url", plan["index"]]
        replace, reconcile = ["--force-reinstall", "--no-deps", requirement], [requirement]
    else:
        replace, reconcile = offline_args(directory, project_only=True), offline_args(directory)
    for arguments in (replace, reconcile):
        execute([*install, *arguments], cwd=directory, env=env, verbose=True)
    execute([str(python), "-I", "-m", "continuous_assurance", "setup", "--refresh"],
            cwd=directory, env=env, verbose=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("python", type=Path)
    parser.add_argument("--new", action="store_true")
    parser.add_argument("--repair", action="store_true")
    parser.add_argument("--version")
    parser.add_argument("--verbose", action="store_true")
    options = parser.parse_args()
    try:
        if options.repair:
            repair(options.python, Path(__file__).resolve().parent)
            sys.exit(0)
        if options.new and options.python.parent.parent.exists():
            raise ValueError("The replacement destination is occupied. Select a new environment.")
        with tempfile.TemporaryDirectory(prefix="attempt-", dir=Path(__file__).resolve().parent) as directory:
            bootstrap(options.python, Path(directory), options.version, verbose=options.verbose)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
