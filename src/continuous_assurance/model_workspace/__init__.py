"""Prepare or associate the model a user selects for a source clone."""

from pathlib import Path

from ..repository_files import InputError, LocalFiles
from ..repository_sources.modelers import resolve_modeler
from .metadata import check_source_identity, load_lifecycle_metadata
from .paths import _directory, resolve_roots, source_scope_root, workspace_paths, reject_nested_models
from .registry import registration
from .scope import check_locations, directory_root, named_scope, roots


def _describe_selection(source_directory, tooling_root, *, model_directory=None, selection=None):
    source, _, selection, root = resolve_roots(source_directory, ".", model_directory=model_directory, selection=selection)
    workspace_paths(root)
    context = load_lifecycle_metadata(LocalFiles("repo:workspace", root), tooling_root)
    if selection.clone_id:
        check_source_identity(source, context)
    return {"outcome": "ready", "source_root": str(source), "model_root": str(root), "clone_id": selection.clone_id}


def locate_model(source_directory, model_directory=None, *, tooling_root):
    """Describe the validated active selection without preparing or registering it."""
    return {"operation": "workspace.locate", **_describe_selection(source_directory, tooling_root, model_directory=model_directory)}


def associate_model(source_directory, model_directory, *, tooling_root):
    """Validate an existing model in place before selecting it for this clone."""
    with registration(source_directory, model_directory, associate=True) as selection:
        return {"operation": "workspace.associate", **_describe_selection(source_directory, tooling_root, selection=selection)}


def prepare_workspace(
    source_directory: Path, *, source_scope: str | dict, modeler: str,
    corpus_id: str, namespace: str, system_id: str, repository_id: str,
    tooling_root: Path, modeler_root: Path | None = None, model_directory: Path | None = None,
    system_title: str | None = None, repository_title: str | None = None,
    repository_url: str | None = None, branch: str | None = None,
    accept_dirty: bool = False, checkout: dict | None = None,
) -> dict:
    """Validate inputs, create missing setup content, and return invocation paths.

    Existing contexts govern identities and package revision. The registry is
    published after successful preparation, including on an idempotent retry.
    """
    if modeler not in {"compact", "detailed"}:
        raise InputError("corpus.workspace-input-invalid", "Select modeler 'compact' or 'detailed'.")
    source_directory = _directory(Path(source_directory), "source directory")
    if isinstance(source_scope, str) and source_scope != "." and (source_directory / source_scope).exists():
        source_scope_root(source_directory, source_scope)
    package = resolve_modeler(
        modeler_root if modeler_root is not None else tooling_root / "modelers" / modeler,
        tooling_root=tooling_root,
    )
    if package.id != modeler:
        raise InputError("corpus.modeler-mismatch",
                         f"Requested {modeler}; the selected package declares {package.id}.")
    from .lifecycle import prepare
    with registration(source_directory, model_directory) as selection:
        source, scope = source_scope_root(selection.source, directory_root(source_scope))
        root = selection.model
        declaration = scope.relative_to(source).as_posix() if isinstance(source_scope, str) else named_scope(source_scope, tooling_root)
        if isinstance(declaration, dict) and not (root / "model" / "source.yaml").exists():
            check_locations(source, roots(declaration), model=root)
        made_root = False
        try:
            if not root.exists():
                root.mkdir(mode=0o700)
                made_root = True
            root = _directory(root, "model directory")
            reject_nested_models(root)
            if not (root / "model").exists() and any(p.name != ".git" for p in root.iterdir()):
                raise InputError("corpus.workspace-context-invalid", f"Choose an empty destination or a prepared model: {root}.")
            return prepare(source, declaration, root, package, tooling=tooling_root, corpus_id=corpus_id, namespace=namespace,
                           system_id=system_id, repository_id=repository_id, system_title=system_title,
                           repository_title=repository_title, repository_url=repository_url, branch=branch,
                           accept_dirty=accept_dirty, checkout=checkout, git_clone=selection.clone_id is not None)
        except (OSError, ValueError, RuntimeError):
            if made_root and not any(root.iterdir()):
                root.rmdir()
            raise
