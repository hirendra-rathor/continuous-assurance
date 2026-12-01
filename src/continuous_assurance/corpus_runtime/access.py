"""Retain query access with immutable workspace context and provenance."""

from dataclasses import dataclass

from continuous_assurance.corpus_snapshots.models import thaw
from continuous_assurance.graph_access import GraphAccess


@dataclass(frozen=True)
class SnapshotAccess:
    """One query capability with immutable selection and execution provenance.

    JSON properties return detached values. The graph remains the shared query
    instance for this snapshot; acquiring another handle never prepares it again.
    """

    graph: GraphAccess
    _selection_context: object
    analyzed_source_revision: str | None
    software_release: str

    @property
    def selection_context(self):
        return thaw(self._selection_context)

    @property
    def provenance(self):
        return {"analyzed_source_revision": self.analyzed_source_revision,
                "software_release": self.software_release}
