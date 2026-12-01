"""Fresh Git corpora and captured tooling assets for compiler/validation integration.

compilation_inputs supplies the example areas to compiler integration tests;
validation_inputs adds the real shared policies for validation tests.
All fixtures use disposable tooling and fresh Git corpora.
"""

from dataclasses import dataclass, replace
from pathlib import Path
import shutil

import pytest
import yaml
from tests.toolchain_test_support import copy_layouts
from tests.contract_test_support import initialize_git_repository, run_git

from continuous_assurance.corpus_compiler import compile_corpus
from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import RepositorySelection, SourceSelection


@dataclass
class CompilationInputs:
    corpus: Path
    tooling: Path
    selection: SourceSelection

    def nest_model(self):
        """Leave space for supporting material outside the selected model root."""
        model = self.corpus / "model"
        model.mkdir()
        for path in list(self.corpus.iterdir()):
            if path.name not in {".git", "model"}:
                path.rename(model / path.name)
        self.selection = replace(self.selection, systems=(FileSelection("repo:corpus", "model/corpus-context.yaml"),))
        self.commit()

    def git(self, *arguments):
        return run_git(self.corpus, *arguments)

    def initialize(self):
        initialize_git_repository(self.corpus)
        return self

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-m", "Compiler fixture")

    def run(self):
        return compile_corpus(self.selection, tooling_root=self.tooling)

    def edit(self, path, old, new):
        target = self.corpus / path
        content = target.read_text()
        assert old in content
        target.write_text(content.replace(old, new))
        self.commit()


@pytest.fixture
def compilation_inputs(repository, tmp_path):
    corpus, tooling = tmp_path / "corpus", tmp_path / "tooling"
    corpus.mkdir()
    copy_layouts(repository, tooling)
    schemas = "contracts/continuous-assurance/schemas"
    shutil.copytree(repository / schemas, tooling / schemas)
    universal = "product/design/architecture-specification.md"
    (tooling / universal).parent.mkdir(parents=True)
    shutil.copyfile(repository / universal, tooling / universal)
    examples = (
        repository / "contracts/continuous-assurance/examples/corpus/semantic-areas"
    )
    package = tooling / "modelers/compact"
    package.mkdir(parents=True)
    shutil.copyfile(examples.parent / "modeler.yaml", package / "modeler.yaml")
    (package / "semantic-areas").mkdir()
    shutil.copyfile(examples / "example-fields.profile.md", package / "semantic-areas/example-fields.profile.md")
    for area in ("architecture", "domain"):
        shutil.copytree(examples / area, tooling / "modelers/compact/semantic-areas" / area)
    placements = {
        "architecture/representation-profile/subsystem-record.template.md": "architecture/subsystem/queue.md",
        "architecture/representation-profile/decision-record.template.md": "architecture/decision/queue-capacity.md",
        "domain/representation-profile/lifecycle.template.md": "domain/lifecycle/work-retry.md",
    }
    for template, target in placements.items():
        path = corpus / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((examples.parent / "model" / target).read_bytes())
    shutil.copyfile(
        examples.parent / "corpus-context.yaml", corpus / "corpus-context.yaml"
    )
    for name in ("source.yaml", "source-references.yaml"):
        shutil.copyfile(examples.parent / name, corpus / name)
    from tools.yaml_loader import load_yaml

    context = load_yaml(corpus / "corpus-context.yaml")
    context["perspective"][0]["depends_on"] = [
        {"target": "queue-system:domain"}
    ]
    (corpus / "corpus-context.yaml").write_text(
        yaml.safe_dump(context, sort_keys=False)
    )
    selection = SourceSelection(
        (RepositorySelection("repo:corpus", corpus),),
        area_root=tooling / "modelers/compact/semantic-areas",
        systems=(FileSelection("repo:corpus", "corpus-context.yaml"),),
    )
    return CompilationInputs(corpus, tooling, selection).initialize()


@pytest.fixture
def validation_inputs(compilation_inputs, repository):
    directory = "contracts/continuous-assurance/validation-policy"
    shutil.copytree(repository / directory, compilation_inputs.tooling / directory)
    return compilation_inputs
