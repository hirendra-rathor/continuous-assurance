"""Describe workflow progress from existing starts, decisions, and handoffs."""

from .workspace import GROUPS, UNFINISHED_OUTCOMES


def construction_not_started(state):
    """A refused first entry can leave a state record without any modeling work."""
    return not any(state.get(key) for key in ("attempt", "phases", "last_success", "source_change"))


def progress(state):
    phases = state.get("phases", {})
    completed = [group for group in GROUPS if phases.get(group, {}).get("decision", {}).get("outcome") == "complete"]
    reconciliation = phases.get("reconciliation", {})
    attempt = state.get("attempt", {})
    active = attempt.get("outcome") in UNFINISHED_OUTCOMES
    full = set(completed) == set(GROUPS) and set(reconciliation.get("groups", ())) == set(GROUPS)
    if state.get("source_change") or attempt.get("outcome") == "abandoned":
        status = "rebuild-required"
    elif active or not full or reconciliation.get("applicability") == "stale":
        status = "incomplete"
    else:
        status = "complete"
    result = {"state": status, "completed_groups": completed, "remaining_groups": [g for g in GROUPS if g not in completed],
              "reconciled_groups": reconciliation.get("groups", []),
              "handoffs": [phases[g]["record"] for g in completed]}
    if active or attempt.get("outcome") == "abandoned":
        result.update(phase=attempt["operation"], record=attempt["record"], next_action=attempt["action"])
    if state.get("source_change"):
        result["next_action"] = state["source_change"]
    elif active:
        result["resume_attempt"] = attempt["id"]
    if status == "complete" and state.get("last_success"):
        result["baseline"] = state["last_success"]["source_revision"]["commit"]
    return result
