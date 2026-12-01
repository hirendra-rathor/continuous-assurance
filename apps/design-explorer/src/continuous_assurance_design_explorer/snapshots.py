"""Design Explorer reader construction over the shared corpus snapshot lifecycle."""

import logging

from continuous_assurance.corpus_runtime import SnapshotLoadError, SnapshotStore as CoreSnapshotStore, read_workspace
from continuous_assurance.repository_files import InputError
from .features.continuous_assurance.reading import CorpusReader
from .source_status import observe_source
from .preserved import stale_warning

LOGGER = logging.getLogger(__name__)


class SnapshotStore(CoreSnapshotStore):
    """Add page readers while the core owns loading and generation replacement."""

    def _build_candidate(self, workspace, key, on_stage):
        workspace.key(key)
        return read_workspace(workspace, on_stage=on_stage, stale_warning=stale_warning, author_reported=True)

    def _failure_message(self, error, operation):
        if isinstance(error, InputError):
            return f"{error.code}: {error}"
        if isinstance(error, SnapshotLoadError):
            message = str(error)
            if message.startswith(("corpus.", "lifecycle.", "design-explorer.")):
                return message
            code = "design-explorer.reload-rejected" if operation == "reload" else "design-explorer.load-rejected"
            return f"{code}: {message}"
        if not isinstance(error, Exception):
            return "design-explorer.load-interrupted: Model loading was interrupted. Retry the request."
        LOGGER.exception("Design Explorer snapshot %s failed", operation)
        return "design-explorer.load-failed: The model could not be loaded. See server diagnostics."

    def _capture_metadata(self, workspace):
        return observe_source(workspace)

    def reader(self, identity):
        def construct(snapshot, owner, key):
            access = self.access(identity)
            if access is None:
                raise SnapshotLoadError("The snapshot was retired while its reader was being prepared.")
            return CorpusReader(snapshot, access.graph, tooling_root=self._tooling_root,
                                workspace=owner.context, content_roots=(owner.source_root, owner.model_root, owner.modeler_root))
        return self.resource(identity, "design-explorer-reader", construct)
