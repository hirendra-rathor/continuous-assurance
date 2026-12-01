"""Test the Python manifest-bound OPA evaluator with temporary example policies.

These integration tests exercise policy loading, execution restrictions, result
validation, and diagnostic aggregation in ``evaluate_policies``. Subprocess
faults are injected to distinguish entrypoint failures from an unusable runtime.
These tests do not exercise the assertion-collection rules; those have Rego unit tests
in ``contracts/continuous-assurance/validation-policy``.
"""

import json
import shutil
import subprocess

import pytest

from continuous_assurance.contract_validation.policy_process import PolicyResourceError

from continuous_assurance.contract_validation.policy_evaluation import evaluate_policies
from continuous_assurance.contract_validation import policy_capabilities
from continuous_assurance.contract_validation.schemas import schema_validator
from continuous_assurance.contract_validation import policy_runtime as policy_evaluation
from continuous_assurance.contract_validation.repository.policy_bindings import (
    PolicyEvaluatorError,
)
from tests.contract_test_support import write_manifest


def policy(package, expression):
    root, _ = package
    (root / "validation-policy/content.rego").write_text(
        "package example\nimport rego.v1\n" + expression + "\n", encoding="utf-8"
    )
    return root


def test_defined_empty_result(repository, package, graph):
    assert evaluate_policies(repository, package[0], "graph", graph) == []


def test_convenience_call_and_bundle_share_one_shape_check(repository, package, graph, monkeypatch):
    validator = schema_validator(repository, "graph-facts")
    evaluate = type(validator).iter_errors
    checked = []

    def counted(self, value, *args, **kwargs):
        if self is validator:
            checked.append(value)
        yield from evaluate(self, value, *args, **kwargs)

    monkeypatch.setattr(type(validator), "iter_errors", counted)
    for _ in range(2):
        assert evaluate_policies(repository, package[0], "graph", graph) == []
    # Each public call rechecks its inputs; its nested bundle reuses that check.
    assert len(checked) == 2


@pytest.mark.parametrize("local", [True, False])
def test_execution_location_requires_a_known_repository_binding(
    repository, package, graph, tmp_path, local
):
    root = policy(package, "diagnostics := null")
    tooling = tmp_path / "tooling"
    shutil.copytree(
        repository / "contracts/continuous-assurance",
        tooling / "contracts/continuous-assurance",
    )
    if local:
        root = tooling / "semantic-areas/example"
        shutil.copytree(package[0], root)
    errors = evaluate_policies(tooling, root, "graph", graph)
    assert len(errors) == 1 and errors[0]["code"] == "corpus.policy-result-invalid"
    if local:
        location = errors[0]["location"]
        assert location["repository"] == "repo:tooling"
        assert location["path"] == "semantic-areas/example/manifest.yaml"
        assert (tooling / location["path"]).is_file()
    else:
        assert "location" not in errors[0]


@pytest.mark.parametrize(
    "expression",
    [
        "diagnostics := null",
        "diagnostics := true",
        'diagnostics := [{"owner": "foreign", "code": "foreign.rule", "severity": "error", "message": "Rejected"}]',
        'diagnostics := [{"owner": "example", "code": "foreign.rule", "severity": "error", "message": "Rejected"}]',
        'diagnostics := [{"owner": "example"}]',
        'diagnostics := [d, d]\nd := {"owner": "example", "code": "example.rule", "severity": "error", "message": "Rejected"}',
        "diagnostics := set() if input.nonexistent",
    ],
)
def test_invalid_results_are_not_success(repository, package, graph, expression):
    root = policy(package, expression)
    assert {d["code"] for d in evaluate_policies(repository, root, "graph", graph)} == {
        "corpus.policy-result-invalid"
    }


def test_owned_diagnostic_passes_through(repository, package, graph):
    diagnostic = {
        "owner": "example",
        "code": "example.rule",
        "severity": "error",
        "message": "Rejected",
    }
    root = policy(package, "diagnostics := [" + json.dumps(diagnostic) + "]")
    assert evaluate_policies(repository, root, "graph", graph) == [diagnostic]


@pytest.mark.parametrize(
    "expression",
    [
        "diagnostics := time.now_ns()",
        'diagnostics := http.send({"method": "GET", "url": "https://example.org"})',
        "diagnostics := opa.runtime()",
        "diagnostics := [1 / 0]",
    ],
)
@pytest.mark.parametrize("phase", ["source", "graph"])
def test_unsafe_or_failed_evaluation_is_a_diagnostic(
    repository, package, graph, source_facts, expression, phase
):
    package[1]["policies"][0]["phase"] = phase
    write_manifest(*package)
    root = policy(package, expression)
    payload = graph if phase == "graph" else source_facts
    assert {d["code"] for d in evaluate_policies(repository, root, phase, payload)} == {
        "corpus.policy-evaluation-failed"
    }


def test_independent_entrypoint_results_aggregate(repository, package, graph):
    root, manifest = package
    manifest["policies"].append(
        {**manifest["policies"][0], "entrypoint": "data.example.other"}
    )
    write_manifest(root, manifest)
    policy(
        package,
        'diagnostics := null\nother := [{"owner": "example", "code": "example.rule", "severity": "error", "message": "Rejected"}]',
    )
    assert {d["code"] for d in evaluate_policies(repository, root, "graph", graph)} == {
        "corpus.policy-result-invalid",
        "example.rule",
    }


def test_unusable_payload_stops_before_evaluation(repository, package, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("An unusable payload must stop before OPA is called")

    monkeypatch.setattr(
        "continuous_assurance.contract_validation.policy_runtime.run_policy",
        unexpected,
    )
    errors = evaluate_policies(repository, package[0], "graph", {})
    assert {error["code"] for error in errors} == {"corpus.schema-invalid"}


def test_unbound_phase_has_no_area_policy(repository, package, source_facts):
    assert evaluate_policies(repository, package[0], "source", source_facts) == []


def test_policy_cannot_resolve_outside_its_package(
    repository, package, graph, tmp_path
):
    root, _ = package
    member = root / "validation-policy/content.rego"
    outside = tmp_path / "outside.rego"
    outside.write_bytes(member.read_bytes())
    member.unlink()
    member.symlink_to(outside)
    assert {d["code"] for d in evaluate_policies(repository, root, "graph", graph)} == {
        "corpus.member-outside-package"
    }


@pytest.fixture
def two_entrypoints(package):
    root, manifest = package
    manifest["policies"].append(
        {**manifest["policies"][0], "entrypoint": "data.example.other"}
    )
    write_manifest(root, manifest)
    policy(
        package,
        'default diagnostics := set()\nother := [{"owner": "example", '
        '"code": "example.rule", "severity": "error", "message": "Rejected"}]',
    )
    return root


def test_module_with_default_rule_is_loaded_once_for_multiple_entrypoints(
    repository, two_entrypoints, graph
):
    assert evaluate_policies(repository, two_entrypoints, "graph", graph) == [
        {
            "owner": "example",
            "code": "example.rule",
            "severity": "error",
            "message": "Rejected",
        }
    ]


@pytest.mark.parametrize(
    "failure, code",
    [
        ("timeout", "corpus.policy-evaluation-failed"),
        ("malformed-json", "corpus.policy-evaluation-failed"),
        ("nonzero-exit", "corpus.policy-evaluation-failed"),
        ("invalid-envelope", "corpus.policy-result-invalid"),
    ],
)
def test_entrypoint_fault_does_not_suppress_later_diagnostics(
    repository, two_entrypoints, graph, monkeypatch, failure, code
):
    run = policy_evaluation.run_policy
    evaluated = []

    def inject(command, **kwargs):
        if command[1] == "eval":
            evaluated.append(command[-1])
            if command[-1] == "data.example.diagnostics":
                if failure == "timeout":
                    raise PolicyResourceError("OPA exceeded the per-process policy execution time limit.")
                return subprocess.CompletedProcess(
                    command,
                    1 if failure == "nonzero-exit" else 0,
                    stdout="not JSON" if failure == "malformed-json" else "[]",
                    stderr="Rejected module" if failure == "nonzero-exit" else "",
                )
        return run(command, **kwargs)

    monkeypatch.setattr(policy_evaluation, "run_policy", inject)
    errors = evaluate_policies(repository, two_entrypoints, "graph", graph)
    assert {item["code"] for item in errors} == {code, "example.rule"}
    assert evaluated == ["data.example.diagnostics", "data.example.other"]
    fault = next(item for item in errors if item["code"] == code)
    assert "data.example.diagnostics" in fault["message"]


@pytest.mark.parametrize(
    "failure", ["nonzero-exit", "timeout", "malformed-json", "invalid-document"]
)
def test_unusable_capabilities_stop_before_evaluating_policies(
    repository, package, graph, monkeypatch, failure
):
    monkeypatch.setattr(
        policy_evaluation, "deterministic_capabilities", policy_evaluation.deterministic_capabilities.__wrapped__
    )

    def unavailable(command, **kwargs):
        assert command[1:] == ["capabilities", "--current"]
        if failure == "timeout":
            raise PolicyResourceError("OPA exceeded the per-process policy execution time limit.")
        return subprocess.CompletedProcess(
            command,
            1 if failure == "nonzero-exit" else 0,
            stdout="not JSON" if failure == "malformed-json" else "{}",
            stderr="",
        )

    monkeypatch.setattr(policy_evaluation, "run_policy", unavailable)
    monkeypatch.setattr(policy_capabilities, "run_policy", unavailable)
    with pytest.raises(PolicyEvaluatorError, match="capabilities"):
        evaluate_policies(repository, package[0], "graph", graph)


@pytest.mark.parametrize("operation", ["capabilities", "eval"])
def test_runtime_launch_failure_is_not_an_authored_policy_diagnostic(
    repository, two_entrypoints, graph, tmp_path, operation
):
    executable = tmp_path / "opa"
    shutil.copy2(policy_evaluation.opa_executable(), executable)
    if operation == "eval":
        policy_capabilities.deterministic_capabilities(str(executable))
    executable.write_bytes(b"invalid executable format\n")
    with policy_evaluation.opa_execution_scope(str(executable)):
        with pytest.raises(PolicyEvaluatorError, match="Cannot execute OPA:.*Exec format") as error:
            evaluate_policies(repository, two_entrypoints, "graph", graph)
    assert "Traceback" not in str(error.value)
