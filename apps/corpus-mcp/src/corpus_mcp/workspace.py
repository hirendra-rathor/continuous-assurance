"""Retain one graph capture and describe live checkout currency on status requests."""

from copy import deepcopy
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from datetime import datetime, timezone

from continuous_assurance.corpus_runtime import read_workspace as read_model
from continuous_assurance.corpus_runtime.model_status import compare_checkout, recorded_status
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.graph_access import GraphAccess, GraphAccessError
from continuous_assurance.model_workspace.paths import resolve_roots
from continuous_assurance.repository_files import software_release
from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import YamlLoadError

from .queries import SnapshotQueries


STATUS_SCHEMA = schema_id("workspace-service-status")
read_workspace = partial(read_model, inspection=True)


def _content_diagnostic(error):
    code = getattr(error, "code", "corpus.source-unavailable" if isinstance(error, OSError)
                   else "corpus.input-selection-invalid")
    return f"{code}: {error}"


@dataclass(frozen=True)
class UnreadableWorkspace:
    source_root: Path
    model_root: Path
    tooling_root: Path
    reason: str


class WorkspaceService(SnapshotQueries):
    @classmethod
    def open(cls, source_root, *, tooling_root, modeler_root=None, model_directory=None):
        # Missing or unsafe source/binding is an invocation error. Once a workspace
        # is selected, absent content and incompatible model metadata are reportable.
        source, _, selection, root = resolve_roots(source_root, ".", model_directory=model_directory)
        tooling_root = Path(tooling_root).resolve()
        if not tooling_root.is_dir():
            raise ValueError("The installed tooling root is unavailable.")
        try:
            workspace = WorkspaceSelection.load(source, tooling_root=tooling_root, modeler_root=modeler_root, selection=selection)
        except (ValueError, YamlLoadError, OSError) as exc:
            workspace = UnreadableWorkspace(source, root, tooling_root, _content_diagnostic(exc))
        return cls(workspace)

    @classmethod
    def from_capture(cls, capture):
        return cls(capture.workspace, captured=capture)

    def __init__(self, workspace, *, captured=None):
        self.config = workspace
        self._live_checkout = captured is None
        self._handle = None
        self._qualification = None
        self._reported_validation = None
        self._basis = None
        self._analyzed_commit = None
        self._progress = {"state": "unknown"}
        self._diagnostics = []
        if isinstance(workspace, UnreadableWorkspace):
            self._diagnostics.append(workspace.reason)
            return
        try:
            result = captured.result if captured else read_workspace(workspace, author_reported=True)
            progress, basis, analyzed_commit = ((captured.progress, captured.basis, captured.analyzed_commit) if captured
                                                else recorded_status(workspace, result.qualification))
        except (ValueError, YamlLoadError, OSError) as exc:
            self._diagnostics.append(_content_diagnostic(exc))
            return
        self._qualification = result.qualification
        self._reported_validation = getattr(result, "reported_validation", None)
        self._progress, self._basis, self._analyzed_commit = progress, basis, analyzed_commit
        self._diagnostics = list(dict.fromkeys(
            f"{d['code']}: {d['message']}" if d.get("code") else d["message"]
            for d in result.loading_diagnostics
        ))
        if captured:
            self._diagnostics.append("corpus.checkout-unverified: Current Git state was not read. Recorded qualification is historical.")
            if captured.association == "unverified":
                self._diagnostics.append("corpus.workspace-source-unverified: Comparable repository identity is unavailable for the selected source/model pair.")
        if result.snapshot is not None:
            self._handle = workspace.bind(result.snapshot, GraphAccess(result.snapshot, tooling_root=workspace.tooling_root), ())

    def _access(self, snapshot_id):
        if self._handle is None:
            raise GraphAccessError("scope-unavailable", "No model content is readable. Call corpus_status for the reason.")
        if snapshot_id != self._handle.graph.snapshot_id:
            raise GraphAccessError("snapshot-mismatch",
                "The requested snapshot belongs to another process; call corpus_snapshot and restart the investigation.")
        return self._handle

    def _model_status(self):
        comparison = (compare_checkout(self.config.source_root, self._basis, baseline=self._progress.get("baseline"))
                      if self._live_checkout else {"observed_at": datetime.now(timezone.utc).isoformat(),
                      "checkout": {"kind": "unknown"}, "relationship": "unknown", "maintenance": "unavailable",
                      "message": "Current checkout freshness was not verified by the bounded reader."})
        state = self._progress["state"]
        if self._analyzed_commit is None and self._basis and self._basis.get("commit") and not self._basis.get("dirty"):
            comparison["message"] = "The working-file model has no verified source commit. " + comparison["message"]
        if state == "incomplete":
            limit = ("The maintenance update is incomplete. Some content may still describe the earlier commit."
                     if self._progress.get("phase") == "maintenance" else "The captured assurance model is incomplete.")
            comparison["message"] = limit + " " + comparison["message"]
        elif state == "rebuild-required":
            comparison["message"] = "Modeling stopped and a fresh construction is required. " + comparison["message"]
        elif state == "unknown":
            comparison["message"] = "Completion cannot be established from the available records. " + comparison["message"]
        if self._handle is None:
            comparison["message"] = "No model content is readable in this capture. " + comparison["message"]
            comparison["maintenance"] = "unavailable"
        if not self._qualification:
            comparison["maintenance"] = "unavailable"
        if comparison["maintenance"] == "verify-baseline":
            maintenance_message = "A clean Git baseline is recorded. Maintenance will verify the model, scope and Git history before updating."
        elif state == "incomplete":
            maintenance_message = "Finish the incomplete construction or resume its owning operation before starting maintenance."
        elif state == "rebuild-required":
            maintenance_message = "Updating this model requires a fresh construction."
        elif self._progress.get("baseline"):
            maintenance_message = "Maintenance requires a clean checkout at the baseline commit or one of its descendants."
        else:
            maintenance_message = "No complete clean-Git baseline is available for maintenance."
        return {**deepcopy(self._progress), **comparison, "recorded_source": deepcopy(self._basis),
                "qualification": "locally-verified" if self._qualification else "author-reported" if self._reported_validation else "inspection-only",
                **({"reported_validation": deepcopy(self._reported_validation)} if self._reported_validation else {}),
                "maintenance_message": maintenance_message, "diagnostics": list(self._diagnostics)}

    def describe(self, snapshot_id=None):
        if snapshot_id is not None and (not isinstance(snapshot_id, str) or not snapshot_id):
            raise GraphAccessError("invalid-query", "snapshot_id must be a nonempty string.", argument="/snapshot_id")
        if snapshot_id is None and self._handle is not None:
            snapshot_id = self._handle.graph.snapshot_id
        access = self._access(snapshot_id)
        description = access.graph.describe()
        return {**description,
                "selection_context": {**access.selection_context, "repository_ids": list(self.config.repository_ids)},
                "provenance": {**description["provenance"], "analyzed_source_revision": self._analyzed_commit,
                               "software_release": software_release()},
                "model_status": self._model_status(),
                **({"qualification": deepcopy(self._qualification)} if self._qualification else {})}

    def status(self):
        if self._handle is None:
            return {"schema": STATUS_SCHEMA, "state": "unavailable", "source_root": str(self.config.source_root),
                    "model_root": str(self.config.model_root), "model_status": self._model_status()}
        description = self.describe()
        return {"schema": STATUS_SCHEMA, "state": "ready",
                **{k: v for k, v in description.items() if k not in {"schema", "perspectives"}}}
