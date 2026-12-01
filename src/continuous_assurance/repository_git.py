"""Read local Git metadata without selecting a caller's source or storage policy."""

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
import subprocess

from .private_workspace import private_directory
from .process_executable import git_executable, windows_git_environment
from .process_execution import OutputLimitError, run_bounded
from .repository_files import InputError, ToolingConfigurationError, same_path

CHECKOUT_CONFIG = ("core.fsmonitor=false", "core.untrackedCache=false", f"core.hooksPath={os.devnull}")
# Object paths must preserve committed bytes. Live checkout admission retains
# Git's platform normalization so an NFC index can match NFD directory entries.
OBJECT_CONFIG = (*CHECKOUT_CONFIG, "core.precomposeUnicode=false")
GIT_TIMEOUT_SECONDS = 30
GIT_STDOUT_BYTES = 32 * 1024 * 1024
GIT_STDERR_BYTES = 1024 * 1024
GIT_CHECKOUT_LIMIT = 1024


def git_environment(*, isolate_configuration: bool = False) -> dict[str, str]:
    """Remove ambient repository overrides and disable optional writes/fetches."""
    # os.environ folds Windows keys to uppercase, including mixed-case Git overrides.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    if isolate_configuration:
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_ATTR_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")
    return env


class OfflineGitError(ToolingConfigurationError):
    """The installed Git could not establish local-only object reads."""


@lru_cache(maxsize=32)
def _check_offline_git(executable, identity, excluded_roots):
    # The executable identity invalidates the result when an installation changes.
    env = git_environment(isolate_configuration=True)
    if os.name == "nt":
        env = windows_git_environment(env, executable, excluded_roots)
    with private_directory(prefix="ca-git-check-") as directory:
        def probe(*args, data=None):
            return run_bounded([executable, *args], input=data, cwd=directory, env=env,
                               timeout=5, stdout_limit=8192, stderr_limit=8192)

        try:
            version = probe("--no-lazy-fetch", "--version")
            if version.returncode == 0 and version.stdout.startswith(b"git version "):
                return
            # Security updates for older Git implemented the environment guard
            # before their release lines gained the command-line option. Ask an
            # empty private repository for an absent object. Its sole remote is
            # local and all transports are disabled throughout the check.
            if probe("init", "--bare", "--template=", ".").returncode == 0:
                oid = b"1" * 40
                result = probe("-c", "remote.probe.promisor=true", "-c", "remote.probe.url=.",
                               "cat-file", "--batch-check", data=oid + b"\n")
                if (result.returncode == 0 and result.stdout.splitlines() == [oid + b" missing"]
                        and b"lazy fetching disabled" in result.stderr):
                    return
        except (subprocess.TimeoutExpired, OutputLimitError) as exc:
            raise OfflineGitError(f"Could not check local-only reads with Git at {executable}: {exc}") from exc
    raise OfflineGitError(f"Git at {executable} cannot confirm local-only object reads. "
                          "Install Git with --no-lazy-fetch or its GIT_NO_LAZY_FETCH security backport.")


def offline_git_executable(*, excluded_roots=()):
    """Check the installed Git in private storage before giving it a checkout."""
    executable = git_executable(excluded_roots=excluded_roots)
    info = os.stat(executable)
    _check_offline_git(executable, (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns), excluded_roots)
    return executable


def git_error(stderr: bytes) -> str:
    """Retain a bounded, printable first diagnostic line from a Git process."""
    lines = stderr.decode("utf-8", errors="replace").splitlines()
    return "".join(c if c.isprintable() else " " for c in lines[0])[:300] if lines else "No error output."


def run_checkout_git(root, arguments, *, env, **options):
    """Launch installed Git in place, selecting the modeled checkout by absolute path."""
    root = root.resolve()
    command = ["-C", str(root), *arguments]
    if os.name != "nt":
        return run_bounded([offline_git_executable(), *command], env=env, **options)
    roots = (Path.cwd(), root)
    executable = offline_git_executable(excluded_roots=roots)
    with private_directory(prefix="ca-git-") as cwd:
        return run_bounded([executable, *command], cwd=cwd,
                           env=windows_git_environment(env, executable, roots), **options)


def _bounded_git(root, command, input):
    try:
        return run_checkout_git(root, command, input=input, env=git_environment(), timeout=GIT_TIMEOUT_SECONDS,
                                stdout_limit=GIT_STDOUT_BYTES, stderr_limit=GIT_STDERR_BYTES)
    except OutputLimitError as exc:
        raise InputError("corpus.input-limit-exceeded", "Git input inventory exceeds the supported output limit.") from exc


def run_git(identity: str, root: Path, *args: str, code: str,
            input: bytes | None = None, config: tuple[str, ...] = CHECKOUT_CONFIG) -> bytes:
    """Inspect one checkout without environment overrides, lazy fetch, or locks."""
    from .file_boundary import require_unbounded_git
    require_unbounded_git()
    # Even status refreshes the index through clean/process filters. Keep this
    # gate at the common execution boundary, including callers without fidelity
    # requirements, and inspect initialized submodules before Git recurses.
    if args[0] in {"status", "diff", "diff-files", "diff-index", "update-index"}:
        preflight_checkout(identity, root, code=code)
    if args[0] in {"diff", "diff-files", "diff-index"}:
        args = (args[0], "--no-ext-diff", "--no-textconv", *args[1:])
    try:
        result = _bounded_git(
            root, ["--no-replace-objects", *(part for setting in config for part in ("-c", setting)), *args], input,
        )
    except OSError as exc:
        raise ToolingConfigurationError(f"Cannot execute Git to inspect local inputs: {exc}.") from exc
    except subprocess.TimeoutExpired as exc:
        raise InputError(code, f"Git {args[0]} timed out after {GIT_TIMEOUT_SECONDS} seconds while inspecting {identity} at {root}.") from exc
    if result.returncode:
        raise InputError(code, f"Git {args[0]} failed while inspecting {identity} at {root}: {git_error(result.stderr)}")
    return result.stdout


def preflight_checkout(identity: str, root: Path, *, code: str):
    """Reject executable filters before inspecting working files in any checkout.

    These metadata commands do not invoke content filters. All indexed paths
    are checked, even when the later status has exclusions: index refresh is a
    checkout operation. Submodules remain supported but may not delegate this
    check to Git's implicit recursive status. Inputs must remain stable through
    the operation, as for the existing checkout-fidelity checks.
    """
    pending = [root.resolve()]
    seen: set[Path] = set()
    while pending:
        if len(seen) >= GIT_CHECKOUT_LIMIT:
            raise InputError("corpus.input-limit-exceeded",
                             f"Git preflight exceeds the supported checkout count ({GIT_CHECKOUT_LIMIT}).")
        checkout = pending.pop()
        if checkout in seen:
            raise InputError(code, "Cyclic submodule checkout metadata is unsupported.")
        seen.add(checkout)

        def inspect(*arguments, _checkout=checkout, **kwargs):
            return run_git(identity, _checkout, *arguments, code=code, **kwargs)

        actual = Path(os.fsdecode(inspect("rev-parse", "--show-toplevel").rstrip(b"\n")))
        if not same_path(actual, checkout):
            raise InputError(code, "Git metadata redirects the worktree root outside the inspected checkout.")
        paths = []
        for entry in inspect("ls-files", "--stage", "-z").split(b"\0"):
            if not entry:
                continue
            metadata, path = entry.split(b"\t", 1)
            paths.append(path)
            if metadata.split()[0] == b"160000":
                child = checkout / os.fsdecode(path)
                resolved = child.resolve()
                if not resolved.is_relative_to(checkout) or resolved == checkout or child.is_symlink():
                    raise InputError(code, "Submodule checkouts must remain inside their parent checkout.")
                # An uninitialized gitlink has no working files for Git to inspect.
                if (child / ".git").exists():
                    pending.append(resolved)
        if paths:
            attributes = inspect("check-attr", "-z", "--stdin", "filter",
                                 input=b"\0".join(paths) + b"\0").split(b"\0")
            for path, _, value in zip(attributes[::3], attributes[1::3], attributes[2::3], strict=False):
                if value not in {b"unspecified", b"unset"}:
                    raise InputError("corpus.source-transformation",
                                     f"Checkout {checkout} configures filter transformations at {os.fsdecode(path)!r}. "
                                     "Use a checkout without content filters.")


def checkout_status(run, pathspec=()):
    """Return NUL-delimited status, including all nonignored additions and submodules."""
    return run("status", "--porcelain=v1", "-z", "--untracked-files=all",
               "--ignored=no", "--ignore-submodules=none", "--no-renames", *pathspec)


def status_paths(status):
    """Summarize the paths from checkout_status without unbounded diagnostics."""
    paths = [os.fsdecode(entry[3:]) for entry in status.split(b"\0") if entry]
    shown = ", ".join(repr(path[:160]) for path in paths[:5])
    return shown + (f" (and {len(paths) - 5} more)" if len(paths) > 5 else "")


@dataclass(frozen=True)
class FidelityProblem:
    code: str
    message: str


def fidelity_problems(run, pathspec=()):
    """Yield unsupported index flags and checkout transformations in one batch.

    Callers may stop at the first problem or aggregate all usable observations.
    Exclusions belong to the caller and apply to both index and attribute reads.
    """
    paths = []
    for entry in run("ls-files", "-v", "--stage", "--eol", "-z", *pathspec).split(b"\0"):
        if not entry:
            continue
        metadata, endings, path = entry.split(b"\t", 2)
        flag, mode, *_ = metadata.split()
        index_eol, worktree_eol, *_ = endings.split()
        if flag.islower() or flag == b"S":
            yield FidelityProblem(
                "index-flags", f"uses assume-unchanged or skip-worktree at {os.fsdecode(path)!r}. "
                "Clear those index flags and retry.",
            )
        if mode == b"120000" and worktree_eol[2:]:
            yield FidelityProblem(
                "transformation", f"checks out the symbolic link at {os.fsdecode(path)!r} as a regular file. "
                "Use a checkout that preserves symbolic links.",
            )
        elif index_eol[2:] and worktree_eol[2:] and index_eol[2:] != worktree_eol[2:]:
            yield FidelityProblem(
                "line-endings", f"has different committed and working-tree line endings at {os.fsdecode(path)!r}. "
                "Use a checkout with unconverted bytes.",
            )
        paths.append(path)
    if paths:
        attributes = run("check-attr", "-z", "--stdin", "filter", "ident", "working-tree-encoding",
                         input=b"\0".join(paths) + b"\0").split(b"\0")
        # NUL-terminated output leaves an unmatched empty field after the triples.
        for path, attribute, value in zip(attributes[::3], attributes[1::3], attributes[2::3], strict=False):
            if value not in {b"unspecified", b"unset"}:
                yield FidelityProblem(
                    "transformation", f"configures {attribute.decode('ascii')} transformations at {os.fsdecode(path)!r}. "
                    "Use a checkout with unconverted bytes.",
                )


def revision_distance(run, baseline, head):
    """Count commits unique to each side of an available local history."""
    behind, ahead = map(int, run("rev-list", "--left-right", "--count", baseline + "..." + head).split())
    state = "diverged" if ahead and behind else "ahead" if ahead else "behind" if behind else "equal"
    return state, ahead, behind
