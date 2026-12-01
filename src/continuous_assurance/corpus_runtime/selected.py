"""Validate and capture an explicitly authorized source/model pair.

MCP and Agent Tools call this operation after the caller establishes permission.
It never discovers permissions, edits a binding, or executes model-provided code.
Recorded validation describes its original run; checkout currency stays unknown.
"""

from configparser import ConfigParser, Error as ConfigError
from dataclasses import dataclass
from pathlib import Path

from ..file_boundary import reading_within
from ..model_workspace.source_revision import canonical_repository_url
from ..model_workspace.clone import worktree_git_directory, common_git_directory
from ..model_workspace.registry import Selection, registered
from ..model_lifecycle.receipts import development_code_roots
from ..repository_files import InputError, LocalFiles, same_path
from .model_status import recorded_status
from .reader import read_workspace
from .workspace import WorkspaceSelection, _selection_diagnostics


def _remote_identity(source):
    """Read local Git identity without includes, hooks, commands, or network I/O."""
    git = source / ".git"
    if not git.exists():
        return set(), ()
    captures = []

    def read(path):
        reader = LocalFiles("repo:workspace", path.parent)
        _, raw, _ = reader.read(path.name)
        captures.append((reader, path.name, raw))
        return raw.decode("utf-8")

    if git.is_file():
        pointer = read(git).strip()
        if not pointer.startswith("gitdir: "):
            raise InputError("corpus.workspace-input-invalid", "Invalid Git worktree pointer.")
        git = (source / pointer.removeprefix("gitdir: ")).resolve(strict=True)
    if (git / "commondir").exists():
        git = (git / read(git / "commondir").strip()).resolve(strict=True)
    if not (git / "config").exists():
        return set(), tuple(captures)
    config = ConfigParser(interpolation=None, strict=False, allow_no_value=True)
    try:
        config.read_string(read(git / "config"))
    except (ConfigError, UnicodeError) as exc:
        raise InputError("corpus.workspace-input-invalid", "Cannot parse local repository identity.") from exc
    urls = {canonical_repository_url(config.get(section, "url")) for section in config.sections()
            if section.startswith('remote "') and config.has_option(section, "url")}
    return urls - {None}, tuple(captures)


def _association(workspace):
    from ..model_workspace.metadata import load_lifecycle_metadata
    context = load_lifecycle_metadata(LocalFiles(workspace.capture_id, workspace.model_root), workspace.tooling_root)
    repository = next((r for r in context.get("repository", ()) if r.get("id") == workspace.capture_id), {})
    expected = canonical_repository_url(repository.get("url", ""))
    try:
        actual, captures = _remote_identity(workspace.source_root)
    except (InputError, OSError, ConfigError, UnicodeError, RuntimeError):
        # Optional metadata may be absent, unreadable, unsupported, or outside
        # the granted project. It cannot establish identity or expand access.
        actual, captures = set(), ()
    if expected and actual and expected not in actual:
        raise InputError("corpus.workspace-repository-mismatch", "The selected model declares a different source repository.")
    association = "repository-identity" if expected and actual else "unverified"
    return association, captures


@dataclass(frozen=True)
class SelectedCapture:
    workspace: WorkspaceSelection
    result: object
    progress: dict
    basis: dict | None
    analyzed_commit: str | None
    association: str

    def describe(self):
        result = self.result
        return {"operation": "workspace.inspect", "outcome": "ready" if result.snapshot else "unavailable",
                "selection_context": self.workspace.context, "association": self.association,
                "snapshot_id": result.snapshot.id if result.snapshot else None,
                "qualification": result.qualification, "progress": self.progress,
                "checkout_verified": False, "diagnostics": list(result.loading_diagnostics)}


def capture_selected(source, model=None, *, authorized_roots, tooling_root, modeler_root=None, selection=None):
    """Fail closed on access/association faults; retain readable compilation diagnostics.

    The CLI supplies operator-approved roots. MCP supplies verified clone and model directories.
    A model-supplied path cannot extend them. Installed resources are trusted
    executable inputs, separately from the user's readable workspace directories.
    """
    source, tooling = Path(source), Path(tooling_root).resolve(strict=True)
    model = Path(model) if model is not None else None
    if not source.is_absolute() or model is not None and not model.is_absolute():
        raise InputError("corpus.workspace-input-invalid", "Select absolute source and model directories.")
    # Editable installations also bind receipts to the running package bytes.
    # These roots come from imported code, never from the selected model.
    trusted = [tooling, *(root for root, _ in development_code_roots())]
    if modeler_root is not None:
        trusted.append(Path(modeler_root).resolve(strict=True))
    roots = dict(authorized_roots) if isinstance(authorized_roots, dict) else {}
    if not isinstance(authorized_roots, dict):
        for root in authorized_roots:
            path = Path(root).resolve(strict=True)
            info = path.stat()
            roots[path] = info.st_dev, info.st_ino
    source = source.resolve(strict=True)
    with reading_within(roots):
        if not any(source.is_relative_to(root) for root in roots):
            raise InputError("corpus.workspace-access-denied", f"Reading {source} requires an authorized directory.")
        if selection is None:
            git_dir = worktree_git_directory(source)
            if git_dir is not None:
                selection = registered(source, common_git_directory(git_dir))
            elif model is not None:
                selection = Selection(source, model.resolve(strict=True))
            else:
                raise InputError("corpus.workspace-unassociated", "Select a model directory for the source outside Git.")
        if selection.source != source:
            raise InputError("corpus.workspace-access-denied", "The authorized source differs from the selected worktree.")
        if model is not None and model.resolve(strict=False) != selection.model and not same_path(model, selection.model):
            raise InputError("corpus.workspace-identity-mismatch", "The requested model differs from the active association.")
        if model is not None and same_path(model, selection.model):
            selection = Selection(source, model.resolve(strict=True), selection.clone_id)
        if not any(selection.model.is_relative_to(root) for root in roots):
            raise InputError("corpus.workspace-access-denied", f"Reading {selection.model} requires an authorized directory.")
    roots.update({root: (root.stat().st_dev, root.stat().st_ino) for root in trusted})
    with reading_within(roots), _selection_diagnostics():
        workspace = WorkspaceSelection.load(source, selection=selection, tooling_root=tooling, modeler_root=modeler_root)
        association, originals = _association(workspace)
        result = read_workspace(workspace, inspection=True, check_current=False)
        progress, basis, commit = recorded_status(workspace, result.qualification)
        workspace.refresh()
        for reader, name, raw in originals:
            if reader.read(name)[1] != raw:
                raise InputError("corpus.workspace-source-changed", "Source repository identity changed during capture. Reopen the workspace.")
        return SelectedCapture(workspace, result, progress, basis, commit, association)
