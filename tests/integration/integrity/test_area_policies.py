"""Exercise example-area Rego with real OPA and the runtime capability restrictions.

Supplied source/graph fixtures verify policy semantics and diagnostic ownership;
compact package qualification has its own snapshot integration suite.
"""

import json
import subprocess
from copy import deepcopy

import pytest
from tests.contract_test_support import (
    EXAMPLE_AREAS,
    span,
    write_manifest,
    model_registry_records,
)

from continuous_assurance.contract_validation.repository.policy_bindings import (
    shared_policy_modules,
)
from continuous_assurance.contract_validation.policy_capabilities import deterministic_capabilities
from continuous_assurance.contract_validation.policy_executable import opa_executable
from continuous_assurance.contract_validation.schemas import validate_payload
from tools.yaml_loader import load_yaml


@pytest.mark.parametrize("area", EXAMPLE_AREAS)
def test_bound_rego_policy_tests(repository, area, model_source_facts, tmp_path):
    root = (
        repository
        / "contracts/continuous-assurance/examples/corpus/semantic-areas"
        / area
    )
    manifest = load_yaml(root / "manifest.yaml")
    opa = opa_executable()
    capabilities = tmp_path / "capabilities.json"
    capabilities.write_text(json.dumps(deterministic_capabilities(opa)), encoding="utf-8")
    files = [
        str(root / item["path"])
        for item in manifest["policies"] + manifest["policy_tests"]
    ]
    records = model_registry_records(
        repository,
        model_source_facts((root / "semantic-model.md").read_text()),
        manifest["id"],
    )
    data = tmp_path / "registry.json"
    data.write_text(json.dumps({"corpus_test": {"registries": records}}))
    files.extend(str(path) for path in shared_policy_modules(repository))
    files.append(str(data))
    completed = subprocess.run(
        [opa, "test", "--format=json", "--capabilities", str(capabilities), *files],
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    results = json.loads(completed.stdout)
    assert results, "The bound policy test files must execute tests."
    assert all(
        not result.get("skip") and not result.get("fail") and not result.get("error")
        for result in results
    )


@pytest.mark.parametrize("area", ["domain", "architecture"])
def test_graph_contract_is_consumed_by_bound_area_policy(
    repository, graph, evaluate_policy, area
):
    assert validate_payload(repository, "graph-facts", graph) == []
    assert evaluate_policy(area, "graph", graph) == []


def test_policies_report_independent_content_faults_without_repairing_graph(
    repository, graph, evaluate_policy
):
    graph["nodes"][0]["content"]["disposition"] = False
    graph["nodes"][1]["content"]["terminal"] = "yes"
    original = deepcopy(graph)
    diagnostics = evaluate_policy("architecture", "graph", graph) + evaluate_policy(
        "domain", "graph", graph
    )
    assert {item["code"] for item in diagnostics} == {
        "architecture.aspect-content-invalid",
        "domain.state-content-invalid",
    }
    result = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/validation-result",
        "inputs": graph["inputs"],
        "scope": {
            "perspectives": [
                "queue-system:architecture",
                "queue-system:domain",
            ],
            "files": [],
        },
        "coverage": "partial",
        "phases": ["graph"],
        "outcome": "fail",
        "diagnostics": diagnostics,
    }
    assert validate_payload(repository, "validation-result", result) == []
    assert graph == original


def test_evaluation_helper_rejects_undefined_entrypoint(
    repository, package, evaluate_policy
):
    root, manifest = package
    manifest["policies"][0]["entrypoint"] = "data.totally.wrong.path"
    write_manifest(root, manifest)
    with pytest.raises(
        AssertionError, match="data.totally.wrong.path must produce a diagnostic set"
    ):
        evaluate_policy("example", "graph", {"nodes": []}, package=root)


def test_evaluation_helper_rejects_duplicate_diagnostics(package, evaluate_policy):
    root, manifest = package
    (root / manifest["policies"][0]["path"]).write_text(
        "package example\nimport rego.v1\n"
        'd := {"code": "example.problem", "severity": "error", '
        '"owner": "example", "message": "Problem"}\n'
        "diagnostics := [d, d]\n"
    )
    with pytest.raises(
        AssertionError, match="data.example.diagnostics must not return duplicate"
    ):
        evaluate_policy("example", "graph", {"nodes": []}, package=root)
