"""Attribute retained inference observations without adding overlapping views.

The operator inventories required sessions and chooses one usage view per session.
This module consumes the existing analyzer's identity-bearing records; it never
invokes a model or converts retrieval payload estimates into inference usage.
"""

from __future__ import annotations

from pathlib import Path

from continuous_assurance.yaml_loader import load_yaml

from .analysis import _merge_usage, _sum_usage
from .records import WORKER_EFFORT, MeasurementError, validate


MODEL_ROLES = {"modeler", "helper", "repair"}
COUNTERS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")


def settings_record(requested: dict, observed: list[dict], *, worker: bool = True,
                    launched: dict | None = None) -> dict:
    """Keep requested, launch, and observed settings separate, including unknowns."""
    fields = ("model", "effort", "service_tier")
    request = {key: requested.get(key) for key in fields}
    launch = {key: (launched or {}).get(key) for key in fields}
    checks = []
    for context in observed or [{}]:
        for key in fields:
            value = context.get(key)
            expected = WORKER_EFFORT if worker and key == "effort" else request[key]
            checks.append({"turn_id": context.get("turn_id"), "setting": key,
                           "requested": request[key], "launch": launch[key], "expected": expected, "observed": value,
                           "status": "unknown" if value is None or expected is None else
                           "match" if value == expected else "mismatch"})
    return {"requested": request, "launch": launch, "observed": observed,
            "request_overrides": [key for key in fields if request[key] is not None and launch[key] is not None
                                  and request[key] != launch[key]],
            "checks": checks}


def _totals(records: list[dict]) -> dict:
    summed = _sum_usage(records)
    result = {key: summed.get(key) for key in COUNTERS}
    result["total_inference_tokens"] = (
        summed["input_tokens"] + summed["output_tokens"]
        if "input_tokens" in summed and "output_tokens" in summed else None)
    return result


def account(value: dict) -> dict:
    """Aggregate an explicit inventory; admission is fail-fast, evidence diagnostics aggregate."""
    validate(value, "accounting_input")
    records, owners, views, captures = {}, {}, {}, {}
    sessions = []
    warnings = []
    empty_roles = []
    effective = {key: set() for key in ("model", "effort", "service_tier")}
    unknown_settings = set()
    for entry in value["analyses"]:
        path = Path(entry["path"])
        if not path.is_absolute():
            raise MeasurementError("relative-analysis-path", str(path))
        analysis = load_yaml(path)
        validate(analysis, "analysis")
        thread = analysis["thread_id"]
        role, view = entry["role"], entry["usage_view"]
        if thread is None:
            warnings.append({"code": "unidentified-session-usage", "path": str(path)})
        elif views.setdefault(thread, view) != view:
            raise MeasurementError("conflicting-usage-view", f"{thread}: select one view across every copy")
        settings = settings_record(entry.get("requested_settings", {}), analysis["effective_settings"],
                                   worker=role in MODEL_ROLES, launched=entry.get("launch_settings"))
        sessions.append({**entry, "thread_id": thread, "turn_ids": analysis["turn_ids"], "settings": settings})
        if role in MODEL_ROLES:
            for context in analysis["effective_settings"] or [{}]:
                for key in effective:
                    if context.get(key) is None:
                        unknown_settings.add(key)
                    else:
                        effective[key].add(str(context[key]))
        for check in settings["checks"]:
            if check["status"] == "mismatch":
                warnings.append({"code": "effective-setting-mismatch", "thread_id": thread, **check})
        for warning in analysis["warnings"]:
            warnings.append({**warning, "analysis": str(path)})
        if analysis["usage"]["conflicts"]:
            warnings.append({"code": "conflicting-usage-views", "analysis": str(path),
                             "conflicts": analysis["usage"]["conflicts"]})
        selected = [record for record in analysis["usage"].get("records", []) if record["view"] == view]
        if not selected or thread is None:
            empty_roles.append(role)
            warnings.append({"code": "usage-identities-unavailable", "analysis": str(path), "view": view})
            continue
        for record in selected:
            if record["thread_id"] != thread:
                raise MeasurementError("session-mismatch", str(path))
            if record["turn_identity"] == "cli-ordinal":
                capture = analysis["usage"].get("cli_capture_sha256")
                if not capture or captures.setdefault(thread, capture) != capture:
                    raise MeasurementError("ambiguous-cli-turn-identity", f"{thread}: use provider turn identities for separate captures")
            identity = (thread, record["turn_identity"], record["turn_id"], record["response_id"])
            if owners.setdefault(identity, role) != role:
                raise MeasurementError("conflicting-usage-attribution", f"{identity}: usage belongs to one role")
            _merge_usage(records, identity, record["counters"],
                         {"code": "conflicting-accounted-usage", "thread_id": thread,
                          "turn_id": record["turn_id"], "analysis": str(path)}, warnings)
    response_roles = {}
    for identity in records:
        if views[identity[0]] == "rollout_response_sum" and identity[3] is not None:
            response_roles.setdefault(identity[:3], set()).add(owners[identity])
    ledger = []
    for identity, counters in records.items():
        thread, kind, turn, response = identity
        if (views[thread] == "rollout_response_sum" and response is None and not counters
                and identity[:3] in response_roles):
            if response_roles[identity[:3]] != {owners[identity]}:
                raise MeasurementError("conflicting-usage-attribution", f"{identity}: usage belongs to one role")
            # An identified response replaces a missing-response placeholder for this turn.
            continue
        ledger.append({"thread_id": thread, "turn_identity": kind, "turn_id": turn,
                       "response_id": response, "role": owners[identity], "view": views[thread],
                       "counters": counters})
        for subset, whole in (("cached_input_tokens", "input_tokens"), ("reasoning_output_tokens", "output_tokens")):
            if subset in counters and whole in counters and counters[subset] > counters[whole]:
                warnings.append({"code": "invalid-usage-subset", "thread_id": thread, "turn_id": turn, "counter": subset})
        if all(key in counters for key in ("input_tokens", "output_tokens", "total_tokens")):
            if counters["total_tokens"] != counters["input_tokens"] + counters["output_tokens"]:
                warnings.append({"code": "provider-total-mismatch", "thread_id": thread, "turn_id": turn})
    roles = sorted({entry["role"] for entry in value["analyses"]})
    totals = {role: _totals([r["counters"] for r in ledger if r["role"] == role] +
                           [{} for empty in empty_roles if empty == role]) for role in roles}
    modeler = _totals([r["counters"] for r in ledger if r["role"] in MODEL_ROLES] +
                     [{} for role in empty_roles if role in MODEL_ROLES])
    settings_comparison = {}
    for key, choices in effective.items():
        status = "mismatch" if len(choices) > 1 else "unknown" if key in unknown_settings or not choices else "consistent"
        if key == "effort" and choices - {WORKER_EFFORT}:
            status = "mismatch"
        settings_comparison[key] = {"status": status, "observed_values": sorted(choices)}
    if not value.get("modeling_sessions_complete", False):
        warnings.append({"code": "session-inventory-unconfirmed"})
    report = {
        "sessions": sessions, "usage_records": ledger, "totals_by_role": totals,
        "modeler_including_helpers_and_repairs": modeler,
        "modeling_sessions_complete": value.get("modeling_sessions_complete", False),
        "modeler_settings": settings_comparison, "warnings": warnings,
        "observations": value.get("observations", {}),
        "counting": "Actual input + output only. Cached input and reasoning output are subsets; selected views are not added together.",
        "limitations": [
            "The operator must inventory every modeler, helper, and repair session and select all applicable turns before confirming coverage.",
            "Null counters are unknown. Missing selected evidence is not zero; retained counts may be partial after interruption.",
            "Inference totals exclude query payload token estimates.",
            "Matching model/service-tier observations within one arm do not establish matching choices across arms; compare both reports.",
        ],
    }
    validate(report, "accounting")
    return report
