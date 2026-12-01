"""Read-only wheel and prerequisite checks shared by ca and the checkout bootstrap.

The bootstrap runs this file with the target interpreter in isolated mode.
Keep imports at module scope in the standard library so it can inspect a selected
wheel or report an incomplete installation without importing checkout packages.
"""

import csv
from importlib import metadata
import io
import json
import os
from pathlib import Path
import subprocess
import sys

HOSTS = {"codex": ("CODEX_HOME", ".codex"), "claude": ("CLAUDE_CONFIG_DIR", ".claude")}


class InstallationError(ValueError):
    """A prerequisite or installation operation failed."""


def run(arguments):
    try:
        from contextlib import nullcontext
        workspace = nullcontext(None)
        if os.name == "nt":
            from continuous_assurance.private_workspace import private_directory
            workspace = private_directory(prefix="ca-doctor-")
        with workspace as cwd:
            return subprocess.run([str(arg) for arg in arguments], check=True, cwd=cwd,
                                  text=True, capture_output=True).stdout.strip()
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise InstallationError(f"Command failed: {arguments[0]}\n{detail}") from exc
    except OSError as exc:
        raise InstallationError(f"Cannot execute {arguments[0]}: {exc}") from exc


def runtime_details():
    import continuous_assurance
    import agent_tools
    from continuous_assurance.runtime_resources import runtime_root
    from continuous_assurance._tools import skill_packages

    distribution = metadata.distribution("continuous-assurance")
    try:
        origin = json.loads(distribution.read_text("direct_url.json") or "{}")
        editable = origin.get("dir_info", {}).get("editable", False)
    except (ValueError, AttributeError) as exc:
        raise InstallationError("Cannot read continuous-assurance direct_url.json. Reinstall the wheel.") from exc
    record = distribution.read_text("RECORD")
    if not record:
        raise InstallationError("The installed Continuous Assurance distribution has no wheel RECORD. Reinstall the wheel.")
    # The checkout bootstrap can probe a prior wheel. Read its RECORD here
    # without requiring that wheel to provide the checkout's Python helpers.
    members = {row[0] for row in csv.reader(io.StringIO(record)) if row}
    return {
        "python": str(Path(sys.executable).absolute()),
        "release": distribution.version,
        "ships_opa": bool(members & {"continuous_assurance/_bin/opa", "continuous_assurance/_bin/opa.exe"}),
        "distribution": str(distribution.locate_file("")),
        "editable": editable,
        "resources": str(runtime_root()),
        "modules": [continuous_assurance.__file__, agent_tools.__file__, skill_packages.__file__],
        "skills": list(skill_packages.SKILLS),
        "skill_resource_path": skill_packages.SKILL_RESOURCE_PATH,
        "owner_marker": skill_packages.OWNER,
    }


def inspect_wheel(python, *, runtime=None, expected_release=None):
    """Identify the code an isolated modeling worker will actually execute."""
    data = json.loads(run([python, "-I", Path(__file__).resolve()]))
    distribution = Path(data["distribution"]).resolve()
    resources = Path(data["resources"]).resolve()
    if (data["editable"] or resources != distribution / "continuous_assurance_resources"
            or not all(Path(path).resolve().is_relative_to(distribution) for path in data["modules"])
            or (runtime is not None and not distribution.is_relative_to(runtime.resolve()))):
        raise InstallationError("Install a Continuous Assurance wheel inside the selected Python environment; "
                                "editable or mixed installations cannot supply a bound skill.")
    if expected_release is not None and data["release"] != expected_release:
        raise InstallationError(f"Expected wheel release {expected_release}; installed {data['release']}.")
    return data


def host_skill_root(host):
    if host not in HOSTS:
        raise InstallationError(f"Unknown skill host: {host}")
    if host == "codex" and os.environ.get("CODEX_SKILLS_INSTALL_ROOT"):
        return Path(os.environ["CODEX_SKILLS_INSTALL_ROOT"]).expanduser().absolute()
    variable, default = HOSTS[host]
    home = os.environ.get(variable) or Path.home() / default
    return Path(home).expanduser().absolute() / "skills"


def selected_wheel():
    """Require the CLI and future isolated workers to use the same release."""
    current = runtime_details()
    data = inspect_wheel(sys.executable, expected_release=current["release"])
    if current != data:
        raise InstallationError("The CLI and its isolated interpreter selected different installations. "
                                "Use the ca executable in the wheel environment.")
    return data


def check_dependencies(python):
    """Check the selected environment without relying on an installer on PATH."""
    python = str(Path(python).absolute())
    available = run([python, "-I", "-c", "from importlib.util import find_spec; print(find_spec('packaging') is not None)"])
    if available == "True":
        run([python, "-I", Path(__file__).resolve(), "--check-dependencies"])
    else:
        # An incomplete environment can lack packaging itself; the external
        # checker still reports its unsatisfied requirements.
        from continuous_assurance.process_executable import find_executable
        executable = find_executable("uv", excluded_roots=(Path.cwd(),))
        if executable is None:
            if find_executable("uv"):
                raise InstallationError("The installed uv on PATH is inside the current source directory. "
                                        "Run from an empty directory that does not contain the installed tools, "
                                        "or install packaging in the selected runtime.")
            raise InstallationError("Install packaging in the selected runtime or put an installed uv on PATH.")
        run([executable, "--offline", "--no-cache", "pip", "check", "--python", python])


def inspect_dependencies():
    """Aggregate missing or incompatible active requirements in this interpreter."""
    from packaging.requirements import Requirement

    failures = []
    for distribution in metadata.distributions():
        for value in distribution.requires or ():
            requirement = Requirement(value)
            if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
                continue
            try:
                version = metadata.version(requirement.name)
            except metadata.PackageNotFoundError:
                detail = "not installed"
            else:
                if requirement.specifier.contains(version, prereleases=True):
                    continue
                detail = f"installed {version}"
            failures.append(f"{distribution.metadata['Name']} requires {requirement}; {detail}")
    if failures:
        raise InstallationError("Unsatisfied dependencies:\n" + "\n".join(sorted(failures)))


def same_interpreter(bound, current):
    """Accept executable aliases within one environment, never across environments."""
    if not isinstance(bound, str) or not Path(bound).is_absolute():
        return False
    if bound == current:
        return True
    first, second = Path(bound), Path(current)
    try:
        return first.parent.resolve() == second.parent.resolve() and first.samefile(second)
    except OSError:
        return False


def check_bindings(skills_root, data, *, portable=False):
    expected = {"software_release": data["release"]}
    if not portable:
        expected["python"] = data["python"]
    remedy = "\nInstall the plugin exported from this wheel release." if portable else ""
    for name in data["skills"]:
        package = skills_root / name
        declaration = package / "runtime.json"
        if skills_root.is_symlink() or package.is_symlink() or declaration.is_symlink():
            raise InstallationError(f"Expected a regular skill and binding at {package}.{remedy}")
        try:
            binding = json.loads(declaration.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise InstallationError(f"Cannot read {declaration}.{remedy}") from exc
        comparable = dict(binding) if isinstance(binding, dict) else binding
        if not portable and isinstance(comparable, dict) and same_interpreter(comparable.get("python"), data["python"]):
            comparable["python"] = data["python"]
        if comparable != expected:
            raise InstallationError(f"{declaration} does not match this runtime. Expected {expected!r}, "
                                    f"found {binding!r}.{remedy}")
        source = Path(data["resources"]) / data["skill_resource_path"] / name
        if not (source / "SKILL.md").is_file():
            raise InstallationError(f"Missing {source}/SKILL.md in the wheel; reinstall a complete wheel.")
        installed_files = set()
        for installed in package.rglob("*"):
            if installed.is_symlink() or not (installed.is_dir() or installed.is_file()):
                raise InstallationError(f"Unexpected skill member {installed}.{remedy}")
            # Finder metadata cannot supply instructions. Other extra files and
            # all symlinks remain errors, including symlinks named .DS_Store.
            if installed.is_file() and installed.name != ".DS_Store":
                installed_files.add(installed.relative_to(package))
        installed_files.discard(Path("runtime.json"))
        marker = Path(data["owner_marker"])
        if not (source / marker).is_file():
            installed_files.discard(marker)
        for member in source.rglob("*"):
            if member.is_file() and member.name != "runtime.json":
                relative = member.relative_to(source)
                if relative not in installed_files or (package / relative).read_bytes() != member.read_bytes():
                    raise InstallationError(f"{package / relative} differs from the wheel.{remedy}")
                installed_files.remove(relative)
        if installed_files:
            raise InstallationError(f"Unexpected skill member {package / min(installed_files)}.{remedy}")


def check_opa(data=None):
    """Check this interpreter's evaluator, or probe a selected runtime in isolation."""
    if data is not None and "python" in data:
        return run([data["python"], "-I", Path(__file__).resolve(), "--check-opa"])
    if data is None:
        data = runtime_details()
        if data["ships_opa"] or data["editable"]:
            from continuous_assurance.contract_validation.policy_executable import opa_executable
            data["opa"] = opa_executable()
    if not data["ships_opa"] and not data.get("editable", False):
        raise InstallationError("The installed wheel does not record its bundled OPA executable. Reinstall the platform wheel.")
    executable = data["opa"]
    manifest = Path(data["resources"]) / "distribution/opa/release.json"
    try:
        version = json.loads(manifest.read_text())["version"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise InstallationError(f"Cannot read the OPA version at {manifest}.") from exc
    if not executable or not os.access(executable, os.X_OK):
        remedy = "Run .codex/setup.sh or set OPA." if data.get("editable") else "Reinstall the platform wheel."
        raise InstallationError(f"OPA {version} is unavailable at {executable or 'the configured path'}. {remedy}")
    lines = run([executable, "version"]).splitlines()
    if f"Version: {version}" not in lines or "Rego Version: v1" not in lines:
        raise InstallationError(f"Expected OPA {version} with Rego v1 at {executable}. Found: {', '.join(lines)}")
    return executable


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--check-dependencies"]:
            inspect_dependencies()
        elif sys.argv[1:] == ["--check-opa"]:
            print(check_opa())
        else:
            print(json.dumps(runtime_details()))
    except (ImportError, metadata.PackageNotFoundError, OSError, ValueError, RuntimeError) as exc:
        print(f"Cannot load the installed runtime: {exc}. Reinstall the wheel in the selected environment.", file=sys.stderr)
        sys.exit(2)
