"""Explicitly validate imported lifecycle claims without rewriting model records."""

from continuous_assurance.model_lifecycle.authority import (
    passing, read_record, verify_applicability, verify_recorded, verify_unchanged,
)
from continuous_assurance.model_lifecycle.local_validation import (
    qualification_record, remember_validation,
)
from continuous_assurance.model_workspace.scope import areas, extend
from continuous_assurance.model_lifecycle.workspace import GROUPS
from continuous_assurance.repository_files import InputError, software_release
from ..errors import ToolError


def verify(tool):
    if not tool.exclusive:
        raise ToolError("lifecycle.exclusive-access-required",
                        "Declare single-writer operation with --exclusive and keep model inputs stable during local validation.")
    loaded = tool._loaded()
    qualification, validation, original, basis = verify_recorded(tool.workspace, loaded, require_local=False)
    state, state_raw = read_record(tool.workspace, "state.yaml", "model-lifecycle-state")
    if state != tool.state or state_raw != original[0]:
        raise ToolError("lifecycle.read-drift", "Workflow state changed before local validation; reopen it with stable inputs.")
    guard = verify_applicability(tool.workspace, validation["current_qualification"], basis)
    baseline = _current_baseline(tool, qualification, loaded, basis)
    current = tool.state["attempt"]
    model = tool._model_check(current, basis, loaded, software_release(), fresh=True)
    records = tool._record_check(current, basis, extra_records=baseline["coverage"] if baseline else ())
    checks = {"source": {"outcome": "pass", "coverage": "complete", "diagnostics": [], "skipped": []},
              "model": model, "records": records}
    if not passing(checks):
        codes = sorted({item["code"] for check in checks.values() for item in check["diagnostics"]})
        raise ToolError("lifecycle.local-validation-failed",
                        "Local validation did not pass: " + ", ".join(codes[:20])
                        + ". Use validate-model for model diagnostics and repair records through their owning workflow.")

    guard.verify()
    loaded.verify_unchanged()
    verify_unchanged(tool.workspace, loaded, original, basis)
    remember_validation(tool.workspace, "qualification", qualification_record(tool.state, original[1]))
    if baseline is not None:
        remember_validation(tool.workspace, "baseline", baseline)
    return {"operation": "lifecycle.verify-local", "outcome": "pass", "verification": "locally-verified",
            "baseline_verified": baseline is not None, "model_records_changed": False}


def _current_baseline(tool, qualification, loaded, basis):
    """Select a complete baseline describing the same source and checked records.

    Public baseline metadata can select neither another revision nor a smaller
    record set. Return no baseline when current checks cannot cover its inputs.
    """
    if not tool.state.get("last_success"):
        return None
    from .maintenance import _capture_baseline, _planning_baseline
    try:
        baseline = _planning_baseline(tool, require_local=False)
        phases = tool.state["phases"]
        required = {group: f"construction/{group}/handoff.md" for group in GROUPS}
        required["reconciliation"] = "reconciliation.md"
        construction_scope = phases.get("reconciliation", {}).get("scope")
        if construction_scope != baseline["scope"]:
            if (construction_scope is None or "maintenance.md" not in baseline["coverage"]
                    or extend(baseline["scope"], {"areas": areas(construction_scope)})[1]):
                return None
        for name, path in required.items():
            phase = phases.get(name)
            if (not phase or phase["record"] != path or phase["scope"] != construction_scope
                    or phase["decision"]["outcome"] != "complete" or phase["decision"]["self_review"] != "pass"):
                return None
        paths = set(basis["records"]["paths"]) - {"review.md"}
        if (baseline["source_revision"] != qualification["source_revision"]
                or set(phases["reconciliation"]["groups"]) != set(GROUPS)
                or not {*required.values(), "source-inventory.yaml"} <= paths
                or set(baseline["receipt"]["basis"]["records"]["paths"]) != paths
                or set(baseline["coverage"]) != paths - {"source-inventory.yaml"}):
            return None
        revision = qualification["source_revision"]
        for boundary in ("entry", "completion"):
            observation = baseline["receipt"][boundary]
            if (observation["outcome"] != "pass" or observation["repository"] != revision["repository"]
                    or observation.get("expected_commit") != revision["commit"]
                    or observation.get("observed_commit") != revision["commit"]):
                return None
        _capture_baseline(tool, baseline, loaded, basis)
        return baseline
    except (ToolError, InputError):
        return None
