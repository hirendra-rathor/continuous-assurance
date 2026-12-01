#!/bin/sh
# Bootstrap the persistent runtime without requiring a source checkout.
set -eu

fail() {
    printf 'Continuous Assurance installer: %s\n' "$*" >&2
    exit 1
}

installed_commit() {
    "$ca_python" -I -c '
import json, re, sys
from importlib.metadata import distribution
origin = json.loads(distribution("continuous-assurance").read_text("direct_url.json") or "{}")
if not isinstance(origin, dict) or origin.get("url") not in (sys.argv[1], sys.argv[1].removesuffix(".git")):
    sys.exit("The installed package has no Git origin in the selected repository.")
vcs = origin.get("vcs_info", {}) if isinstance(origin, dict) else {}
commit = vcs.get("commit_id") if isinstance(vcs, dict) and vcs.get("vcs") == "git" else None
if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", commit):
    sys.exit("The installed package has no valid Git commit in direct_url.json.")
print(commit)
' "$ca_repository"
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

pip_install() {
    # Build-dependency subprocesses also inherit this environment; --isolated
    # alone only controls the outer pip invocation.
    "$ca_python" -I -c '
import os, shlex, subprocess, sys, tempfile
environment = {key: value for key, value in os.environ.items() if not key.startswith("PIP_")}
environment["PIP_CONFIG_FILE"] = os.devnull
command = [sys.executable, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
    "install", "--require-virtualenv", "--index-url", *sys.argv[2:]]
try:
    with tempfile.TemporaryDirectory(prefix="ca-install-pip-", dir="/tmp") as cwd:
        result = subprocess.run(command, cwd=cwd, env=environment, capture_output=True, text=True)
except KeyboardInterrupt:
    sys.exit("Installation cancelled; rerun the installer with the same options to complete it.")
output = result.stdout + result.stderr
if sys.argv[1] == "true":
    print(output, end="", file=sys.stderr)
if result.returncode:
    with tempfile.NamedTemporaryFile(mode="w", prefix="ca-install-", suffix=".log", delete=False) as log:
        log.write(shlex.join(command) + "\n" + output)
    errors = [line.strip() for line in output.splitlines() if line.lstrip().startswith("ERROR:")]
    print("\n".join(errors[-3:]) or "Package installation failed.", file=sys.stderr)
    print("Details: " + log.name, file=sys.stderr)
sys.exit(result.returncode)
' "$ca_verbose" "$ca_index" "$@" </dev/null
}

install_release() {
    # The script can be piped to sh. Its digest binds the companion Python
    # program to this bootstrap even if main advances between the two reads.
    "$ca_python" -I -c '
import hashlib, os, pathlib, ssl, subprocess, sys, tempfile, urllib.request
url, expected, target, version, verbose = sys.argv[1:]
try:
    with tempfile.TemporaryDirectory(prefix="ca-install-", dir="/tmp") as working:
        directory = pathlib.Path(working)
        with urllib.request.urlopen(url, timeout=30) as response:
            if response.geturl() != url:
                sys.exit("Unexpected redirect from the installer source.")
            content = response.read(128 * 1024)
        if hashlib.sha256(content).hexdigest() != expected:
            sys.exit("Installer companion hash differs. Download the installer again from the project repository.")
        helper = directory / "managed_release.py"
        helper.write_bytes(content)
        args = [sys.executable, "-I", str(helper), target]
        if version:
            args.extend(["--version", version])
        if verbose == "true":
            args.append("--verbose")
        sys.exit(subprocess.call(args, cwd=directory, stdin=subprocess.DEVNULL))
except OSError as exc:
    if isinstance(getattr(exc, "reason", exc), ssl.SSLCertVerificationError):
        sys.exit("Cannot verify the installer source TLS certificate. Install this interpreter CA certificates "
                 "(Install Certificates.command for python.org macOS Python), or set SSL_CERT_FILE "
                 "to an approved CA bundle and retry.")
    sys.exit("Cannot read the protected installer source. " + str(exc))
' "$ca_helper_url" "$ca_helper_sha256" "$ca_runtime/bin/python" "$ca_version" "$ca_verbose"
}

main() {
    # Kept in parity with project.urls.Source by the packaging contract tests.
    ca_repository=https://github.com/hirendra-rathor/continuous-assurance.git
    ca_index=https://pypi.org/simple/
    ca_helper_url=https://raw.githubusercontent.com/hirendra-rathor/continuous-assurance/refs/heads/main/src/continuous_assurance/managed_release.py
    ca_helper_sha256=8a07e9ec17699a81a977af99a553b616aaa7d642345dfb0fe3fdf4357e9caf63
    ca_verbose=false
    ca_dev=false
    ca_version=
    ca_version_set=false
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --verbose)
                ca_verbose=true
                shift
                ;;
            --dev)
                ca_dev=true
                shift
                ;;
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
The default source is the stable release approved in the project repository.
The installer verifies its project and dependency wheels from PyPI.

Options
  --version VERSION  Install a specific published release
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
    elif [ "$ca_dev" = true ]; then
        printf 'Creating virtual environment: %s\n' "$ca_runtime"
        "$ca_python" -I -m venv "$ca_runtime" ||
            fail "Could not create the environment. Install Python's venv support and retry with an unused CA_RUNTIME."
    fi
    if [ -x "$ca_runtime/bin/python" ]; then
        ca_python=$ca_runtime/bin/python
        "$ca_python" -I -c '
import json, sys
from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != Path(sys.argv[1]).resolve() or sys.version_info < (3, 11):
    sys.exit("Expected a Python 3.11+ virtual environment at " + sys.argv[1])
try:
    installed = distribution("continuous-assurance")
except PackageNotFoundError:
    pass
else:
    recorded = installed.read_text("direct_url.json")
    try:
        origin = json.loads(recorded) if recorded is not None else None
        if recorded is not None and not isinstance(origin, dict):
            raise ValueError("Expected an origin object")
    except ValueError:
        sys.exit("Cannot read installation metadata; select a separate CA_RUNTIME.")
    directory = (origin or {}).get("dir_info")
    if isinstance(directory, dict) and directory.get("editable"):
        sys.exit("Editable Continuous Assurance installation; select a separate CA_RUNTIME.")
    vcs = (origin or {}).get("vcs_info")
    dev = (isinstance(vcs, dict) and vcs.get("vcs") == "git"
           and origin.get("url") in (sys.argv[3], sys.argv[3].removesuffix(".git")))
    if (sys.argv[2] == "true" and not dev) or (sys.argv[2] == "false" and origin is not None):
        sys.exit("This environment uses a different installation source. Use ca upgrade, or select a separate CA_RUNTIME.")
' "$ca_runtime" "$ca_dev" "$ca_repository" || fail 'The selected environment cannot be used.'
    fi

    if [ "$ca_dev" = true ] && ! "$ca_python" -I -m pip --version >/dev/null 2>&1; then
        "$ca_python" -I -m ensurepip --default-pip || fail 'Could not prepare pip in the selected environment.'
    fi
    if [ "$ca_dev" = true ]; then
        printf 'GitHub repository: %s\nBranch: main\n' "${ca_repository%.git}"
        # Both package builds use the main commit verified before installation.
        pip_install --force-reinstall --no-deps "continuous-assurance @ git+$ca_repository@$ca_commit" ||
            fail 'Installation failed; the environment may have changed. Correct the reported error and rerun the installer with --dev.'
        [ "$(installed_commit)" = "$ca_commit" ] || fail 'The installed package does not match the verified main commit.'
        pip_install "continuous-assurance @ git+$ca_repository@$ca_commit" ||
            fail 'Dependency installation failed; the environment may have changed. Correct the reported error and rerun the installer with --dev.'
    else
        printf 'Package index: %s\n' "$ca_index"
        install_release || fail 'Correct the reported error and rerun the installer. For offline recovery, install a maintainer-verified wheel in a separate environment.'
        ca_python=$ca_runtime/bin/python
    fi
    ca_installed_version=$("$ca_python" -I -c '
from importlib.metadata import distribution
import sys
d = distribution("continuous-assurance")
if sys.argv[1] == "false" and d.read_text("direct_url.json") is not None:
    sys.exit("The installed package does not have package-index installation metadata.")
print(d.version)
' "$ca_dev") || fail 'Cannot verify the installed package.'
    ca_reported_version=$("$ca_runtime/bin/ca" --version) || fail 'The installed command could not start.'
    [ "$ca_installed_version" = "$ca_reported_version" ] || fail 'The installed command and package metadata report different versions.'
    if [ "$ca_dev" = true ]; then
        [ "$(installed_commit)" = "$ca_commit" ] || fail 'The installed Git commit changed during dependency reconciliation.'
        printf 'Installed Continuous Assurance %s.\nGitHub repository: %s\nGit commit: %s\n' "$ca_installed_version" "${ca_repository%.git}" "$ca_commit"
    else
        printf 'Installed Continuous Assurance %s.\nPackage index: %s\n' "$ca_installed_version" "$ca_index"
    fi
    printf '\nInstallation complete. To use ca in this terminal, run:\n'
    "$ca_python" -I -c 'import shlex,sys; print(". " + shlex.quote(sys.argv[1] + "/bin/activate"))' "$ca_runtime"
    printf '\nConfigure the assistant you use:\n\n  Claude Code:\n    ca setup --assistant claude\n\n  Codex:\n    ca setup --assistant codex\n\nYou can configure both.\n'
}

# Keep execution after the complete function body when this file is piped to sh.
main "$@"
