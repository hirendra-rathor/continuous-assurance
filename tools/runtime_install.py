"""Build wheels and maintain one operator-selected modeling runtime.

This checkout helper uses only the standard library. Installed commands run in
isolated Python processes; the installed setup command owns skills and MCP registration.
Operators exclude modeling and concurrent installers for the whole update.
"""

from __future__ import annotations

import argparse
from email import message_from_bytes
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile
import zlib

REPOSITORY = Path(__file__).resolve().parents[1]

# Bootstrap before the package or its dependencies are installed. Load the same
# stdlib-only implementation used by installed commands, directly from this checkout.
_checks_spec = spec_from_file_location(
    "ca_checkout_runtime_checks", REPOSITORY / "src/continuous_assurance/_tools/runtime_checks.py",
)
_checks = module_from_spec(_checks_spec)
_checks_spec.loader.exec_module(_checks)
InstallationError = _checks.InstallationError
check_bindings = _checks.check_bindings
check_dependencies = _checks.check_dependencies
check_opa = _checks.check_opa
host_skill_root = _checks.host_skill_root
run = _checks.run
inspect_installed_wheel = _checks.inspect_wheel


def configured_path(name, default):
    return Path(os.environ.get(name) or default).expanduser().absolute()


def skill_root():
    profile = os.environ.get("CA_PROFILE_ROOT")
    root = (Path(profile).expanduser().absolute() / "skills" if profile else
            host_skill_root(os.environ.get("CA_ASSISTANT") or "codex"))
    if root.name != "skills" or root.is_symlink() or ".." in root.parts:
        raise InstallationError("Use a skill destination ending in /skills without links or '..'.")
    # The skill installer checks ownership before replacement.
    return root


def interpreter(runtime):
    return runtime / "bin/python"


def check_environment(runtime):
    """Refuse occupied or broken destinations without clearing their contents."""
    python = interpreter(runtime)
    if not (runtime / "pyvenv.cfg").is_file() or not python.is_file():
        raise InstallationError(f"Not a usable virtual environment: {runtime}")
    data = json.loads(run([python, "-I", "-c",
        "import json,sys; print(json.dumps([sys.prefix,sys.base_prefix,list(sys.version_info[:2])]))"]))
    if Path(data[0]).resolve() != runtime.resolve() or data[0] == data[1] or data[2] < [3, 11]:
        raise InstallationError(f"Expected a Python 3.11+ virtual environment at {runtime}")


def ensure_environment(runtime):
    if not runtime.exists() and not runtime.is_symlink():
        print(f"Creating runtime: {runtime}", flush=True)
        run(["uv", "venv", str(runtime), "--python", os.environ.get("CA_PYTHON_VERSION") or "3.11"])
        # Use the selected Python's bundled pip, including during offline installs.
        run([interpreter(runtime), "-I", "-m", "ensurepip", "--default-pip"])
    check_environment(runtime)


def inspect_wheel(wheel):
    """Check package identity before allowing any environment mutation."""
    if wheel.suffix != ".whl" or not wheel.is_file():
        raise InstallationError(f"Supply one existing Continuous Assurance wheel: {wheel}")
    try:
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            members = [name for name in names if name.endswith(".dist-info/METADATA")]
            if len(members) != 1:
                raise InstallationError(f"Expected one distribution in {wheel}")
            metadata = message_from_bytes(archive.read(members[0]))
            has_binary = bool({"continuous_assurance/_bin/opa", "continuous_assurance/_bin/opa.exe"}.intersection(names))
            has_pin = "continuous_assurance_resources/distribution/opa/release.json" in names
            if has_binary != has_pin:
                raise InstallationError("The platform wheel requires both the OPA executable and its release manifest.")
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
        raise InstallationError(f"Cannot read wheel {wheel}: {exc}") from exc
    if metadata.get("Name", "").lower().replace("_", "-") != "continuous-assurance" or not metadata.get("Version"):
        raise InstallationError(f"Wheel is not a versioned continuous-assurance distribution: {wheel}")
    if "continuous_assurance/_tools/runtime_checks.py" not in names:
        raise InstallationError("This wheel uses an unsupported runtime helper layout. "
                                "Use its matching checkout to restore it; this bootstrap has not changed the runtime.")
    if not has_binary:
        raise InstallationError("The supported platform wheel requires its bundled OPA executable and release manifest.")
    return metadata["Version"], has_binary


def build_wheel(output):
    """Select only this build's output, even when the destination has old wheels."""
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".wheel-build-", dir=output) as temporary:
        run(["uv", "build", "--wheel", "--out-dir", temporary, REPOSITORY])
        wheels = list(Path(temporary).glob("*.whl"))
        if len(wheels) != 1:
            raise InstallationError("The build did not produce exactly one wheel.")
        release, _ = inspect_wheel(wheels[0])
        destination = output / wheels[0].name
        os.replace(wheels[0], destination)
    print(f"Wheel: {destination}\nRelease: {release}", flush=True)
    return destination, release


def inspect_runtime(runtime, expected_release=None):
    check_environment(runtime)
    python = interpreter(runtime)
    data = inspect_installed_wheel(python, runtime=runtime, expected_release=expected_release)
    check_dependencies(python)
    return data


def report(runtime, root, data, opa):
    print(f"Runtime: {runtime}\nPython: {interpreter(runtime)}\nRelease: {data['release']}"
          f"\nResources: {data['resources']}\nSkills: {root}\nOPA: {opa}\nInstallation check: pass", flush=True)


def refresh_skills(runtime, root, data):
    assistant = os.environ.get("CA_ASSISTANT") or "codex"
    options = ["--profile-root", os.environ["CA_PROFILE_ROOT"]] if os.environ.get("CA_PROFILE_ROOT") else []
    run([interpreter(runtime), "-I", "-m", "continuous_assurance", "setup", "--refresh"])
    run([interpreter(runtime), "-I", "-m", "continuous_assurance", "setup", "--assistant", assistant, *options])
    check_bindings(root, data)


def install_wheel(python, wheel):
    command = ["uv", "pip", "install", "--python", python, "--reinstall-package", "continuous-assurance"]
    run_wheel_command(command, wheel)


def run_wheel_command(command, wheel):
    # uv interprets arguments as requirements. A file URI quotes markers and
    # variable expressions, but uv reinterprets # and ? when rebuilding the URL.
    if any(character in str(wheel) for character in "#?"):
        with tempfile.TemporaryDirectory(prefix="ca-wheel-", dir="/tmp") as staging:
            copy = Path(staging) / wheel.name
            shutil.copyfile(wheel, copy)
            run([*command, copy])
    else:
        run([*command, f"continuous-assurance @ {wheel.as_uri()}"])


def check_wheel_compatibility(wheel, python):
    # uv's reinstall option can bypass platform rejection. Ask its normal
    # planner about an empty target before changing any runtime or skill files.
    # An empty target also prevents an installed same-version wheel from making
    # the planner skip this artifact. uv owns OS, libc and interpreter tag rules.
    with tempfile.TemporaryDirectory(prefix="ca-wheel-check-") as target:
        run_wheel_command(["uv", "pip", "install", "--python", python, "--dry-run",
                           "--no-deps", "--target", target], wheel)


def install_runtime(wheel, runtime, root, output):
    # Inspect an existing destination before a build can replace a prior wheel.
    # Create a missing environment only after obtaining a usable artifact.
    if wheel is not None:
        release, _ = inspect_wheel(wheel)
    existing = runtime.exists() or runtime.is_symlink()
    if existing:
        check_environment(runtime)
        editable = json.loads(run(["uv", "pip", "list", "--editable", "--format", "json",
                                   "--python", interpreter(runtime)]))
        if any(package["name"] == "continuous-assurance" for package in editable):
            raise InstallationError(f"Editable Continuous Assurance installation at {runtime}. Select a separate CA_RUNTIME.")
    if wheel is None:
        wheel, release = build_wheel(output)
    check_wheel_compatibility(wheel, interpreter(runtime) if existing else sys.executable)
    if not existing:
        ensure_environment(runtime)
    print(f"Installing {wheel} into {runtime}; keep all users of this runtime idle.", flush=True)
    try:
        install_wheel(interpreter(runtime), wheel)
        data = inspect_runtime(runtime, release)
        opa = check_opa(data)
        refresh_skills(runtime, root, data)
    except (OSError, ValueError) as exc:
        raise InstallationError(
            f"Runtime update is incomplete; the environment may already have changed. {exc}\n"
            "After correcting the cause, rerun runtime-install with the same WHEEL and settings. "
            "If only assistant setup failed, run the runtime’s ca setup --assistant with the same assistant profile. "
            "The Python environment has not been rolled back."
        ) from exc
    report(runtime, root, data, opa)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build-wheel", "runtime-install", "runtime-install-local"))
    options = parser.parse_args(argv)
    try:
        output = configured_path("WHEEL_DIR", REPOSITORY / "dist")
        if options.operation == "build-wheel":
            build_wheel(output)
            return 0
        runtime = configured_path("CA_RUNTIME", Path.home() / ".virtualenvs" / "continuous-assurance")
        if ".." in runtime.parts:
            # Resolve directory traversal before binding. Preserve a previously
            # selected alias otherwise, and never resolve the bin/python symlink.
            runtime = runtime.resolve()
        root = skill_root()
        wheel = None
        if options.operation == "runtime-install":
            if not os.environ.get("WHEEL"):
                raise InstallationError("Set WHEEL to one wheel path, or use make runtime-install-local to build this checkout.")
            wheel = configured_path("WHEEL", "")
        install_runtime(wheel, runtime, root, output)
        return 0
    except (OSError, ValueError) as exc:
        print(f"runtime.install: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
