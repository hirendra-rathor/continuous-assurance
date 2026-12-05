"""Supply validation command arguments and local corpus fixtures for CLI and graph tests."""

from dataclasses import replace
import shutil

import pytest
import yaml

from continuous_assurance.corpus_sources import FilesystemRepositorySelection
from continuous_assurance.source_models import FileSelection


@pytest.fixture
def filesystem_inputs(validation_inputs, tmp_path):
    inputs = validation_inputs
    corpus = tmp_path / "authored files"
    shutil.copytree(inputs.corpus, corpus, ignore=shutil.ignore_patterns(".git"))
    return replace(inputs, corpus=corpus, selection=replace(
        inputs.selection, repositories=(FilesystemRepositorySelection("repo:corpus", corpus),),
    ))


def local_model(inputs, identity="compact"):
    """Bind bounded real-policy areas and a selected model, without setup or Git."""
    package = inputs.tooling / "modelers" / identity
    original = inputs.tooling / "modelers/compact"
    if package != original:
        original.rename(package)
    (package / "modeler.yaml").write_text(yaml.safe_dump({
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/modeler",
        "id": identity, "revision": 1,
    }))
    members = list(inputs.corpus.iterdir())
    model = inputs.corpus / "model"
    model.mkdir()
    for member in members:
        member.rename(model / member.name)
    context_path = model / "corpus-context.yaml"
    context = yaml.safe_load(context_path.read_text())
    context.update(modeler={"id": identity, "revision": 1})
    references_path = model / "source-references.yaml"
    references = yaml.safe_load(references_path.read_text())
    binding = yaml.safe_load((model / "source.yaml").read_text())
    for reference in references["source_reference"]:
        reference.pop("uri")
        reference.pop("revision")
        reference.update(source="local-files", repository=binding["repository"][0]["id"],
                         path="src/Current ü.py", lines={"start": 2, "end": 4})
    context_path.write_text(yaml.safe_dump(context))
    references_path.write_text(yaml.safe_dump(references))
    return replace(inputs, selection=replace(inputs.selection, systems=(
        FileSelection("repo:corpus", "model/corpus-context.yaml"),))), {**context, "repository": binding["repository"], "source_reference": references["source_reference"]}


def filesystem_arguments(inputs, *extra):
    return [
        "validate-model", "--corpus-root", str(inputs.corpus),
        "--context", "corpus-context.yaml",
        "--area-root", str(inputs.tooling / "modelers/compact/semantic-areas"),
        *extra,
    ]


def committed_arguments(inputs, *extra):
    return [
        "validate", "--corpus-root", str(inputs.corpus),
        "--area-root", str(inputs.tooling / "modelers/compact/semantic-areas"),
        *extra,
    ]
