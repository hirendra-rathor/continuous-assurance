"""Committed publication fixtures and shared example-area resources.

Agent Tools modeler-selection tests consume published_inputs and the branch
layout. Workspace fixtures reuse the repository-root fixture; MCP profile tests
reuse it and compilation_inputs. Example corpora retain their real policies.
"""

import shutil
import pytest
import yaml
from tests.toolchain_test_support import repository
from tests.integration.compiler.compilation_support import compilation_inputs, validation_inputs

KEY = ("repo:modeled", "main")
BRANCH = "repositories/modeled/branches/main"
MODEL = f"{BRANCH}/model"


@pytest.fixture
def published_inputs(validation_inputs):
    inputs = validation_inputs
    branch = inputs.corpus / BRANCH
    model = inputs.corpus / MODEL
    model.mkdir(parents=True)
    for path in list(inputs.corpus.iterdir()):
        if path.name not in {".git", "repositories"}:
            shutil.move(str(path), model)
    (inputs.corpus / "manifest.yaml").write_text(yaml.safe_dump({
        "format": "defenseloop.ai/assurance-corpus", "version": 1,
        "corpus": {"id": "repo:corpus", "qualified_name": "Example/corpus"},
        "repositories": [{"id": KEY[0], "record": "repositories/modeled/repository.yaml"}],
    }))
    (inputs.corpus / "repositories/modeled/repository.yaml").write_text(yaml.safe_dump({
        "format": "defenseloop.ai/assurance-corpus/repository", "version": 1,
        "repository": {"id": KEY[0], "qualified_name": "Example/source"},
        "monitoring": {"ref": [{"kind": "branch", "name": "main"}]},
    }))
    (branch / "manifest.yaml").write_text(yaml.safe_dump({
        "format": "defenseloop.ai/assurance-corpus/branch", "version": 1,
        "branch": {"name": "main", "ref": "refs/heads/main"},
    }))
    (branch / "diagram.mmd").write_text("graph LR; A --> B\n")
    inputs.commit()
    return inputs
