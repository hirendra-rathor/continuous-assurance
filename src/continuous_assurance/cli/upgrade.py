"""Preview or apply upgrades with this interpreter’s pip and configured package sources."""

from __future__ import annotations

import argparse
from functools import partial
from importlib import metadata, util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from continuous_assurance.private_workspace import create_private_directory, private_directory
from continuous_assurance.process_execution import OutputLimitError, run_bounded
from continuous_assurance.process_executable import git_executable, windows_git_environment
from continuous_assurance.shell_commands import shell_command
from .presentation import ArgumentParser, failure, render_refresh


VERSION_PATTERN = (r"v?(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*"
                   r"(?:[-_.]?(?:alpha|beta|preview|pre|rc|a|b|c)[-_.]?[0-9]*)?"
                   r"(?:(?:-[0-9]+)|(?:[-_.]?(?:post|rev|r)[-_.]?[0-9]*))?"
                   r"(?:[-_.]?dev[-_.]?[0-9]*)?(?:\+[a-z0-9]+(?:[-_.][a-z0-9]+)*)?")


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


def git_source():
    """Use the source published in this installation's package metadata."""
    entries = installed_distribution().metadata.get_all("Project-URL", [])
    source = next((url.strip() for entry in entries
                   for label, separator, url in [entry.partition(",")]
                   if separator and label.strip() == "Source"), None)
    if source is None or not re.fullmatch(r"https://github.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source):
        raise ValueError("Installed package metadata must name a GitHub Source URL. Reinstall the package.")
    return source


def read_origin(recorded):
    if recorded is None:
        return None
    try:
        origin = json.loads(recorded)
        if not isinstance(origin, dict):
            raise ValueError("Expected an origin object")
        return origin
    except ValueError as exc:
        raise ValueError("Cannot read installation metadata.") from exc


def powershell_command(arguments):
    """Render paths, apostrophes and expansion characters literally in PowerShell."""
    quotes = str.maketrans({char: char * 2 for char in "'\u2018\u2019\u201a\u201b"})
    return "& " + " ".join("'" + str(arg).translate(quotes) + "'" for arg in arguments)


def check_installation():
    """Fail before mutation when this command cannot own the installation."""
    if sys.prefix == sys.base_prefix:
        raise ValueError("Run ca upgrade from a virtual environment; system Python cannot be upgraded this way.")
    installed = installed_distribution()
    recorded = installed.read_text("direct_url.json")
    # Distribution.read_text also returns None for some unreadable files.
    if recorded is None and any(path.name == "direct_url.json" and path.parent.name.endswith(".dist-info")
                                for path in installed.files or ()):
        raise ValueError("Cannot read installation metadata.")
    origin = read_origin(recorded)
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
    if "archive_info" in origin or "dir_info" in origin or not isinstance(vcs, dict) or vcs.get("vcs") != "git":
        return None
    commit = vcs.get("commit_id")
    if isinstance(commit, str) and re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", commit):
        return commit
    return None


GIT_CONTEXT = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CONFIG")


def git_environment(executable):
    """Give pip's Git subprocesses the same Git installation as ls-remote."""
    env = {key: value for key, value in os.environ.items() if key not in GIT_CONTEXT}
    if os.name == "nt":
        return windows_git_environment(env, executable, (Path.cwd(),))
    env["PATH"] = os.pathsep.join([str(Path(executable).parent), *os.get_exec_path()])
    return env


def verified_main_commit(source, executable):
    """Select only the advertised main tip before executing any package build.

    Inspect from an empty directory so the caller's checkout cannot rewrite the
    remote URL. POSIX Git keeps the caller's terminal session so it can prompt
    for credentials and leave a credential-cache daemon running after it exits.
    """
    try:
        with private_directory(prefix="ca-upgrade-origin-") as directory:
            result = run_bounded(
                [executable, "ls-remote", "--exit-code", "--refs", "--", source + ".git", "refs/heads/main"],
                cwd=directory, env=git_environment(executable), timeout=30, stdout_limit=1024, stderr_limit=1024 * 1024,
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
    """Keep private index URLs out of verbose output, diagnostics and retained logs."""
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, errors="replace", env=env, cwd=cwd)
    output = (result.stdout or "") + (result.stderr or "")
    output = re.sub(r"(?i)\b[\w+.-]+://\S+", "[URL omitted]", output)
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


def check_pip_settings(pip, directory, env):
    """Reject pip settings that redirect the installation or simulate success."""
    # Keep this inspection on the running interpreter even if pip selects another
    # Python. Never echo or log the configuration, which can contain credentials.
    result = subprocess.run([*pip, "--python=", "config", "list", "--log", os.devnull],
                            env=dict(env, PIP_QUIET="0"), cwd=directory,
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise ValueError("Cannot read pip configuration. Check this environment's pip settings.")
    for line in result.stdout.splitlines():
        name, _, value = line.partition("=")
        section, _, option = name.partition(".")
        if section not in (":env:", "global", "install") or value == "''":
            continue
        if option in ("user", "dry-run", "no-deps") and value.strip("'").lower() in ("0", "false", "no", "off"):
            continue
        if option in ("target", "prefix", "root", "python", "user", "dry-run", "no-deps", "requirement", "editable"):
            raise ValueError(f"Disable pip's --{option} setting to upgrade this virtual environment.")


def install_report(path, *, wheel_requirement=None):
    """Read distribution changes and optionally retain the selected wheel for planning."""
    try:
        report = json.loads(path.read_bytes())
        if report["version"] != "1" or not isinstance(report["install"], list):
            raise ValueError
        changes = {}
        for item in report["install"]:
            name = item["metadata"]["name"]
            version = item["metadata"]["version"]
            if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or not re.fullmatch(VERSION_PATTERN, version, re.I):
                raise ValueError
            name = re.sub(r"[-_.]+", "-", name).lower()
            changes[name] = version
            if name == "continuous-assurance" and wheel_requirement is not None:
                # Keep any signed URL inside the private workspace, out of argv and logs.
                url = item["download_info"]["url"]
                if not re.fullmatch(r"(?:https?|file)://\S+", url):
                    raise ValueError
                wheel_requirement.write_text(f"continuous-assurance @ {url}\n", encoding="utf-8")
        return changes
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ValueError("Cannot read the installation report. Use pip 23 or later.") from exc


def release_plan(run, install, requirement, directory, *, from_git):
    """Resolve dependencies before offering a repair that could replace the toolkit."""
    # pip can accept the installed copy even if every index is offline.
    probe = directory / "wheel.json"
    run([*install, "--dry-run", "--ignore-installed", "--no-deps", "--report", str(probe), requirement])
    # A version pin alone lets pip use a same-version Git build's dependencies.
    # Plan against the wheel itself while retaining installed dependency candidates.
    wheel = directory / "wheel.txt" if from_git else None
    selected = install_report(probe, wheel_requirement=wheel).get("continuous-assurance")
    if not selected:
        raise ValueError("Pip could not find a compatible Continuous Assurance wheel.")
    plan = directory / "plan.json"
    target = ["-r", str(wheel)] if from_git else [requirement]
    run([*install, "--dry-run", "--report", str(plan), *target])
    changes = install_report(plan)
    if from_git:
        changes["continuous-assurance"] = selected
    return selected, changes


def show_preview(previous_version, changes, commit):
    if commit:
        print(f"Would replace Continuous Assurance from Git commit {commit}.")
    elif "continuous-assurance" in changes:
        print(f"Would install continuous-assurance {changes['continuous-assurance']}.")
    elif changes:
        print(f"Package version {previous_version} would stay the same.")
    else:
        print("Package and dependencies are already up to date.")
    for name, version in changes.items():
        if name != "continuous-assurance":
            print(f"Would install dependency: {name} {version}")


def git_repair_launcher(env):
    """Retain Git selection outside the checkout even if the CA package is damaged."""
    script = create_private_directory(prefix="ca-upgrade-repair-") / "pip_repair.py"
    # Inherit pip settings at repair time. Never serialize the user's environment.
    settings = {"PATH": env["PATH"]}
    remove = GIT_CONTEXT
    if os.name == "nt":
        settings["NoDefaultCurrentDirectoryInExePath"] = "1"
        remove += ("GIT_EXEC_PATH",)
    script.write_text(
        "import os, subprocess, sys\n"
        f"os.environ.update({settings!r})\n"
        f"for key in {remove!r}:\n"
        "    os.environ.pop(key, None)\n"
        "config = os.getenv('PIP_CONFIG_FILE')\n"
        "if config and config != os.devnull:\n"
        "    os.environ['PIP_CONFIG_FILE'] = os.path.abspath(config)\n"
        "sys.exit(subprocess.call([sys.executable, '-I', '-m', 'pip', *sys.argv[1:]], "
        "cwd=os.path.dirname(__file__)))\n", encoding="utf-8")
    return [sys.executable, "-I", str(script)]


def recovery_commands(install, requirement, refresh, *, git_env=None, replace=True):
    """Use the same interpreter and pip settings even if ca can no longer start."""
    if git_env is not None:
        try:
            install = [*git_repair_launcher(git_env), *install[install.index("pip") + 1:]]
        except OSError as exc:
            return (f"\n\nCannot prepare the private Git repair command: {exc}\n"
                    f"Free space or restore temporary directory access, then retry ca upgrade --dev. "
                    f"The selected source was {requirement}.")
    commands = [[*install, requirement], refresh]
    if replace:
        commands.insert(0, [*install, "--force-reinstall", "--no-deps", requirement])
    render = powershell_command if os.name == "nt" else shell_command
    shell = " in PowerShell" if os.name == "nt" else ""
    return ("\n\nClose assistant sessions and other processes using this environment. "
            f"Run these commands{shell}, continuing only after each succeeds:\n  "
            + "\n  ".join(render(command) for command in commands))


def main(argv=None):
    parser = ArgumentParser(
        prog="ca upgrade",
        description="Preview or apply updates to this virtual environment.",
        epilog="Package upgrades use this environment's pip configuration. Git installations follow "
               "the main branch of the GitHub repository.\n\n"
               "Before upgrading, finish Design Graph tasks and close assistant sessions and other ca commands using this installation.",
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--version", type=release_version, metavar="VERSION",
                           help="Select a release from the configured package sources.")
    selection.add_argument("--dev", action="store_true", help="Install the development revision from GitHub main.")
    parser.add_argument("--check", action="store_true", help="Preview changes without installing or refreshing assistants.")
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
        development = options.dev or (origin is not None and not options.version)
        if development or origin is not None:
            source = git_source()
            if origin is not None and source_commit(origin, source) is None:
                raise ValueError("Cannot upgrade this installation automatically. Use pip to update the original "
                                 "local or unrecognized source, then run ca setup --refresh.")
        if development:
            executable = git_executable(excluded_roots=(Path.cwd(),))
    except (OSError, ValueError, metadata.PackageNotFoundError) as exc:
        failure("Cannot start the upgrade.", str(exc))
        return 2

    python = [sys.executable, "-I", "-m"]
    refresh = [*python, "continuous_assurance", "setup", "--refresh"]
    pip = [*python, "pip", "--disable-pip-version-check"]
    install = [*pip, "install", "--require-virtualenv"]
    print(f"Package version: {previous_version}", flush=True)
    print(f"Checking the main branch of the GitHub repository:\n  {source}" if development else
          "Checking the package sources configured for pip.", flush=True)
    if options.version:
        print(f"Requested version: {options.version}", flush=True)
    package_started = False
    changes = {}
    commit = None
    try:
        if development:
            commit = verified_main_commit(source, executable)
            requirement = f"continuous-assurance @ git+{source}.git@{commit}"
            env = git_environment(executable)
            if env.get("PIP_CONFIG_FILE") and env["PIP_CONFIG_FILE"] != os.devnull:
                env["PIP_CONFIG_FILE"] = os.path.abspath(env["PIP_CONFIG_FILE"])
            pip_cwd = directory
        else:
            requirement = "continuous-assurance" + (f"=={options.version}" if options.version else "")
            install += ["--upgrade", "--upgrade-strategy", "eager", "--only-binary=:all:"]
            # Let pip interpret relative paths in environment variables and config
            # files exactly as a direct invocation from this directory would.
            env = os.environ.copy()
            pip_cwd = Path.cwd()

        run = partial(run_package_command, cwd=pip_cwd, env=env, verbose=options.verbose)
        if util.find_spec("pip") is None:
            if options.check:
                raise ValueError("Preview requires pip. Run python -m ensurepip --default-pip first.")
            run([*python, "ensurepip", "--default-pip"])
        check_pip_settings(pip, pip_cwd, env)
        report = directory / "install.json"
        if not development:
            selected, changes = release_plan(run, install, requirement, directory, from_git=origin is not None)
            # A no-deps repair must never select a newer wheel that pip rejected
            # during backtracking, or replace the toolkit after a dependency-only failure.
            replacement = changes.get("continuous-assurance")
        elif options.check:
            run([*install, "--dry-run", "--report", str(report), requirement])
            changes = install_report(report)
        if options.check:
            show_preview(previous_version, changes, commit)
            return 0

        if os.name == "nt":
            temp = windows_pip_temp(sys.prefix)
            env.update(TMPDIR=temp, TEMP=temp, TMP=temp)
        package_started = True
        # A Git build and a release can have the same version. Replace only the
        # project when changing source or revision, then let pip handle dependencies.
        if development or origin is not None:
            run([*install, "--force-reinstall", "--no-deps", requirement])
        if development:
            _, replaced_origin = installed_state(directory)
            if source_commit(replaced_origin, source) != commit:
                raise ValueError("The installed package does not match the verified main commit.")
            run([*install, requirement])
        else:
            run([*install, "--report", str(report), requirement])
            changes = install_report(report)
            if origin is not None:
                changes["continuous-assurance"] = selected
        version, current_origin = installed_state(directory)
        if development and source_commit(current_origin, source) != commit:
            raise ValueError("The installed Git commit changed during dependency reconciliation.")
        if not development:
            if options.version and version != selected:
                raise ValueError("Installed version does not match the selected wheel.")
            if version != changes.get("continuous-assurance", previous_version):
                raise ValueError("Installed version does not match pip's installation report.")
            if current_origin is not None:
                raise ValueError("The installed package does not have package-index installation metadata.")
        reported = subprocess.run([*python, "continuous_assurance", "--version"], check=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, cwd=directory).stdout.strip()
        if reported != version:
            raise ValueError("The installed command and package metadata report different versions.")
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        repair = None
        if package_started:
            if development:
                repair = recovery_commands(install, requirement, refresh, git_env=env)
            else:
                target = requirement if options.version or not replacement else f"continuous-assurance=={replacement}"
                repair = recovery_commands(install, target, refresh, replace=bool(replacement))
        return report_failure(exc, options, python, repair)

    if version != previous_version:
        print(f"\nUpdated package: {previous_version} to {version}.")
    elif development or "continuous-assurance" in changes:
        print(f"\nReinstalled package version {version}.")
    elif changes:
        print(f"\nPackage version {version} is unchanged.")
    else:
        print(f"\nPackage version {version} and dependencies are already up to date.")
    if development:
        print(f"Git commit: {commit}")
    else:
        for name, number in changes.items():
            if name != "continuous-assurance":
                print(f"Installed dependency: {name} {number}")
    print(flush=True)
    return refresh_assistants(refresh, directory, options.verbose, development or bool(changes))


def report_failure(exc, options, python, repair):
    cancelled = isinstance(exc, KeyboardInterrupt)
    title = "Upgrade cancelled." if cancelled else "Upgrade did not complete."
    detail = ("Package installation may be incomplete." if repair else
              "The package was not changed.")
    if not cancelled:
        detail += "\n" + str(exc)
    if repair:
        detail += repair
    else:
        retry = ["upgrade"]
        if options.check:
            retry.append("--check")
        if options.dev:
            retry.append("--dev")
        if options.version:
            retry += ["--version", options.version]
        if os.name == "nt":
            detail += "\n\nTo try again, run in PowerShell:\n  " + powershell_command([*python, "continuous_assurance", *retry])
        else:
            detail += "\n\nTo try again:\n  " + shell_command(["ca", *retry])
    failure(title, detail)
    return 130 if cancelled else 2


def refresh_assistants(retry, directory, verbose, changed):
    retry_command = powershell_command(retry) if os.name == "nt" else shell_command(retry)
    try:
        result = subprocess.run([*retry, "--format", "json"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, cwd=directory)
        if result.returncode in (0, 2) and not result.stdout:
            raise ValueError("Assistant setup returned no result.")
        if result.stdout and result.returncode in (0, 2):
            report = json.loads(result.stdout)
            render_refresh(report, verbose=verbose, package_changed=changed)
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
