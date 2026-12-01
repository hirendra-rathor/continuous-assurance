"""Registered model fixtures for runtime and Design Explorer integration qualification.

Example areas use real compiler and policies, packaged as one selected modeler.
No catalog or committed publication is needed by consumers of these fixtures.
"""

from pathlib import Path
import shutil
import pytest

from tests.integration.compiler.compilation_support import compilation_inputs, validation_inputs
from .support import repository


@pytest.fixture
def workspace_inputs(validation_inputs):
    return prepare_workspace_inputs(validation_inputs)


def prepare_workspace_inputs(inputs):
    """Arrange example or maintained inputs as one filesystem workspace."""
    inputs.model_root = inputs.corpus.with_name("assurance-model")
    model = inputs.model_root / "model"
    model.mkdir(parents=True)
    for path in list(inputs.corpus.iterdir()):
        if path.name != ".git":
            shutil.move(str(path), model)
    for relative in ("contracts/agent-tools/schemas", "modelers/shared"):
        source = Path(__file__).resolve().parents[3] / relative
        shutil.copytree(source, inputs.tooling / relative)
    (model.parent / "diagram.mmd").write_text("graph LR; A --> B\n")
    from continuous_assurance.model_workspace import associate_model
    associate_model(inputs.corpus, inputs.model_root, tooling_root=inputs.tooling)
    return inputs
