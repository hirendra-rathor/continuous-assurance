"""Admit one workspace using recorded lifecycle qualification and read-only Git observations.

Selection, source checks, committed storage checks, and graph preparation keep
their existing owners. This reader never repairs records or runs validation.
"""

from functools import lru_cache

from ..contract_validation.schemas import payload_validation_scope
from ..corpus_snapshots.models import SnapshotQualificationError
from ..corpus_snapshots.preparation import prepare_graph
from ..repository_files import InputError, ToolingConfigurationError
from .inspection import InspectionCapture, inspect_preparation
from .workspace import WorkspaceSelection, _selection_diagnostics


@payload_validation_scope()
def read_workspace(workspace: WorkspaceSelection, *, on_stage=None, inspection=False, author_reported=False, stale_warning=None, check_current=True):
    """Load recorded validation and compile once, returning a retained build.

    Callers keep the binding, local model, source files and resources stable.
    The default requires applicable recorded validation. Inspection can expose
    readable compiled scopes with diagnostics when that qualification is unavailable.
    author_reported permits inspection of a consistent imported claim, retaining
    that claim separately from qualification when local provenance is missing.
    A stale_warning callback may supply a diagnostic for a preserved, historically
    passing model whose source, storage, or resources no longer qualify.
    """
    @lru_cache(maxsize=1)
    def prepare():
        with _selection_diagnostics():
            from ..integrity_engine import integrity_selection
            selection = integrity_selection(workspace.capture(()))
        return prepare_graph(selection, tooling_root=workspace.tooling_root, on_stage=on_stage)

    try:
        with _selection_diagnostics():
            from ..model_lifecycle import LifecycleWorkspace
            from .lifecycle import read
            model = LifecycleWorkspace.load(workspace.source_root, tooling=workspace.tooling_root,
                                            modeler_root=workspace.modeler_root, check_scope=not inspection,
                                            selection=workspace.selection,
                                            require_modeler_revision=workspace.require_modeler_revision)
            result = read(workspace, model, prepare, stale_warning=stale_warning, check_current=check_current,
                          author_reported=author_reported or inspection)
        if result.snapshot is not None or not inspection:
            return result
        reason = {"code": "corpus.source-unavailable", "message": "The full model could not be prepared."}
    except (InputError, ToolingConfigurationError, SnapshotQualificationError) as exc:
        if not inspection:
            raise
        reason = {"code": getattr(exc, "code", "corpus.source-unavailable"), "message": str(exc)}
    try:
        with _selection_diagnostics():
            captured = inspect_preparation(prepare(), reason, tooling_root=workspace.tooling_root)
            workspace.refresh()
        return captured
    except (InputError, ToolingConfigurationError, SnapshotQualificationError) as exc:
        failure = {"code": getattr(exc, "code", "corpus.source-unavailable"), "message": str(exc)}
        return InspectionCapture(None, (reason,) if failure == reason else (reason, failure))
