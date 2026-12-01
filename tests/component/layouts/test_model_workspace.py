"""Check the serialized boundaries of a selected model workspace.

Real schemas and layout definitions qualify context and local evidence
records. These tests do not exercise setup, runtime decoding, or model generation;
storage arrangements and workflow execution require separate qualification.
"""


import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_layouts import inspect_tree, load_layout
from tools.yaml_loader import load_yaml


pytestmark = pytest.mark.contract


@pytest.fixture
def context(repository):
    return load_yaml(
        repository / "contracts/continuous-assurance/examples/model-workspace/context.yaml"
    )


@pytest.mark.parametrize("modeler", ["compact", "detailed"])
def test_local_context_selects_one_modeler_without_git_or_publication(
    repository, context, modeler
):
    context["modeler"]["id"] = modeler
    assert validate_payload(repository, "corpus-context", context) == []


@pytest.mark.parametrize("reference", [
    {"id": "example:evidence/design", "title": "Immutable design",
     "uri": "https://example.org/design/v1", "revision": "v1"},
    {"id": "example:evidence/worker", "title": "Local worker",
     "source": "local-files", "repository": "repo:example", "path": "src/worker.py"},
])
def test_filesystem_layout_distinguishes_both_evidence_origins(repository, context, reference):
    references = {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-references", "source_reference": [reference]}
    assert validate_payload(repository, "source-references", references) == []


@pytest.mark.parametrize("key,value", [
    ("modeler", None),
    ("modeler", [{"id": "compact", "revision": 1}, {"id": "detailed", "revision": 1}]),
    ("modeler", {"id": "other", "revision": 1}),
    ("modeler", {"id": "compact", "revision": 0}),
    ("documents", [{"path": "README.md", "role": "navigation"}]),
    ("storage", "shared-enterprise"),
])
def test_context_rejects_missing_or_conflicting_contract_fields(repository, context, key, value):
    if value is None:
        context.pop(key)
    else:
        context[key] = value
    faults = validate_payload(repository, "corpus-context", context)
    assert faults
    assert {fault["code"] for fault in faults} == {"corpus.schema-invalid"}


@pytest.mark.parametrize("key,value", [
    ("repository", None),
    ("source", "committed"),
    ("revision", "a" * 40),
    ("uri", "https://example.org/blob/main/src/worker.py"),
    ("path", "../worker.py"),
    ("path", "/source/worker.py"),
    ("path", "src/../worker.py"),
    ("lines", {"start": 0, "end": 5}),
    ("lines", {"start": 1}),
])
def test_local_reference_rejects_ambiguous_origin_and_invalid_locator_shape(
    repository, context, key, value
):
    references = load_yaml(repository / "contracts/continuous-assurance/examples/model-workspace/source-references.yaml")
    reference = references["source_reference"][0]
    if value is None:
        reference.pop(key)
    else:
        reference[key] = value
    faults = validate_payload(repository, "source-references", references)
    assert faults
    assert {fault["code"] for fault in faults} == {"corpus.schema-invalid"}


def test_initialized_context_is_not_a_complete_model_tree(repository, tmp_path):
    directory = repository / "contracts/continuous-assurance"
    layout = load_layout(repository, directory / "corpus-layout-release-resources.yaml")
    model = tmp_path / "model"
    model.mkdir()
    (model / "corpus-context.yaml").write_bytes(
        (directory / "examples/model-workspace/context.yaml").read_bytes()
    )
    (model / "source.yaml").write_bytes((directory / "examples/model-workspace/source.yaml").read_bytes())
    result = inspect_tree(layout, tmp_path)
    assert {item["code"] for item in result["diagnostics"]} == {"layout.count-invalid"}
    # A first Facet supplies the missing structure; content qualification is separate.
    facet = model / "structure/module/worker.md"
    facet.parent.mkdir(parents=True)
    facet.write_text("# Worker\n")
    assert inspect_tree(layout, tmp_path)["diagnostics"] == []
