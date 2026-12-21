#!/bin/sh
# Bootstrap the persistent runtime without requiring a source checkout.
set -eu

fail() {
    printf 'Continuous Assurance installer: %s\n' "$*" >&2
    exit 1
}

verified_main_commit() {
    # Match the runtime preflight without requiring an installed package. An
    # empty working directory excludes repository-local URL rewrites.
    "$ca_python" -I -c '
import os, re, shutil, subprocess, sys, tempfile
environment = {key: value for key, value in os.environ.items()
               if key not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_CONFIG"}}
try:
    with tempfile.TemporaryDirectory(prefix="ca-install-origin-", dir="/tmp") as directory:
        git = shutil.which("git")
        if git is None or not os.path.isabs(git):
            sys.exit("Put an installed Git on an absolute PATH outside the project.")
        output = subprocess.run([git, "ls-remote", "--exit-code", "--refs", "--", sys.argv[1], "refs/heads/main"],
            cwd=directory, env=environment, check=True, capture_output=True, text=True,
            stdin=subprocess.DEVNULL, timeout=30).stdout
    match = re.fullmatch(r"([0-9a-fA-F]{40}|[0-9a-fA-F]{64})\trefs/heads/main\n?", output)
    if match is None:
        raise ValueError("Expected exactly one main branch commit.")
except (OSError, ValueError, subprocess.SubprocessError) as exc:
    sys.exit(f"Cannot verify the main branch of the GitHub repository before installation: {exc}")
print(match[1].lower())
' "$ca_repository"
}

install_package() {
    "$ca_python" -I - "$ca_index" "$ca_version" "$ca_repository" "$ca_commit" "$ca_verbose" <<'PY'
import json, os, shlex, subprocess, sys, tempfile
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

index, requested, repository, commit, verbose = sys.argv[1:]
project = "continuous-assurance"
cli = Path(sys.executable).with_name("ca")

# Build subprocesses inherit the environment even when pip uses --isolated.
env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PIP_")}
env["PIP_CONFIG_FILE"] = os.devnull


def existing_installation():
    try:
        package = distribution(project)
        recorded = package.read_text("direct_url.json")
        origin = json.loads(recorded) if recorded is not None else {}
        if not isinstance(origin, dict):
            raise ValueError("Expected an origin object")
    except PackageNotFoundError:
        return None, False
    except ValueError:
        sys.exit("Cannot read installation metadata. Select another CA_RUNTIME.")
    directory = origin.get("dir_info")
    if isinstance(directory, dict) and directory.get("editable"):
        sys.exit("Editable Continuous Assurance installation. Select another CA_RUNTIME.")
    return package.version, recorded is not None


def install(*args):
    command = [sys.executable, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
               "--no-input", "install", "--require-virtualenv", "--index-url", index, *args]
    try:
        with tempfile.TemporaryDirectory(prefix="ca-install-", dir="/tmp") as cwd:
            result = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, errors="replace")
    except KeyboardInterrupt:
        sys.exit("Installation cancelled. Rerun the installer with the same options to complete it.")
    output = result.stdout + result.stderr
    if verbose == "true":
        print(output, end="", file=sys.stderr)
    if result.returncode:
        with tempfile.NamedTemporaryFile(mode="w", prefix="ca-install-", suffix=".log", delete=False) as log:
            log.write(shlex.join(command) + "\n" + output)
        if verbose != "true":
            # pip can report a connection error as a warning before "no matching distribution".
            diagnostics = [line.strip() for line in output.splitlines()
                           if line.lstrip().startswith(("WARNING:", "ERROR:"))]
            print("\n".join(diagnostics[-4:]) or "Package installation failed.", file=sys.stderr)
        print("Details: " + log.name, file=sys.stderr)
        if "--dry-run" in args:
            sys.exit("pip could not select a compatible stable release from PyPI. "
                     "Check index access and wheel compatibility before retrying.")
        sys.exit("The environment may have changed. Correct the reported error and rerun the installer.")
    return result.stdout


def verify_commit():
    origin = json.loads(distribution(project).read_text("direct_url.json") or "{}")
    vcs = origin.get("vcs_info", {})
    if (origin.get("url") not in (repository, repository.removesuffix(".git"))
            or vcs.get("vcs") != "git" or vcs.get("commit_id") != commit):
        sys.exit("The installed package does not match the verified main commit.")


def startup_error(version):
    try:
        result = subprocess.run([cli, "--version"], capture_output=True, text=True, errors="replace")
    except OSError as exc:
        return f"Cannot start ca --version. {exc}"
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        return f"ca --version exited with status {result.returncode}.\n{detail}".rstrip()
    if result.stdout.strip() != version:
        return f"ca --version reported {result.stdout.strip()!r}. Expected {version}."
    return None


def install_release(current, direct):
    try:
        from packaging.version import Version
    except ImportError:
        from pip._vendor.packaging.version import Version

    wheels = "--only-binary=:all:"
    if requested:
        selected = Version(requested)
    else:
        # Some pip versions fall back to a prerelease when no stable wheel exists.
        # Ask pip independently of installed packages, then pin its choice.
        report = install(wheels, "--dry-run", "--ignore-installed", "--no-deps",
                         "--quiet", "--report", "-", project)
        selected = Version(json.loads(report)["install"][0]["metadata"]["version"])
        if selected.is_prerelease:
            sys.exit("No compatible stable release is available on PyPI. "
                     f"Use --version {selected} to install this prerelease or --dev for GitHub main.")
        if current and not direct and Version(current) > selected:
            sys.exit(f"Installed release {current} is newer than the latest stable release {selected}. "
                     f"Use --version {selected} to install it explicitly.")

    requirement = f"{project}=={selected}"
    if current and Version(current) == selected and (direct or startup_error(current)):
        # pip otherwise keeps same-version Git builds and broken launchers.
        print(f"Reinstalling Continuous Assurance {selected}.", flush=True)
        install(wheels, "--force-reinstall", "--no-deps", requirement)
    install(wheels, requirement)
    installed = distribution(project)
    if Version(installed.version) != selected or installed.read_text("direct_url.json") is not None:
        sys.exit("The installed package does not match the selected PyPI release.")


current, direct = existing_installation()
if subprocess.call([sys.executable, "-I", "-m", "pip", "--version"], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL):
    if subprocess.call([sys.executable, "-I", "-m", "ensurepip", "--default-pip"], env=env):
        sys.exit("Could not prepare pip. Check ensurepip support (python3-venv on Debian/Ubuntu) "
                 "and rerun the installer with the same CA_RUNTIME.")
if commit:
    print(f"GitHub repository: {repository.removesuffix('.git')}\nBranch: main\nGit commit: {commit}", flush=True)
    requirement = f"{project} @ git+{repository}@{commit}"
    install("--force-reinstall", "--no-deps", requirement)
    verify_commit()
    install(requirement)
    verify_commit()
else:
    print(f"Package index: {index}", flush=True)
    install_release(current, direct)
version = distribution(project).version
if error := startup_error(version):
    sys.exit(error)
print(f"Installed Continuous Assurance {version}.")
print("\nInstallation complete. To use ca in this terminal, run:")
print(". " + shlex.quote(str(cli.with_name("activate"))))
PY
}

main() {
    # Kept in parity with project.urls.Source by the packaging contract tests.
    ca_repository=https://github.com/hirendra-rathor/continuous-assurance.git
    ca_index=https://pypi.org/simple/
    ca_commit=
    ca_verbose=false
    ca_dev=false
    ca_version=
    ca_version_set=false
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --verbose) ca_verbose=true; shift ;;
            --dev) ca_dev=true; shift ;;
            --version)
                [ "$#" -ge 2 ] || fail '--version requires a package version.'
                ca_version=$2
                ca_version_set=true
                shift 2
                ;;
            --help|-h)
                cat <<'EOF'
Install Continuous Assurance

Usage: sh install.sh [--version VERSION | --dev] [--verbose]

Install the package, including Design Graph skills and the MCP server.
By default, pip installs the latest compatible stable release from PyPI.
Release installations require wheels for the package and its dependencies.

Options
  --version VERSION  Install a published version, including a prerelease
  --dev              Install from the main branch of the GitHub repository
  --verbose          Show detailed package installer output
  -h, --help         Show help

Environment
  CA_RUNTIME  Installation directory
              (default: ~/.virtualenvs/continuous-assurance)
  CA_PYTHON   Python 3.11 or newer (default: python3)
EOF
                return
                ;;
            *) fail "Unknown argument: $1. Use --help for options." ;;
        esac
    done
    if [ "$ca_dev" = true ] && [ "$ca_version_set" = true ]; then
        fail '--dev and --version cannot be used together.'
    fi
    ca_python=${CA_PYTHON:-python3}
    ca_runtime=${CA_RUNTIME:-${HOME:?Set HOME or CA_RUNTIME}/.virtualenvs/continuous-assurance}
    if [ "$ca_dev" = true ]; then
        command -v git >/dev/null 2>&1 || fail 'Git is required for --dev. Install Git and retry.'
    fi
    command -v "$ca_python" >/dev/null 2>&1 || fail 'Python is required. Set CA_PYTHON to a Python 3.11+ interpreter.'
    "$ca_python" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
        fail 'Python 3.11 or newer is required. Select it with CA_PYTHON.'
    if [ "$ca_version_set" = true ]; then
        "$ca_python" -I -c '
import re, sys
pattern = r"v?(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*(?:[-_.]?(?:alpha|beta|preview|pre|rc|a|b|c)[-_.]?[0-9]*)?(?:(?:-[0-9]+)|(?:[-_.]?(?:post|rev|r)[-_.]?[0-9]*))?(?:[-_.]?dev[-_.]?[0-9]*)?(?:\+[a-z0-9]+(?:[-_.][a-z0-9]+)*)?"
if not re.fullmatch(pattern, sys.argv[1], re.IGNORECASE):
    sys.exit("Use one package version, such as 0.11.0 or 0.11.0rc1.")
' "$ca_version" || fail 'Invalid --version.'
    fi
    if [ "$ca_dev" = true ]; then
        # pip also dispatches Git and its helpers. Give every child the same
        # absolute search path, independent of its later repository directory.
        ca_python=$("$ca_python" -I -c 'import sys; print(sys.executable)')
        PATH=$("$ca_python" -I -c '
import os, shutil, sys
from pathlib import Path
root = Path.cwd()
search = os.pathsep.join(str(path) for entry in os.get_exec_path()
                        if (path := Path(entry)).is_absolute() and ".." not in path.parts
                        and not path.is_relative_to(root) and not path.resolve().is_relative_to(root))
if not search or shutil.which("git", path=search) is None:
    sys.exit("Git on PATH is inside the current source directory or lacks an absolute search path. "
             "Run from an empty directory that does not contain the installed tools, "
             "or put Git on an absolute PATH outside the source directory.")
print(search)
')
        export PATH
        ca_commit=$(verified_main_commit) || fail 'Cannot verify the main branch of the GitHub repository; no package installation was attempted.'
    fi
    ca_runtime=$("$ca_python" -I -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$ca_runtime")
    # pip's shell launchers double-quote interpreter paths without escaping
    # expansion characters. Reject paths that could break or execute that text.
    case "$ca_runtime" in
        *'$'*|*'`'*|*'"'*|*'\'*) fail 'Select a CA_RUNTIME without dollar signs, backticks, double quotes, or backslashes; pip launchers cannot safely represent that path.' ;;
    esac

    if [ -e "$ca_runtime" ] || [ -L "$ca_runtime" ]; then
        [ -f "$ca_runtime/pyvenv.cfg" ] ||
            fail "Destination is not a usable virtual environment: $ca_runtime. Select a different CA_RUNTIME."
        [ -x "$ca_runtime/bin/python" ] ||
            fail "The environment's Python is missing or not executable: $ca_runtime/bin/python. Its base Python may have been removed. Restore the base interpreter, or move this environment aside and rerun the installer with the same CA_RUNTIME to recreate it."
    else
        printf 'Creating virtual environment: %s\n' "$ca_runtime"
        # Finish creating the activation scripts before the retryable ensurepip step.
        "$ca_python" -I -m venv --without-pip "$ca_runtime" ||
            fail "Could not create $ca_runtime. Check venv support and retry with an unused CA_RUNTIME."
    fi
    ca_python=$ca_runtime/bin/python
    "$ca_python" -I -c '
import sys
from pathlib import Path
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != Path(sys.argv[1]).resolve() or sys.version_info < (3, 11):
    sys.exit("Expected a Python 3.11+ virtual environment at " + sys.argv[1])
' "$ca_runtime" || fail 'The selected environment cannot be used.'
    [ -r "$ca_runtime/bin/activate" ] || fail "Missing activation script in $ca_runtime/bin. Restore it or select another CA_RUNTIME."
    install_package
    printf '\nConfigure the assistant you use:\n\n  Claude Code:\n    ca setup --assistant claude\n\n  Codex:\n    ca setup --assistant codex\n\nYou can configure both.\n'
}

# Keep execution after the complete function body when this file is piped to sh.
main "$@"
