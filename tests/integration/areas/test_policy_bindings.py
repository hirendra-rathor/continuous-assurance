"""Integration checks for package policy compilation and entrypoint binding.

Real OPA verifies phase closures and stable diagnostics; a subprocess substitute
exercises the timeout boundary.
"""

import shutil

import pytest

from continuous_assurance.contract_validation.policy_process import PolicyResourceError
from tests.contract_test_support import codes, write_manifest
from continuous_assurance.contract_validation.policy_evaluation import evaluate_policies

from continuous_assurance.contract_validation.repository.policy_bindings import (
    validate_policy_bindings,
)
from continuous_assurance.contract_validation.repository.semantic_area import (
    validate_semantic_area,
)


def replace_member(root, binding, text):
    (root / binding["path"]).write_text(text)


def test_undefined_entrypoint_is_rejected_by_binding_validation(
    repository, package
):
    root, manifest = package
    manifest["policies"][0]["entrypoint"] = "data.totally.wrong.path"
    write_manifest(root, manifest)
    errors = validate_semantic_area(repository, root)
    assert codes(errors) == ["corpus.policy-binding-invalid"]
    assert errors[0]["pointer"] == "/policies/0/entrypoint"
    assert "does not refer to a rule or policy decision" in errors[0]["message"]


@pytest.mark.parametrize("broken_index", [0, 1])
def test_policy_compilation_failure_stops_entrypoint_checks(repository, package, broken_index):
    root, manifest = package
    second = {
        "path": "validation-policy/other.rego",
        "phase": "graph",
        "entrypoint": "data.other.diagnostics",
    }
    replace_member(root, second, "package other\nimport rego.v1\ndiagnostics := set()\n")
    manifest["policies"].append(second)
    replace_member(root, manifest["policies"][broken_index], "package broken\ndiagnostics := [\n")
    manifest["policies"][0]["entrypoint"] = "data.missing.decision"
    write_manifest(root, manifest)
    errors = validate_semantic_area(repository, root)
    assert codes(errors) == ["corpus.policy-binding-invalid"]
    assert errors[0]["pointer"] == "/policies"
    assert "rego_parse_error" in errors[0]["message"]


def test_binding_failures_do_not_depend_on_package_directory(repository, package, tmp_path):
    root, manifest = package
    replace_member(root, manifest["policies"][0], "package broken\ndiagnostics := [\n")
    relocated = tmp_path / "relocated"
    shutil.copytree(root, relocated)
    first = validate_semantic_area(repository, root)
    assert first == validate_semantic_area(repository, relocated)
    assert manifest["policies"][0]["path"] in first[0]["message"]
    assert str(root) not in first[0]["message"]


@pytest.mark.parametrize("fault,field", [
    ("unowned-code", "prerequisite_codes"),
    ("comment-only-code", "prerequisite_codes"),
    ("source-native-check", "requires_checks"),
])
def test_package_and_execution_share_binding_rules(repository, package, graph, source_facts, fault, field):
    root, manifest = package
    binding = manifest["policies"][0]
    if fault == "source-native-check":
        binding.update(phase="source", requires_checks=["facet-ownership"])
    else:
        code = "other.unavailable" if fault == "unowned-code" else "example.unavailable"
        binding["prerequisite_codes"] = [code]
        module = root / binding["path"]
        declaration = f'literal := "{code}"' if fault == "unowned-code" else f'# "{code}"'
        module.write_text(module.read_text() + "\n" + declaration + "\n")
    write_manifest(root, manifest)
    phase = binding["phase"]
    findings = (
        validate_semantic_area(repository, root),
        evaluate_policies(repository, root, phase, source_facts if phase == "source" else graph),
    )
    for errors in findings:
        assert codes(errors) == ["corpus.policy-binding-invalid"]
        assert errors[0]["pointer"] == f"/policies/0/{field}"


def test_package_compilation_uses_runtime_capabilities(repository, package, graph):
    root, manifest = package
    replace_member(root, manifest["policies"][0],
                   "package example\nimport rego.v1\ndiagnostics := time.now_ns()\n")
    checked = validate_semantic_area(repository, root)
    evaluated = evaluate_policies(repository, root, "graph", graph)
    assert codes(checked) == ["corpus.policy-binding-invalid"]
    assert codes(evaluated) == ["corpus.policy-evaluation-failed"]
    assert all("undefined function time.now_ns" in errors[0]["message"] for errors in (checked, evaluated))


@pytest.mark.parametrize("expression,name", [
    ('json.verify_schema({"$ref":"file:///no/such/fixture.json"})', "json.verify_schema"),
    ('json.match_schema({}, {"$ref":"file:///no/such/fixture.json"})', "json.match_schema"),
])
def test_schema_file_access_is_rejected_before_check_or_eval(repository, package, graph, expression, name):
    root, manifest = package
    replace_member(root, manifest["policies"][0],
                   "package example\nimport rego.v1\ndiagnostics := " + expression + "\n")
    checked = validate_semantic_area(repository, root)
    evaluated = evaluate_policies(repository, root, "graph", graph)
    assert codes(checked) == ["corpus.policy-binding-invalid"]
    assert codes(evaluated) == ["corpus.policy-evaluation-failed"]
    assert all("undefined function " + name in errors[0]["message"] for errors in (checked, evaluated))


@pytest.mark.parametrize("field,value,phase", [
    ("prerequisite_codes", ["example.absent-literal"], "graph"),
    ("requires_checks", ["facet-ownership"], "source"),
])
def test_metadata_fault_does_not_hide_an_undefined_decision(repository, package, field, value, phase):
    root, manifest = package
    manifest["policies"][0].update(entrypoint="data.missing.decision", phase=phase, **{field: value})
    write_manifest(root, manifest)
    errors = validate_semantic_area(repository, root)
    assert len(errors) == 2
    assert {d["code"] for d in errors} == {"corpus.policy-binding-invalid"}
    assert {d["pointer"] for d in errors} == {f"/policies/0/{field}", "/policies/0/entrypoint"}
    assert any("does not refer to a rule or policy decision" in d["message"] for d in errors)


def test_undeclared_shared_module_is_not_loaded(repository, package, graph, tmp_path):
    tooling = tmp_path / "tooling"
    shutil.copytree(repository / "contracts/continuous-assurance", tooling / "contracts/continuous-assurance")
    (tooling / "contracts/continuous-assurance/validation-policy/undeclared.rego").write_text("broken Rego")
    assert validate_semantic_area(tooling, package[0]) == []
    assert evaluate_policies(tooling, package[0], "graph", graph) == []


def test_empty_policy_bindings_need_no_evaluator(repository, package, monkeypatch):
    root, _ = package
    monkeypatch.setenv("OPA", str(root / "not-installed"))
    assert validate_policy_bindings(root, [], repository=repository, owner="example", version="0.1.0", phase="graph") == []


def test_independent_entrypoint_and_member_errors_aggregate(repository, package):
    root, manifest = package
    manifest["policies"][0]["entrypoint"] = "data.missing.first"
    second = {
        "path": "validation-policy/other.rego",
        "phase": "graph",
        "entrypoint": "data.missing.second",
    }
    replace_member(
        root, second, "package other\nimport rego.v1\ndiagnostics := set()\n"
    )
    manifest["policies"].append(second)
    write_manifest(root, manifest)
    (root / "semantic-model.md").unlink()
    errors = validate_semantic_area(repository, root)
    assert codes(errors) == [
        "corpus.member-unreadable",
        "corpus.policy-binding-invalid",
        "corpus.policy-binding-invalid",
    ]
    assert [item["pointer"] for item in errors] == [
        "/model",
        "/policies/0/entrypoint",
        "/policies/1/entrypoint",
    ]


def test_unusable_module_stops_only_its_phase_checks(repository, package):
    root, manifest = package
    (root / manifest["policies"][0]["path"]).unlink()
    source = {
        "path": "validation-policy/source.rego",
        "phase": "source",
        "entrypoint": "data.missing.source",
    }
    replace_member(
        root, source, "package example_source\nimport rego.v1\ndiagnostics := set()\n"
    )
    manifest["policies"].append(source)
    write_manifest(root, manifest)
    errors = validate_semantic_area(repository, root)
    assert codes(errors) == [
        "corpus.member-unreadable",
        "corpus.policy-binding-invalid",
    ]
    assert [item["pointer"] for item in errors] == [
        "/policies/0",
        "/policies/1/entrypoint",
    ]


def test_same_phase_modules_can_supply_a_shared_decision(repository, package):
    root, manifest = package
    helper = {
        "path": "validation-policy/helper.rego",
        "phase": "graph",
        "entrypoint": "data.example.diagnostics",
    }
    replace_member(root, helper, "package helper\nimport rego.v1\nempty := set()\n")
    manifest["policies"].append(helper)
    replace_member(
        root,
        manifest["policies"][0],
        "package example\nimport rego.v1\ndiagnostics := data.helper.empty\n",
    )
    write_manifest(root, manifest)
    assert validate_semantic_area(repository, root) == []


def test_missing_evaluator_is_an_environment_failure(repository, package, monkeypatch):
    from continuous_assurance.contract_validation.repository.policy_bindings import (
        PolicyEvaluatorError,
    )

    root, _ = package
    monkeypatch.setenv("OPA", str(root / "not-installed"))
    with pytest.raises(PolicyEvaluatorError, match="OPA 1.8"):
        validate_semantic_area(repository, root)


def test_policy_binding_timeout_returns_a_diagnostic(repository, package, monkeypatch):
    from continuous_assurance.contract_validation.repository import policy_bindings

    root, _ = package

    original = policy_bindings.run_policy

    def timeout(command, **kwargs):
        if command[1] in {"check", "build"}:
            raise PolicyResourceError("OPA exceeded the per-process policy execution time limit.")
        return original(command, **kwargs)

    monkeypatch.setattr(policy_bindings, "run_policy", timeout)
    errors = validate_semantic_area(repository, root)
    assert codes(errors) == ["corpus.policy-binding-invalid"]
    assert "per-process policy execution time limit" in errors[0]["message"]
