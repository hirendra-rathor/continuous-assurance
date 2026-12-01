"""Construct the existing validation-result exchange without importing the compiler."""

from copy import deepcopy

from continuous_assurance.contract_validation.schema_uris import schema_id
from ..diagnostics import diagnostic, ordered_diagnostics
from .models import PhaseResult


def validation_result(
    source: PhaseResult,
    graph: PhaseResult,
    *,
    compilation_complete: bool,
    diagnostics=(),
) -> dict:
    """Combine phase evidence and caller-supplied compilation status.

    The integration caller supplies the compiler's completeness and diagnostics.
    This function neither runs compilation nor grants publication authority.
    """
    errors = [*source.diagnostics, *graph.diagnostics, *diagnostics]
    agrees = source.inputs == graph.inputs and source.scope == graph.scope
    agrees = agrees and source.phase == "source" and graph.phase == "graph"
    if not agrees:
        errors.append(
            diagnostic(
                "corpus.integrity-input-invalid",
                "Source and graph results must cover the same inputs and scope in their respective phases.",
            )
        )
    phases = []
    if source.complete:
        phases.append("source")
    if compilation_complete:
        phases.append("compilation")
    if graph.complete:
        phases.append("graph")
    complete = agrees and len(phases) == 3
    errors = ordered_diagnostics(errors)
    return deepcopy(
        {
            "schema": schema_id("validation-result"),
            "inputs": source.inputs,
            "scope": source.scope,
            "coverage": "complete" if complete else "partial",
            "phases": phases if agrees else [],
            "outcome": "fail"
            if any(d["severity"] == "error" for d in errors)
            else "pass"
            if complete
            else "incomplete",
            "diagnostics": errors,
        }
    )
