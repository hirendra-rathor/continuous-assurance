"""Evaluate independent source and graph phases over one captured policy plan."""

from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from ..contract_validation.policy_process import policy_execution_scope
from ..contract_validation.corpus.source_checks import prepare_sources
from ..corpus_preparation import PreparedCorpus
from ..contract_validation.policy_runtime import evaluate_bundle
from ..contract_validation.schemas import (
    payload_validation_scope, schema_validator, validate_payload,
)
from ..diagnostics import diagnostic, ordered_diagnostics
from ..source_models import FileSelection
from .bindings import input_errors, source_bytes
from .checks import GRAPH_CHECKS
from .models import PhaseResult, PolicyPlan


def _scope(plan, scope, tooling_root):
    expected = {
        "perspectives": [],
        "files": [f.binding() for f in sorted(plan.corpus_files)],
    }
    if scope is None:
        return expected, []
    validator = schema_validator(tooling_root, "validation-result")
    valid = validator.evolve(schema=validator.schema["properties"]["scope"]).is_valid(
        scope
    )
    if (
        not valid
        or {FileSelection(**f) for f in scope["files"]} != set(plan.corpus_files)
        or len(scope["files"]) != len(plan.corpus_files)
    ):
        return expected, [
            diagnostic(
                "corpus.integrity-input-invalid",
                "Validation scope must retain the selected corpus files and use the scope contract.",
                pointer="/scope",
            )
        ]
    return {**expected, "perspectives": sorted(scope["perspectives"])}, []


def _evaluate(phase, facts, plan, scope, tooling_root, preparation=None):
    scope, faults = _scope(plan, scope, tooling_root)
    errors = list(faults)
    locations = defaultdict(list)
    perspective_ids = set()
    completed = []
    blocked = [name for p, name in plan.blocked if p == phase]
    failed_checks = set()

    def record_findings(findings, prerequisite_codes):
        errors.extend(findings)
        unavailable = {d["code"] for d in findings} & set(prerequisite_codes)
        blocked.extend(sorted(unavailable))
        return bool(unavailable)

    def result():
        linked = []
        for item in errors:
            candidates = locations.get(item.get("subject"), [])
            linked.append(
                {**item, "location": candidates[0]}
                if "location" not in item and len(candidates) == 1
                else item
            )
        return PhaseResult(
            phase,
            plan.inputs,
            scope,
            tuple(ordered_diagnostics([*plan.diagnostics, *linked])),
            tuple(sorted(set(completed))),
            tuple(sorted(set(blocked))),
        )

    if facts is None:
        blocked.append(f"{phase}-facts")
        return result()
    invalid = validate_payload(tooling_root, f"{phase}-facts", facts)
    errors.extend(invalid)
    if invalid or faults:
        blocked.append(f"{phase}-boundary")
        return result()
    mismatched = input_errors(facts, plan)
    errors.extend(mismatched)
    if mismatched:
        blocked.append(f"{phase}-inputs")
        return result()
    if not facts["complete"]:
        blocked.append(f"{phase}-completeness")
    scope_complete = facts["complete"]
    if phase == "source":
        mismatched = source_bytes(facts, plan)
        errors.extend(mismatched)
        if mismatched:
            blocked.append("source-capture")
            return result()
        prepared = preparation.declarations if preparation is not None and preparation.usable else prepare_sources(
            tooling_root,
            facts,
            corpus_files=plan.corpus_files,
            area_models=dict(plan.area_models),
            area_bindings={area.id: area for area in plan.areas},
        )
        errors.extend(prepared.diagnostics)
        if not prepared.usable:
            blocked.append("source-structure")
            return result()
        for declaration in prepared.declarations:
            if "id" in declaration.value:
                locations[declaration.value["id"]].append(declaration.location)
            if declaration.value.get("node_kind") == "perspective":
                perspective_ids.add(declaration.value["id"])
        completed.append("source-structure")
        if not prepared.declarations_complete:
            blocked.append("source-declarations")
            scope_complete = False
    else:
        for record in [*facts["nodes"], *facts["claims"]]:
            locations[record["id"]].append(record["location"])
            if record.get("node_kind") == "perspective":
                perspective_ids.add(record["id"])
        for check in GRAPH_CHECKS:
            findings = check.evaluate(tooling_root, facts, plan)
            completed.append(check.name)
            if record_findings(findings, check.prerequisite_codes):
                failed_checks.add(check.name)
    missing_perspectives = set(scope["perspectives"]) - perspective_ids
    if missing_perspectives and scope_complete:
        errors.append(
            diagnostic(
                "corpus.integrity-input-invalid",
                "Requested Perspectives must be present in the supplied candidate scope: "
                + ", ".join(sorted(missing_perspectives))
                + ".",
                pointer="/scope/perspectives",
            )
        )
        blocked.append(f"{phase}-scope")
    for bundle in plan.bundles:
        if bundle.phase != phase:
            continue
        # OPA evaluates a decision across the whole module closure. An alias
        # cannot bypass another binding's native prerequisites for that decision.
        gated = {binding.entrypoint for binding in bundle.bindings
                 if set(binding.requires_checks) & failed_checks
                 or not set(binding.requires_checks) <= set(completed)}
        blocked.extend(sorted(gated))
        bindings = tuple(binding for binding in bundle.bindings if binding.entrypoint not in gated)
        if not bindings:
            continue
        evaluated = evaluate_bundle(tooling_root, replace(bundle, bindings=bindings), facts)
        errors.extend(evaluated.diagnostics)
        blocked.extend(evaluated.prerequisite_failures)
        completed.extend(evaluated.completed)
        blocked.extend(evaluated.blocked)
    return result()


@payload_validation_scope()
@policy_execution_scope()
def evaluate_source(
    source_facts: dict | PreparedCorpus,
    policies: PolicyPlan,
    scope: dict | None = None,
    *,
    tooling_root: Path,
) -> PhaseResult:
    """Evaluate safe source facts and every selected area's source policies."""
    preparation = source_facts if isinstance(source_facts, PreparedCorpus) else None
    facts = preparation.source_facts if preparation is not None else source_facts
    if preparation is not None and (
        preparation.loaded.corpus_files != policies.corpus_files
        or preparation.loaded.areas != policies.areas
    ):
        # The fact/policy boundary below still checks input bindings and bytes.
        # Different decoding selections cannot reuse prepared declarations.
        preparation = None
    return _evaluate("source", facts, policies, scope, tooling_root, preparation)


@payload_validation_scope()
@policy_execution_scope()
def evaluate_graph(
    graph_facts: dict | None,
    policies: PolicyPlan,
    scope: dict | None = None,
    *,
    tooling_root: Path,
) -> PhaseResult:
    """Evaluate supplied graph facts; partial projections remain diagnostic-only."""
    return _evaluate("graph", graph_facts, policies, scope, tooling_root)
