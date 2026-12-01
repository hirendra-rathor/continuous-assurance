"""Example artifacts exercised together through bounded adapters.

These checks do not implement or qualify a complete Markdown front end or
Corpus Compiler."""

import json
import os
import re
import shutil
import subprocess

import pytest
from tests.contract_test_support import AUTHORING, FENCE, MODEL, ROOT
from tests.contract_test_support import EXAMPLE_AREAS as AREAS

from continuous_assurance.contract_validation.corpus.facet_files import (
    validate_facet_files,
)
from continuous_assurance.contract_validation.repository.policy_bindings import (
    shared_policy_modules,
)
from continuous_assurance.semantic_areas.value_sets import project_value_sets
from continuous_assurance.contract_validation.schemas import validate_payload
from tools.yaml_loader import load_yaml, load_yaml_bytes


@pytest.mark.parametrize("area", AREAS)
def test_populated_templates_conform_to_the_model_and_graph_policy(
    repository, area, evaluate_policy
):
    from tests.contract_test_support import structural_graph

    payload = structural_graph(repository)
    assert validate_payload(repository, "graph-facts", payload) == []
    assert validate_facet_files(repository, payload) == []
    assert evaluate_policy(area, "graph", payload) == []


def test_shared_rego_membership_follows_model_edits_and_rejects_unusable_definitions(
    repository, model_source_facts
):
    opa = shutil.which(os.environ.get("OPA", "opa"))
    assert opa

    def evaluate(records, value):
        command = [
            opa,
            "eval",
            "--stdin-input",
            "--format=json",
            "--strict-builtin-errors",
        ]
        for path in shared_policy_modules(repository):
            command.extend(["--data", str(path)])
        command.append(
            '[data.corpus.value_sets.available("example:availability"), data.corpus.value_sets.accepts("example:availability", input.value)]'
        )
        result = subprocess.run(
            command,
            input=json.dumps({"registries": records, "value": value}),
            text=True,
            capture_output=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)["result"][0]["expressions"][0]["value"]

    records, errors = project_value_sets(
        repository, model_source_facts(MODEL)["documents"][0], "area:example"
    )
    assert errors == []
    assert evaluate(records, "available") == [True, True]
    assert evaluate(records, "idle") == [True, False]
    changed, errors = project_value_sets(
        repository,
        model_source_facts(MODEL.replace('"available"', '"idle"'))["documents"][0],
        "area:example",
    )
    assert errors == []
    assert evaluate(changed, "idle") == [True, True]
    assert evaluate(changed, "available") == [True, False]
    assert evaluate([], "available") == [False, False]
    assert evaluate(records * 2, "available") == [False, False]
    for invalid in [[], [False], ["available", "available"], [" "], "available"]:
        assert evaluate([{**records[0], "values": invalid}], "available") == [
            False,
            False,
        ]


def test_architecture_endpoint_policy_uses_projected_predicate_definition(
    repository, model_source_facts, evaluate_policy
):
    from tests.contract_test_support import model_registry_records, structural_graph

    graph = structural_graph(repository)
    model = (repository / ROOT / "architecture/semantic-model.md").read_text()
    changed = model.replace(
        "| `architecture:governs` | Governs | `architecture:decision:choice` | `architecture:subsystem:responsibility-allocation` |",
        "| `architecture:governs` | Governs | `architecture:decision:choice` | `architecture:subsystem:boundary` |",
    )
    assert changed != model
    graph["registries"] = model_registry_records(
        repository, model_source_facts(changed), "area:architecture"
    )
    assert {e["code"] for e in evaluate_policy("architecture", "graph", graph)} == {
        "architecture.relationship-kind-invalid"
    }
    graph["claims"][0]["target"] = "queue-system:architecture:subsystem/queue:boundary"
    assert evaluate_policy("architecture", "graph", graph) == []
