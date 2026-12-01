"""Compact fictional corpora for compiler, Graph Access, and Design Explorer tests.

The maintained parcel desk supplies source-backed accounts and real policies.
Disposable copies use an explicit area set; workspace adapters then package the
same areas. Extra claims exercise pagination without changing model semantics.
"""

import shutil

import pytest
import yaml


PAIRS = {
    "subsystem-design:contributes-to-required-capability": (
        "subsystem-design:local-capabilities:capability-description",
        "domain:required-capabilities:capability-description",
    ),
    "verification:targets-for-testing": (
        "verification:tests:verification-approach",
        "domain:domain-rules:rule-definition",
    ),
    "subsystem-design:uses-state": (
        "subsystem-design:local-capabilities:capability-description",
        "state-management:state-elements:state-definition",
    ),
    "subsystem-interfaces:binds-provider": (
        "subsystem-interfaces:interfaces:interface-definition",
        "architecture:architectural-participants:role-and-scope",
    ),
    "subsystem-interfaces:uses-interface": (
        "subsystem-interfaces:exchanges:exchange-behavior",
        "subsystem-interfaces:interfaces:interface-definition",
    ),
}
NAVIGATION_PAIRS = PAIRS
REALIZATION_PREDICATES = ("subsystem-design:contributes-to-required-capability",)
VERIFICATION_PREDICATES = ("verification:targets-for-testing",)


def owning_facet(node):
    return node["owner"] if node["node_kind"] == "aspect" else node["id"]


def subject_path(kind):
    area, facet, *_ = kind.split(":")
    return f"{area}/{facet}/example.md"


def endpoint(kind):
    area, facet, *aspect = kind.split(":")
    return f"example:{area}:{facet}/example" + (":" + aspect[0] if aspect else "")


def link(kind):
    fragment = "#" + kind.split(":")[2] if kind.count(":") == 2 else ""
    return f"[Endpoint](corpus:/{subject_path(kind)}{fragment})"


@pytest.fixture
def compact_inputs(compilation_inputs, repository):
    inputs = compilation_inputs
    for child in inputs.corpus.iterdir():
        if child.name == ".git":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    shutil.copytree(repository / "modelers/compact/qualification/fixtures/parcel-desk/model",
                    inputs.corpus, dirs_exist_ok=True)
    shutil.rmtree(inputs.tooling / "modelers/compact/semantic-areas")
    shutil.copytree(repository / "modelers/compact/semantic-areas", inputs.tooling / "modelers/compact/semantic-areas")
    policies = "contracts/continuous-assurance/validation-policy"
    shutil.copytree(repository / policies, inputs.tooling / policies)
    shutil.copyfile(repository / "contracts/continuous-assurance/lenses.yaml",
                    inputs.tooling / "contracts/continuous-assurance/lenses.yaml")
    for path in inputs.corpus.rglob("*"):
        if path.suffix in {".yaml", ".md"}:
            path.write_text(path.read_text().replace("parcel-desk:", "example:")
                            .replace("repo:fixture", "repo:corpus"))
    context_path = inputs.corpus / "corpus-context.yaml"
    context = yaml.safe_load(context_path.read_text())
    context.update(namespace="example")
    shutil.copyfile(repository / "modelers/compact/modeler.yaml", inputs.tooling / "modelers/compact/modeler.yaml")
    context_path.write_text(yaml.safe_dump(context, sort_keys=False))
    inputs.commit()
    return inputs


@pytest.fixture
def navigation_inputs(compact_inputs):
    inputs = compact_inputs
    path = inputs.corpus / "subsystem-interfaces/interfaces/example.md"
    text = path.read_text()
    row = next(line for line in text.splitlines() if line.startswith("| binds-provider-"))
    second = row.replace("| binds-provider-architectural-participants |", "| provider-support |")
    second = second.replace("The request handler provides submission within the inspected desk instance.",
                            "The provider delegates retention to the request book; delivery remains unestablished.")
    second = second.replace("corpus:example:adapter", "corpus:example:book")
    path.write_text(text + second + "\n")
    inputs.commit()
    return inputs
