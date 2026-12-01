"""Observe a selected source directory without reading file contents or Git blobs."""

from pathlib import Path

from ..repository_files import InputError, ToolingConfigurationError, same_path
from ..repository_git import OfflineGitError, checkout_status, run_git

SOURCE_PATHS = ("--", ".")


def git(root, *args, **options):
    return run_git("modeled-source", root, *args, code="corpus.source-revision-invalid",
                   **options)


def observe_checkout(source):
    """Return only facts Git can establish. Missing Git is distinct from a non-Git directory."""
    source = Path(source).resolve(strict=True)
    if not source.is_dir():
        raise InputError("corpus.workspace-root-unavailable", "Supply a source directory. Extract an archive before modeling.")
    try:
        root = Path(git(source, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    except OfflineGitError:
        if any((p / ".git").exists() for p in (source, *source.parents)):
            raise
        return {"kind": "unknown"}
    except ToolingConfigurationError:
        return {"kind": "unknown"}
    except InputError:
        return {"kind": "unknown" if any((p / ".git").exists() for p in (source, *source.parents)) else "non-git"}
    if not same_path(root, source):
        raise InputError("corpus.workspace-input-invalid", f"Selected source {source} is not the Git worktree root {root}; give the source subdirectory as its scope.")
    source = root
    try:
        branch = git(source, "symbolic-ref", "--quiet", "--short", "HEAD").decode().strip()
    except InputError:
        branch = None
    try:
        commit = git(source, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    except InputError:
        commit = None
    return {"kind": "git", "branch": branch, "commit": commit, "dirty": bool(checkout_status(
        lambda *args: git(source, *args), SOURCE_PATHS))}


def admit_source(checkout, *, accept_dirty=False):
    if checkout.get("dirty") and not accept_dirty:
        raise InputError("lifecycle.dirty-consent-required",
            "This Git checkout has uncommitted changes. I can create an assurance model from the files on disk, "
            "including those changes. Git history cannot tell which changes were already modeled, so you cannot "
            "update this model through maintenance later. To update it, you will need to delete it and construct "
            "a new assurance model. Proceed with the uncommitted changes?")
    return {**checkout, **({"dirty_consent": True} if checkout.get("dirty") else {})}


def change_reason(recorded, observed):
    """Branch names identify checkouts. Only an observable source change invalidates unfinished work."""
    if recorded["kind"] == "unknown" or observed["kind"] == "unknown":
        return None
    if recorded["kind"] != observed["kind"]:
        return "The source directory's Git status changed since modeling began."
    if recorded.get("commit") != observed.get("commit"):
        return "The source checkout moved to a different commit during modeling."
    if recorded.get("dirty") != observed.get("dirty"):
        return "The working tree changed between clean and modified during modeling."
    return None
