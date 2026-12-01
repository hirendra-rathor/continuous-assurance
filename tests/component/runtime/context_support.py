"""Controlled workspace and capture inputs for runtime resource units.

These doubles isolate generation ownership from filesystem capture and policy
execution. The real workspace suite qualifies identity and binding checks.
"""
from types import SimpleNamespace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection

KEY = ()

class ControlledWorkspace:
    revision = None
    key = WorkspaceSelection.key
    declares = WorkspaceSelection.declares
    bind = WorkspaceSelection.bind

    def __init__(self, identity="first"):
        self.identity = identity
        self.context = {"source_root": "/source", "model_root": "/source/.assurance",
                        "corpus_id": "corpus:example", "system_id": "example:system",
                        "modeler": {"id": "compact", "revision": 1}}
        self.owner = self
        self.replacement = self

    def refresh(self):
        return self.replacement

    def capture(self, key):
        self.key(key)
        return self

    def verify(self, selection, result):
        pass


def build_result(identity="first"):
    availability = [{"perspective": "example:design", "available": True}]
    snapshot = SimpleNamespace(id=identity, build_id="build-" + identity,
                               availability=availability)
    return SimpleNamespace(id=snapshot.build_id, snapshot=snapshot,
                           validation_result={"outcome": "pass"}, qualification=None)

class ControlledGraph:
    def __init__(self, snapshot, **kwargs):
        self.snapshot_id = snapshot.id
