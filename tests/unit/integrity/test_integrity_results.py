"""Unit tests for ownership of mutable payloads returned by integrity results.

Constructed phase evidence isolates the report boundary from compiler and OPA
integration, which is covered by the integrity integration suite.
"""

from copy import deepcopy

from continuous_assurance.diagnostics import diagnostic
from continuous_assurance.integrity_engine import PhaseResult, validation_result


def test_reports_do_not_share_mutable_payloads_with_phase_results_or_each_other():
    inputs = {"files": [{"repository": "repo:corpus", "path": "perspective.md"}]}
    scope = {"files": inputs["files"], "perspectives": ["system:perspective"]}
    warning = {
        **diagnostic("corpus.advisory", "Original advice"),
        "severity": "warning",
    }
    source = PhaseResult("source", inputs, scope, (warning,), (), ())
    graph = PhaseResult("graph", inputs, scope, (), (), ())
    baseline = validation_result(source, graph, compilation_complete=True)
    report = validation_result(source, graph, compilation_complete=True)
    evidence = deepcopy((source, graph))

    report["inputs"]["files"][0]["path"] = "changed.md"
    report["scope"]["files"][0]["path"] = "changed-scope.md"
    report["scope"]["perspectives"].append("system:another")
    report["diagnostics"][0]["message"] = "Changed advice"

    assert (source, graph) == evidence
    assert validation_result(source, graph, compilation_complete=True) == baseline
    assert baseline["outcome"] == "pass" and baseline["coverage"] == "complete"
