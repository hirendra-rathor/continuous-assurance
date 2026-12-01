"""Exercise captured policy bundles at the Python/OPA execution boundary.

Real OPA evaluates small test policies; domain integrity rules are exercised in
separate policy-family tests. These cases verify capture, status, ownership,
and deterministic execution diagnostics.
Executable-scope isolation uses a substitute at the subprocess capability boundary.
Executable selection against wheel metadata has its own unit suite.
"""

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import subprocess
import sys
from threading import Barrier

import pytest

from continuous_assurance.contract_validation.policy_process import PolicyResourceError

from continuous_assurance.contract_validation.policy_runtime import (
    PolicyBinding,
    PolicyBundle,
    evaluate_bundle,
    opa_execution_scope,
)
from continuous_assurance.contract_validation import policy_runtime
from continuous_assurance.contract_validation.repository.policy_bindings import PolicyEvaluatorError
from continuous_assurance.source_models import CapturedFile, FileSelection


def test_new_builtin_in_an_allowed_family_is_not_implicitly_permitted(monkeypatch):
    import json
    from continuous_assurance.contract_validation import policy_capabilities

    document = {"builtins": [{"name": name} for name in
                ("json.unmarshal", "json.future_file_reader", "strings.render_template",
                 "json.verify_schema", "json.match_schema")]}
    monkeypatch.setattr(policy_capabilities, "run_policy", lambda *a, **k:
                        subprocess.CompletedProcess([], 0, json.dumps(document), ""))
    selected = policy_capabilities.deterministic_capabilities.__wrapped__("substitute")
    assert selected["builtins"] == [{"name": "json.unmarshal"}]
    assert selected["allow_net"] == []


def test_many_entrypoints_share_one_budget_and_cannot_report_a_pass(repository, graph, monkeypatch):
    from continuous_assurance.contract_validation import policy_process
    from continuous_assurance.contract_validation.policy_executable import opa_executable

    # Discovery is qualified separately; hold it fixed for this entrypoint budget.
    policy_runtime.deterministic_capabilities(opa_executable())
    captured = bundle("package example\nimport rego.v1\n" +
                      "\n".join(f"d{i} := set()" for i in range(30)))
    captured = replace(captured, bindings=tuple(
        PolicyBinding(f"data.example.d{i}", captured.modules[0].source) for i in range(30)))
    monkeypatch.setattr(policy_process, "POLICY_TOTAL_SECONDS", 0.25)
    result = evaluate_bundle(repository, captured, graph)
    assert not result.complete and result.blocked
    assert len(result.completed) + len(result.blocked) == 30
    assert {d["code"] for d in result.diagnostics} == {"corpus.policy-evaluation-failed"}
    assert all("aggregate policy execution time budget" in d["message"] for d in result.diagnostics)


def test_large_policy_output_is_blocked_and_independent_decisions_continue(repository, graph, monkeypatch):
    from continuous_assurance.contract_validation import policy_process
    from continuous_assurance.contract_validation.policy_executable import opa_executable

    policy_runtime.deterministic_capabilities(opa_executable())
    captured = bundle('package example\nimport rego.v1\ndiagnostics := ["x" | some i in numbers.range(1, 10000)]\nother := set()')
    captured = replace(captured, bindings=(captured.bindings[0],
                       PolicyBinding("data.example.other", captured.modules[0].source)))
    monkeypatch.setattr(policy_process, "POLICY_STDOUT_BYTES", 4096)
    result = evaluate_bundle(repository, captured, graph)
    assert result.blocked == ("data.example.diagnostics",)
    assert result.completed == ("data.example.other",)
    assert "output byte limit" in result.diagnostics[0]["message"]


def bundle(text, *, owner="example"):
    source = FileSelection("repo:tooling", "policy.rego")
    return PolicyBundle(
        owner,
        "0.1.0",
        "graph",
        (CapturedFile(source, text.encode()),),
        (PolicyBinding("data.example.diagnostics", source),),
        origin=source,
    )


def test_configured_executable_is_isolated_and_restored_after_failure(repository, graph, tmp_path, monkeypatch):
    paths = [tmp_path / name for name in ("opa-one", "opa-two")]
    for path in paths:
        path.symlink_to(sys.executable)
    monkeypatch.setenv("OPA", "/missing/ambient/opa")
    barrier = Barrier(2)
    class SelectedExecutable(Exception):
        pass
    def inspect(executable):
        raise SelectedExecutable(executable)
    monkeypatch.setattr(policy_runtime, "deterministic_capabilities", inspect)
    captured = bundle("package example\nimport rego.v1\ndiagnostics := set()\n")
    def evaluate(path):
        with pytest.raises(SelectedExecutable) as selected:
            with opa_execution_scope(str(path)):
                barrier.wait(timeout=5)
                evaluate_bundle(repository, captured, graph)
        assert str(selected.value) == str(path)
        with pytest.raises(PolicyEvaluatorError, match="OPA 1.8"):
            evaluate_bundle(repository, captured, graph)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(evaluate, paths))


def test_captured_bytes_survive_file_changes_and_facts_remain_unchanged(
    repository, graph, tmp_path
):
    path = tmp_path / "policy.rego"
    path.write_text("package example\nimport rego.v1\ndiagnostics := set()\n")
    captured = bundle(path.read_text())
    path.write_text("invalid Rego")
    before = deepcopy(graph)
    first = evaluate_bundle(repository, captured, graph)
    path.unlink()
    assert evaluate_bundle(repository, captured, graph) == first
    assert first.complete and first.diagnostics == ()
    assert first.completed == ("data.example.diagnostics",)
    assert graph == before


def test_compile_failures_use_stable_captured_module_names(repository, graph):
    captured = bundle("package broken\nimport rego.v1\ndiagnostics := [\n")
    first = evaluate_bundle(repository, captured, graph)
    second = evaluate_bundle(repository, captured, graph)
    assert first == second
    message = first.diagnostics[0]["message"]
    assert "rego_parse_error" in message
    assert "repo:tooling:policy.rego" in message
    assert "corpus-policy-" not in message and "module-0.rego" not in message


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Requires Linux hard address-space enforcement")
def test_real_opa_allocation_failure_blocks_the_decision(repository, graph):
    # OPA implements bits.lsh through big.Int.Lsh: this asks for one 4 GiB
    # backing allocation, rejected before population by the 2 GiB address-space
    # limit. Never run this allocation on macOS.
    captured = bundle("package example\nimport rego.v1\n"
                      "diagnostics := [] if { bits.lsh(1, 34359738368) > 0 }\n")
    result = evaluate_bundle(repository, captured, graph)
    assert not result.complete and result.completed == ()
    assert result.blocked == ("data.example.diagnostics",)
    assert {finding["code"] for finding in result.diagnostics} == {"corpus.policy-evaluation-failed"}
    assert any("memory" in finding["message"].lower() for finding in result.diagnostics)


@pytest.mark.parametrize("failure, detail", [
    ("timeout", "OPA exceeded the per-process policy execution time limit."),
    ("malformed-json", "OPA returned malformed JSON."),
    ("unicode", "repo:tooling:policy.rego: café is invalid"),
])
def test_execution_failures_keep_the_reason_and_utf8(
    repository, graph, monkeypatch, failure, detail
):
    original = policy_runtime.run_policy

    def run(command, **kwargs):
        if command[1] != "eval":
            return original(command, **kwargs)
        if failure == "timeout":
            raise PolicyResourceError("OPA exceeded the per-process policy execution time limit.")
        if failure == "malformed-json":
            return subprocess.CompletedProcess(command, 0, stdout="{", stderr="")
        module = command[command.index("--data") + 1]
        return subprocess.CompletedProcess(command, 1, stdout="", stderr=f"{module}: café is invalid")

    monkeypatch.setattr(policy_runtime, "run_policy", run)
    result = evaluate_bundle(repository, bundle("package example\nimport rego.v1\ndiagnostics := set()"), graph)
    assert result.blocked == ("data.example.diagnostics",)
    assert result.diagnostics[0]["message"] == f"data.example.diagnostics: {detail}"


def test_semantic_rejection_is_a_completed_check(repository, graph):
    captured = bundle(
        """package example
import rego.v1
diagnostics := {{"owner": "corpus", "code": "corpus.facet-owner-invalid", "severity": "error", "message": "Invalid owner"}}
""",
        owner="corpus",
    )
    result = evaluate_bundle(repository, captured, graph)
    assert result.complete
    assert result.diagnostics[0]["code"] == "corpus.facet-owner-invalid"
    assert result.completed == ("data.example.diagnostics",)


def test_prerequisite_codes_apply_only_to_the_emitting_binding(repository, graph):
    captured = bundle('''package example
import rego.v1
diagnostics := {{"owner":"example", "code":"example.unavailable", "severity":"error", "message":"Content finding"}}
other := set()
''')
    captured = replace(captured, bindings=(
        captured.bindings[0],
        PolicyBinding("data.example.other", captured.modules[0].source, ("example.unavailable",)),
    ))
    result = evaluate_bundle(repository, captured, graph)
    assert result.completed == ("data.example.diagnostics", "data.example.other")
    assert result.prerequisite_failures == ()
    captured = replace(captured, bindings=(replace(captured.bindings[0], prerequisite_codes=("example.unavailable",)),))
    assert evaluate_bundle(repository, captured, graph).prerequisite_failures == ("example.unavailable",)


def test_invalid_metadata_blocks_every_alias_of_the_decision(repository, graph):
    captured = bundle('''package example
import rego.v1
diagnostics := {{"owner":"example", "code":"example.dependent", "severity":"error", "message":"Dependent entry ran"}}
independent := set()
''')
    first = captured.bindings[0]
    captured = replace(captured, bindings=(
        replace(first, prerequisite_codes=("example.absent",), pointer="/policies/0"),
        replace(first, pointer="/policies/1"),
        replace(first, entrypoint="data.example.independent", pointer="/policies/2"),
    ))
    result = evaluate_bundle(repository, captured, graph)
    assert result.completed == ("data.example.independent",)
    assert result.blocked == ("data.example.diagnostics",)
    assert not result.complete
    assert [d["code"] for d in result.diagnostics] == ["corpus.policy-binding-invalid"]
    assert result.diagnostics[0]["pointer"] == "/policies/0/prerequisite_codes"


@pytest.mark.parametrize(
    "text,code",
    [
        ("diagnostics := null", "corpus.policy-result-invalid"),
        ("diagnostics := time.now_ns()", "corpus.policy-evaluation-failed"),
        ('diagnostics := rand.intn("seed", 10)', "corpus.policy-evaluation-failed"),
    ],
)
def test_evaluation_failure_records_blocked_entrypoint(repository, graph, text, code):
    result = evaluate_bundle(
        repository, bundle("package example\nimport rego.v1\n" + text), graph
    )
    assert not result.complete and result.completed == ()
    assert result.blocked == ("data.example.diagnostics",)
    assert result.diagnostics[0]["code"] == code
    assert result.diagnostics[0]["location"]["path"] == "policy.rego"


@pytest.mark.parametrize("failure", ["compile", "timeout", "result"])
@pytest.mark.parametrize("has_origin", [True, False])
def test_shared_entrypoint_failure_uses_declared_origin(
    repository, graph, monkeypatch, failure, has_origin
):
    first = FileSelection("repo:tooling", "first.rego")
    second = FileSelection("repo:tooling", "second.rego")
    origin = FileSelection("repo:tooling", "area/manifest.yaml")
    captured = PolicyBundle(
        "example",
        "0.1.0",
        "graph",
        (
            CapturedFile(first, b"package example\nimport rego.v1\nhelper := true\n"),
            CapturedFile(
                second,
                b"invalid Rego"
                if failure == "compile"
                else b"package example\nimport rego.v1\ndiagnostics := null\n",
            ),
        ),
        tuple(
            PolicyBinding("data.example.diagnostics", item) for item in (first, second)
        ),
        origin=origin if has_origin else None,
    )
    if failure == "timeout":
        run = policy_runtime.run_policy

        def timeout(command, **kwargs):
            if command[1] == "eval":
                assert command[1] == "eval"
                raise PolicyResourceError("OPA exceeded the per-process policy execution time limit.")
            return run(command, **kwargs)

        monkeypatch.setattr(
            "continuous_assurance.contract_validation.policy_runtime.run_policy",
            timeout,
        )
    result = evaluate_bundle(repository, captured, graph)
    assert not result.complete and result.completed == ()
    assert result.blocked == ("data.example.diagnostics",)
    assert len(result.diagnostics) == 1
    finding = result.diagnostics[0]
    assert finding["code"] == (
        "corpus.policy-result-invalid"
        if failure == "result"
        else "corpus.policy-evaluation-failed"
    )
    if has_origin:
        assert {
            key: finding["location"][key] for key in ("repository", "path")
        } == origin.binding()
    else:
        assert "location" not in finding


@pytest.mark.parametrize(
    "change", ["unbound", "duplicate", "query", "owner", "release", "empty-software-release"]
)
def test_invalid_bundle_cannot_execute(repository, graph, monkeypatch, change):
    captured = bundle("package example\nimport rego.v1\ndiagnostics := set()")
    if change == "unbound":
        captured = replace(captured, modules=())
    elif change == "duplicate":
        captured = replace(captured, modules=captured.modules * 2)
    elif change == "query":
        captured = replace(
            captured, bindings=(PolicyBinding("true", captured.modules[0].source),)
        )
    elif change == "owner":
        captured = replace(captured, owner="area:example")
    elif change == "empty-software-release":
        captured = replace(captured, owner="corpus", version="")
    else:
        captured = replace(captured, version="latest")
    monkeypatch.setattr(
        "continuous_assurance.contract_validation.policy_runtime.run_policy",
        lambda *a, **kw: pytest.fail("Invalid bundle reached OPA"),
    )
    result = evaluate_bundle(repository, captured, graph)
    assert not result.complete
    assert {d["code"] for d in result.diagnostics} == {"corpus.policy-binding-invalid"}
