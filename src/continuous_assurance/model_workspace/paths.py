"""Resolve preparation boundaries and create only missing workspace content."""

import os
from pathlib import Path

from ..repository_files import InputError, atomic_write_at, checked_path, canonical_directory, path_within, same_path


ROLES = ("model", "construction", "review", "validation")


def _directory(path: Path, label: str) -> Path:
    try:
        from ..file_boundary import bounded, open_directory
        # Candidate resolution inspects link metadata. Bounded acquisition must
        # not enumerate unrelated ancestor directories to normalize spelling.
        resolved = path.resolve(strict=True) if bounded() else canonical_directory(path)
        if bounded():
            descriptor = open_directory(resolved)
            os.close(descriptor)
        else:
            # Authoring permits traversable, unlistable ancestors and preserves
            # the existing diagnosis when the selected directory cannot be listed.
            with os.scandir(resolved):
                pass
        return resolved
    except (OSError, RuntimeError, ValueError) as exc:
        raise InputError("corpus.workspace-root-unavailable",
                         f"Cannot access {label} at {path}: {exc}. "
                         "Prepare an accessible directory or repair its link before retrying.") from exc


def source_scope_root(source_directory: Path, source_scope: str):
    source = _directory(Path(source_directory), "source directory")
    try:
        if source_scope != ".":
            checked_path(source_scope)
    except InputError as exc:
        raise InputError("corpus.workspace-input-invalid",
                         "Source scope must be '.' or a portable relative directory path.") from exc
    try:
        scope_candidate = (source / source_scope).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise InputError("corpus.workspace-root-unavailable", f"Cannot resolve source scope: {exc}.") from exc
    if not path_within(scope_candidate, source):
        raise InputError("corpus.workspace-path-invalid", "Select a source scope inside the supplied source directory.")
    scope = _directory(scope_candidate, "source scope")
    git_metadata = any(same_path(parent, parent.parent / ".git") for parent in (scope, *scope.parents))
    if not path_within(scope, source) or git_metadata:
        raise InputError("corpus.workspace-path-invalid",
                         "Select a source scope inside the supplied source directory, outside Git metadata.")
    try:
        if scope != source:
            checked_path(scope.relative_to(source).as_posix())
    except ValueError as exc:
        # Filesystem containment can hold without matching path prefixes.
        raise InputError("corpus.workspace-path-invalid",
                         "The resolved source scope must have a portable relative path.") from exc
    return source, scope


def resolve_roots(source_directory: Path, source_scope: str, *, model_directory=None, selection=None):
    from .clone import check_destination
    from .registry import selected

    if selection is None:
        selection = selected(_directory(Path(source_directory), "source directory"), model_directory)
    source, scope = source_scope_root(selection.source, source_scope)
    if selection.model.resolve(strict=False) != selection.model:
        raise InputError("corpus.workspace-access-denied", "The registered model path changed. Associate the intended directory explicitly.")
    root = _directory(selection.model, "selected model directory")
    check_destination(source, root)
    return source, scope, selection, root


def _member(root: Path, path: Path) -> Path:
    try:
        resolved = path.resolve(strict=False)
        if not resolved.is_relative_to(root) or resolved == root:
            raise ValueError("path leaves or aliases its containing root")
        if path.is_symlink() and not path.exists():
            raise ValueError("broken link")
        return resolved
    except (OSError, RuntimeError, ValueError) as exc:
        raise InputError("corpus.workspace-path-invalid",
                         f"Invalid setup path {path}: {exc}. Repair the path inside {root}.") from exc


def workspace_paths(root: Path) -> tuple[dict[str, Path], Path]:
    directories = {name: _member(root, root / name) for name in ROLES}
    for name, path in directories.items():
        if path.exists():
            _directory(path, f"{name} directory")
        if any(path.is_relative_to(other) or other.is_relative_to(path)
               for other_name, other in directories.items() if other_name != name):
            raise InputError("corpus.workspace-path-invalid",
                             f"Setup directories must be separate: {name} resolves to {path}.")
    context = _member(directories["model"], directories["model"] / "corpus-context.yaml")
    if context.exists() and not context.is_file():
        raise InputError("corpus.workspace-context-invalid",
                         f"Expected a regular context file at {context}; preserve and correct the conflicting entry.")
    reject_nested_models(root)
    return directories, context


def reject_nested_models(root: Path) -> None:
    """Require one selected payload rather than a container of modeler payloads."""
    for name in ("compact", "detailed", "regular", "deep"):
        if (root / name / "model" / "corpus-context.yaml").exists():
            raise InputError("corpus.workspace-shape-invalid",
                             f"{root} contains a nested {name} payload. Select one model directory.")


def _write_failure(exc: OSError, path: Path, created: list[str]) -> InputError:
    return InputError("corpus.workspace-write-failed",
                      f"Cannot create setup content at {path}: {exc}. "
                      f"Completed additions: {', '.join(created) or 'none'}. "
                      "Existing content was preserved; correct access or conflicts and rerun preparation.")


def write_context(parent, path: Path, content: bytes, *, created: list[str], label="model/corpus-context.yaml") -> None:
    """Install a complete context without replacing a pre-existing destination."""
    try:
        atomic_write_at(parent, path.name, content, replace=False, staging_prefix=".#workspace-")
        created.append(label)
    except OSError as exc:
        raise _write_failure(exc, path, created) from exc
