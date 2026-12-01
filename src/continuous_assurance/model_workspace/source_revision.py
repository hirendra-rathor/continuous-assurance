"""Check the declared modeled-source commit at producer and reader boundaries.

Git status covers the calling source worktree. These checks assume stable inputs
between the two observations.
"""

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from ..repository_git import run_git, checkout_status, fidelity_problems
from ..repository_files import InputError, ToolingConfigurationError, same_path, canonical_directory
from .clone import check_destination, find_clone

FIDELITY_CODES = {
    "index-flags": "corpus.source-index-flags",
    "line-endings": "corpus.source-line-endings",
    "transformation": "corpus.source-transformation",
}


def canonical_repository_url(value):
    """Normalize an available HTTPS identity without inventing an SSH alias host."""
    if not isinstance(value, str):
        return None
    if value.startswith("git@") and ":" in value:
        host, path = value[4:].split(":", 1)
        value = "ssh://git@" + host + "/" + path
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if parsed.scheme not in {"https", "ssh"} or not parsed.hostname:
        return None
    if parsed.scheme == "ssh" and "." not in parsed.hostname:
        return None  # Host aliases need an explicit canonical Repository URL.
    path = parsed.path.lstrip("/").rstrip("/").removesuffix(".git")
    return "https://" + parsed.hostname.lower() + ("/" + path if path else "")


def _git(root, *args, **options):
    return run_git("modeled-source", root, *args, code="corpus.source-revision-invalid", **options)


def _git_root(root):
    return Path(_git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve()


def _head(root):
    return _git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()


@dataclass(frozen=True)
class SourceRevisionGuard:
    source: Path
    model: Path
    commit: str
    model_storage: dict
    external_root: Path | None = None
    verify_fidelity: bool = False

    def verify(self, *, checkout=None):
        """Check binding and status before commit, so a new commit cannot hide edits."""
        try:
            def run(*args, **kwargs):
                return _git(self.source, *args, **kwargs)

            pathspec = ("--", ".")
            if self.verify_fidelity:
                for problem in fidelity_problems(run, pathspec):
                    raise InputError(FIDELITY_CODES[problem.code], "The source checkout " + problem.message)
            # An earlier observation cannot hide a deletion before this guard.
            status = (checkout is not None and checkout["dirty"]) or checkout_status(run, pathspec)
            if status:
                raise InputError("corpus.source-dirty",
                                 "The source checkout has staged, unstaged, conflicted, deleted, or untracked changes "
                                 "in the source worktree. Commit or resolve them before validating or loading.")
            if run("rev-parse", "--verify", "HEAD^{commit}").decode().strip() != self.commit:
                raise ValueError("source HEAD does not match the declared modeled-source commit; "
                                 "select the matching local checkout or reconcile and validate the model for this commit")
            if self.external_root is not None and _head(self.external_root) != self.model_storage["base_commit"]:
                raise ValueError("external model HEAD changed during the operation; keep the checkout stable and retry")
        except (InputError, ToolingConfigurationError):
            raise
        except (OSError, RuntimeError, ValueError) as exc:
            raise InputError("corpus.source-revision-invalid", f"Cannot accept source basis: {exc}.") from exc


def bind_source_revision(source: Path, model: Path, revision: dict, *, verify_fidelity=False, checkout=None) -> SourceRevisionGuard:
    """Bind one source checkout and distinguish local output from external storage."""
    try:
        source, model = Path(source).resolve(strict=True), canonical_directory(model)
        actual = _git_root(source)
        if not same_path(actual, source):
            raise ValueError(f"selected source {source} is not the Git worktree root {actual}")
        source = actual
        check_destination(source, model, clone=find_clone(source))
        model_clone = find_clone(model)
        external = model_clone.source if model_clone else None
        storage = {"kind": "local"}
        if external is not None:
            storage = {"kind": "external-git", "base_commit": _head(external),
                       "path": model.relative_to(external).as_posix()}
        guard = SourceRevisionGuard(source, model, revision["commit"], storage, external, verify_fidelity)
        guard.verify(checkout=checkout)
        return guard
    except (InputError, ToolingConfigurationError):
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise InputError("corpus.source-revision-invalid", f"Cannot bind modeled source: {exc}.") from exc
