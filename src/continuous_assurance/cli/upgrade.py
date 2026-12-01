"""Upgrade the running distribution from its index or recognized Git origin."""

from __future__ import annotations

import argparse
from functools import partial
from importlib import metadata
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

from continuous_assurance import managed_release
from continuous_assurance.private_workspace import create_private_directory, private_directory
from continuous_assurance.process_execution import OutputLimitError, run_bounded
from continuous_assurance.process_executable import git_executable, windows_git_environment
from continuous_assurance.shell_commands import shell_command
from .presentation import ArgumentParser, failure, render_refresh


PYPI_INDEX = "https://pypi.org/simple/"
VERSION_PATTERN = managed_release.VERSION_PATTERN


class UnmanagedInstallation(ValueError):
    """An origin that requires an explicitly selected replacement environment."""


def release_version(value):
    if not re.fullmatch(VERSION_PATTERN, value, re.IGNORECASE):
        raise argparse.ArgumentTypeError("Use one package version, such as 0.11.0 or 0.11.0rc1.")
    return value


def installed_distribution():
    """Look up the package without opening the running Windows launcher as a ZIP."""
    name = "continuous-assurance"
    if os.name != "nt":
        return metadata.distribution(name)
    launcher = Path(sys.executable).with_name("ca.exe")
    paths = [entry for entry in sys.path if Path(entry) != launcher]
    for installed in metadata.Distribution.discover(name=name, path=paths):
        return installed
    raise metadata.PackageNotFoundError(name)


def release_urls():
    """Use the source published in this installation's package metadata."""
    entries = installed_distribution().metadata.get_all("Project-URL", [])
    source = next((url.strip() for entry in entries
                   for label, separator, url in [entry.partition(",")]
                   if separator and label.strip() == "Source"), None)
    if source is None or not re.fullmatch(r"https://github.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source):
        raise ValueError("Installed package metadata must name a GitHub Source URL. Reinstall the package.")
    installer = source.replace("https://github.com/", "https://raw.githubusercontent.com/", 1) + "/main/install.sh"
    return source, installer


def read_origin(recorded):
    if recorded is None:
        return None
    try:
        origin = json.loads(recorded)
        if not isinstance(origin, dict):
            raise ValueError("Expected an origin object")
        return origin
    except ValueError as exc:
        raise UnmanagedInstallation("Cannot read installation metadata.") from exc


def powershell_command(arguments):
    """Render paths, apostrophes and expansion characters literally in PowerShell."""
    quotes = str.maketrans({char: char * 2 for char in "'\u2018\u2019\u201a\u201b"})
    return "& " + " ".join("'" + str(arg).translate(quotes) + "'" for arg in arguments)


def replacement_environment(installer_url, version=None):
    """Offer a concrete unused sibling directory without changing the old runtime."""
    current = Path(sys.prefix)
    destination = current.with_name(current.name + "-release")
    number = 2
    while destination.exists() or destination.is_symlink():
        destination = current.with_name(f"{current.name}-release-{number}")
        number += 1
    if os.name == "nt":
        directory = create_private_directory(prefix="ca-replacement-")
        helper = directory / "managed_release.py"
        shutil.copyfile(managed_release.__file__, helper)
        target = destination / "Scripts/python.exe"
        command = [sys.executable, "-I", str(helper), str(target), "--new"]
        if version:
            command += ["--version", version]
        return ("Install a verified release in a separate virtual environment. Run in PowerShell:\n  "
                + powershell_command(command) + "\nThen run the new environment's ca setup for your assistant."
                + f" After success, remove the temporary folder {directory}.")
    selection = f" --version {shlex.quote(version)}" if version else ""
    command = f"curl -fsSL {installer_url} | CA_RUNTIME={shlex.quote(str(destination))} sh -s --{selection}"
    return ("Install a release from PyPI into a separate virtual environment:\n  " + command
            + "\n\nThen follow the installer's activation and assistant setup instructions.")


def check_installation():
    """Fail before mutation when this command cannot own the installation."""
    if sys.prefix == sys.base_prefix:
        raise ValueError("Run ca upgrade from a virtual environment; system Python cannot be upgraded this way.")
    installed = installed_distribution()
    origin = read_origin(installed.read_text("direct_url.json"))
    if origin is not None and isinstance(origin.get("dir_info"), dict) and origin["dir_info"].get("editable"):
        raise ValueError("This is an editable development installation. Update its source checkout instead.")
    if not Path(installed.locate_file("")).resolve().is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError("Continuous Assurance is outside this virtual environment. Use its own ca executable.")
    return installed.version, origin


def source_commit(origin, source):
    """Require a Git commit in the package's declared repository."""
    if not isinstance(origin, dict) or origin.get("url") not in (source, source + ".git"):
        return None
    vcs = origin.get("vcs_info")
    if not isinstance(vcs, dict) or vcs.get("vcs") != "git":
        return None
    commit = vcs.get("commit_id")
    if isinstance(commit, str) and re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", commit):
        return commit
    return None


def verified_main_commit(source, executable):
    """Select only the advertised main tip before executing any package build.

    Inspect from an empty directory so the caller's checkout cannot rewrite the
    remote URL. POSIX Git keeps the caller's terminal session so it can prompt
    for credentials and leave a credential-cache daemon running after it exits.
    """
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CONFIG"}}
    try:
        with private_directory(prefix="ca-upgrade-origin-") as directory:
            if os.name == "nt":
                environment = windows_git_environment(environment, executable, (Path.cwd(),))
            result = run_bounded(
                [executable, "ls-remote", "--exit-code", "--refs", "--", source + ".git", "refs/heads/main"],
                cwd=directory, env=environment, timeout=30, stdout_limit=1024, stderr_limit=1024 * 1024,
                posix_inherit_session=True,
            )
            result.check_returncode()
        advertisement = result.stdout.decode("ascii")
        match = re.fullmatch(r"([0-9a-fA-F]{40}|[0-9a-fA-F]{64})\trefs/heads/main(?:\r?\n)?", advertisement)
        if match is None:
            raise ValueError("Expected exactly one main branch commit.")
        return match[1].lower()
    except (OSError, ValueError, subprocess.SubprocessError, OutputLimitError) as exc:
        raise ValueError(f"Cannot verify the main branch of the GitHub repository before installation: {exc}") from exc


def installed_state(cwd):
    """Read replacement metadata in a new process before importing its runtime."""
    probe = ("import json; from importlib.metadata import distribution; "
             "d = distribution('continuous-assurance'); "
             "print(json.dumps([d.version, d.read_text('direct_url.json')]))")
    recorded = subprocess.run([sys.executable, "-I", "-c", probe], check=True,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, cwd=cwd).stdout
    version, origin = json.loads(recorded)
    return version, read_origin(origin)


def run_package_command(command, *, env=None, cwd=None, verbose=False):
    """Keep routine pip output quiet and retain full failure details for repair."""
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, errors="replace", env=env, cwd=cwd)
    output = (result.stdout or "") + (result.stderr or "")
    if verbose and output:
        print(output, end="" if output.endswith("\n") else "\n", file=sys.stderr)
    if result.returncode:
        parent = create_private_directory(prefix="ca-upgrade-log-") if os.name == "nt" else None
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=parent, prefix="ca-upgrade-", suffix=".log", delete=False) as log:
            log.write(shell_command(command) + "\n" + output)
        errors = [line.strip() for line in output.splitlines() if line.lstrip().startswith("ERROR:")]
        detail = "\n".join(errors[-3:]) or f"Package command exited with status {result.returncode}."
        # Explain exhausted discovery retries without masking a later build or
        # installation error after a transient connection warning.
        discovery_failure = errors and all(error.startswith((
            "ERROR: Could not find a version that satisfies the requirement",
            "ERROR: No matching distribution found")) for error in errors)
        if discovery_failure and any(cause in output for cause in ("Connection refused", "Failed to establish a new connection",
                "Temporary failure in name resolution", "Network is unreachable", "Could not fetch URL",
                "SSLError", "ProxyError", "ReadTimeoutError", "ConnectTimeoutError")):
            detail = "Could not reach the package source. Check your network connection and access settings."
        raise RuntimeError(f"{detail}\nDetails: {log.name}")


def windows_pip_temp(prefix):
    """Let pip rename the running launcher on its own NTFS volume."""
    from continuous_assurance.protected_state import is_link, trusted_directory

    # pip also creates build trees here. Keep the prefix short on Windows.
    directory = trusted_directory(Path(prefix) / ".ca-tmp", create=True)
    # Windows releases the stashed ca.exe when the previous invocation exits.
    # Only reclaim that file in pip's uninstall stashes. An active or partially
    # rolled-back installation can still need the other contents of a stash.
    for stash in directory.glob("pip-uninstall-*"):
        if is_link(stash) or not stash.is_dir():
            continue
        launcher = stash / "ca.exe"
        try:
            if (not is_link(launcher) and launcher.is_file() and list(stash.iterdir()) == [launcher]
                    and not launcher.samefile(Path(prefix) / "Scripts" / "ca.exe")):
                launcher.unlink()
                stash.rmdir()
        except OSError:
            pass  # Another Windows process can still have the launcher mapped.
    return str(directory)


def windows_repair(staging, env, git_requirement):
    # A failed pip replacement can remove the running package. The stdlib-only
    # repair program and the verified wheel set survive independently of it.
    directory = create_private_directory(prefix="ca-repair-")
    members = ["managed_release.py"]
    if not git_requirement:
        members += ["wheels", "requirements.txt", "project.txt"]
    for member in members:
        shutil.move(str(staging / member), directory / member)
    plan = {"python": sys.executable, "git_requirement": git_requirement,
            "git_path": env.get("PATH") if git_requirement else None, "index": PYPI_INDEX}
    (directory / "repair.json").write_text(json.dumps(plan), encoding="utf-8")
    command = [sys.executable, "-I", str(directory / "managed_release.py"), sys.executable, "--repair"]
    return ("\n\nClose assistant sessions, Browse and other processes using this environment. "
            "Run the repair in PowerShell:\n  " + powershell_command(command)
            + f"\nAfter repair and profile refresh succeed, remove the temporary folder {directory}.")


def main(argv=None):
    parser = ArgumentParser(
        prog="ca upgrade",
        description="Update the package and your configured coding assistants.",
        epilog="Release installations use PyPI. Development installations use the main branch of the GitHub repository.\n\n"
               "Before upgrading, finish Design Graph tasks and close assistant sessions and other ca commands using this installation.",
    )
    parser.add_argument("--version", type=release_version, metavar="VERSION",
                        help="Install a specific published release (PyPI installations only).")
    parser.add_argument("--verbose", action="store_true", help="Show package installer output and technical details.")
    options = parser.parse_args(argv)
    try:
        with private_directory(prefix="ca-upgrade-") as directory:
            return upgrade_environment(options, directory)
    except OSError as exc:
        failure("Cannot prepare the upgrade.", str(exc))
        return 2


def upgrade_environment(options, directory):
    try:
        previous_version, origin = check_installation()
        source, installer_url = release_urls()
        development = origin is not None
        if development:
            if source_commit(origin, source) is None:
                raise UnmanagedInstallation("Cannot upgrade this installation automatically: its origin is a local file, "
                                            "an unrecognized repository, or incomplete Git metadata.")
            if options.version:
                raise ValueError("--version applies to PyPI installations.\n\nTo update from the main branch of the GitHub repository:\n  ca upgrade")
            executable = git_executable(excluded_roots=(Path.cwd(),))
    except (OSError, ValueError, metadata.PackageNotFoundError) as exc:
        detail = str(exc)
        if isinstance(exc, UnmanagedInstallation):
            try:
                _, installer_url = release_urls()
            except (OSError, ValueError, metadata.PackageNotFoundError):
                pass  # Do not invent an installer URL when package metadata cannot supply it.
            else:
                detail += "\n\n" + replacement_environment(installer_url, options.version)
        failure("Cannot start the upgrade.", detail)
        return 2

    python = [sys.executable, "-I", "-m"]
    # Remove pip options for build-dependency subprocesses too. --isolated
    # alone only controls the outer pip invocation; /dev/null disables config.
    pip = [*python, "pip", "--isolated", "--disable-pip-version-check"]
    pip_env = managed_release.pip_environment()
    run = partial(run_package_command, cwd=directory)
    if development and os.name == "nt":
        pip_env = windows_git_environment(pip_env, executable, (Path.cwd(),))
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CONFIG"):
            pip_env.pop(key, None)
    install = [*pip, "install", "--require-virtualenv", "--index-url", PYPI_INDEX]
    print(f"Package version: {previous_version}", flush=True)
    print(f"Checking the main branch of the GitHub repository:\n  {source}" if development else
          f"Checking for updates: {PYPI_INDEX}", flush=True)
    if options.version:
        print(f"Requested version: {options.version}", flush=True)
    commit = None
    package_started = False
    try:
        if not development:
            selected = managed_release.prepare(sys.executable, directory, options.version, index=PYPI_INDEX,
                                               env=pip_env, run=run_package_command, verbose=options.verbose,
                                               current_version=previous_version)
        if os.name == "nt":
            # A cross-volume pip stash would copy then unlink the active ca.exe.
            # Pass these only to pip, including any build subprocesses it starts.
            temp = windows_pip_temp(sys.prefix)
            pip_env.update(TMPDIR=temp, TEMP=temp, TMP=temp)
            shutil.copyfile(managed_release.__file__, directory / "managed_release.py")
        if development:
            commit = verified_main_commit(source, executable)
        available = subprocess.run([*pip, "--version"], capture_output=True, stdin=subprocess.DEVNULL,
                                   env=pip_env, cwd=directory)
        if available.returncode:
            run([*python, "ensurepip", "--default-pip"], env=pip_env, verbose=options.verbose)
        if development:
            requirement = f"continuous-assurance @ git+{source}.git@{commit}"
            package_started = True
            print("Installing the latest development revision...", flush=True)
            run([*install, "--force-reinstall", "--no-deps", requirement], env=pip_env, verbose=options.verbose)
            _, replaced_origin = installed_state(directory)
            if source_commit(replaced_origin, source) != commit:
                raise ValueError("The installed package does not match the verified main commit.")
            run([*install, requirement], env=pip_env, verbose=options.verbose)
        else:
            package_started = True
            print(f"Installing verified release {selected}...", flush=True)
            run([*pip, "install", "--require-virtualenv", *managed_release.offline_args(directory)],
                env=pip_env, verbose=options.verbose)
        version, current_origin = installed_state(directory)
        if not development and version != selected:
            raise ValueError(f"Expected release {selected}, found {version}.")
        if development and source_commit(current_origin, source) != commit:
            raise ValueError("The installed Git commit changed during dependency reconciliation.")
        if not development and current_origin is not None:
            raise ValueError("The installed package does not have package-index installation metadata.")
        reported = subprocess.run([*python, "continuous_assurance", "--version"], check=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, cwd=directory).stdout.strip()
        if reported != version:
            raise ValueError("The installed command and package metadata report different versions.")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        cancelled = isinstance(exc, KeyboardInterrupt)
        title = "Upgrade cancelled." if cancelled else "Upgrade did not complete."
        detail = ("Package installation may be incomplete." if package_started else
                  "The package was not changed.")
        if not cancelled:
            detail += "\n" + str(exc)
        if package_started and os.name == "nt":
            detail += windows_repair(directory, pip_env, requirement if development else None)
        elif package_started:
            selection = " --dev" if development else (f" --version {shlex.quote(options.version)}" if options.version else "")
            recovery = (f"curl -fsSL {installer_url} | CA_RUNTIME={shlex.quote(sys.prefix)} "
                        f"sh -s --{selection}")
            recovery += " && " + shlex.join([*python, "continuous_assurance", "setup", "--refresh"])
            detail += "\n\nRerun the installer, then refresh this installation's assistant setup:\n  " + recovery
        else:
            retry = ["ca", "upgrade"]
            if options.version:
                retry += ["--version", options.version]
            heading = "To try again, run in PowerShell" if os.name == "nt" else "To try again"
            detail += "\n\n" + heading + ":\n  " + (powershell_command([*python, "continuous_assurance", *retry[1:]])
                                                   if os.name == "nt" else shell_command(retry))
        failure(title, detail)
        return 130 if cancelled else 2
    if not development and version == previous_version:
        status = "already installed" if options.version else "already up to date"
        print(f"\nPackage version {version} is {status}.", flush=True)
    else:
        print(f"\nUpdated package: {previous_version} to {version}.", flush=True)
    if development:
        print(f"Git commit: {commit}", flush=True)
    print(flush=True)
    retry = [*python, "continuous_assurance", "setup", "--refresh"]
    retry_command = powershell_command(retry) if os.name == "nt" else shell_command(retry)
    try:
        result = subprocess.run([*retry, "--format", "json"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, cwd=directory)
        if result.returncode in (0, 2) and not result.stdout:
            raise ValueError("Assistant setup returned no result.")
        if result.stdout and result.returncode in (0, 2):
            report = json.loads(result.stdout)
            render_refresh(report, verbose=options.verbose,
                           package_changed=development or version != previous_version)
        if result.returncode:
            if result.returncode == 2:
                print("\nThe package update is complete. Assistant setup needs attention; "
                      "use the repair instructions above.", file=sys.stderr)
            else:
                failure("Assistant setup did not complete.",
                        "The package update is complete. You do not need to reinstall it.",
                        retry=retry_command, retry_shell="PowerShell" if os.name == "nt" else None)
            return 130 if result.returncode in (-2, 130) else 2
    except (OSError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
        title = "Assistant setup cancelled." if isinstance(exc, KeyboardInterrupt) else "Assistant setup did not complete."
        detail = "The package update is complete. You do not need to reinstall it."
        if not isinstance(exc, KeyboardInterrupt):
            detail += "\n" + str(exc)
        failure(title, detail, retry=retry_command, retry_shell="PowerShell" if os.name == "nt" else None)
        return 130 if isinstance(exc, KeyboardInterrupt) else 2
    return 0
