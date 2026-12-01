"""Design Explorer adapter uses the shared workspace lifecycle; fixtures serve readers.

Shared runtime tests own cache races, local capture, and replacement preservation.
"""
import pytest
from tests.integration.runtime.workspace_support import repository, compilation_inputs, validation_inputs, prepare_workspace_inputs
from continuous_assurance.corpus_runtime import SnapshotStore as CoreSnapshotStore
from continuous_assurance_design_explorer.snapshots import SnapshotStore
from design_explorer_test_support import prepare_recorded_source, record_model_validation

KEY = ()


@pytest.fixture
def workspace_inputs(validation_inputs):
    inputs = prepare_workspace_inputs(validation_inputs)
    prepare_recorded_source(inputs.corpus)
    inputs.record_validation = lambda: record_model_validation(inputs.corpus, inputs.tooling)
    _, report = inputs.record_validation()
    assert report["outcome"] == "pass", report
    return inputs


def test_design_explorer_uses_shared_snapshot_lifecycle():
    assert SnapshotStore.load is CoreSnapshotStore.load
    assert SnapshotStore.reload is CoreSnapshotStore.reload
