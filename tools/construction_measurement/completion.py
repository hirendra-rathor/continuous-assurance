"""Correlate activity boundaries, provider counters and measured time intervals.

Marker attribution and elapsed observations are separate views. No residual is
labelled reasoning time, and overlapping observation layers are never summed.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json

from .evidence import finite, fingerprint, seconds, selected, turn_identity
from .records import union_seconds


PURPOSES = ("guidance-loading", "source-investigation", "inventory", "initial-authoring", "author-self-review",
            "validation-execution", "validation-report-inspection", "semantic-correction",
            "representation-repair", "context-recovery", "finalization", "unknown")


def purpose(marker: dict | None) -> str:
    if not marker:
        return "unattributed"
    return marker["purpose"]


def activity_at(activities: list[dict], turn: str, timestamp: str | None, line: int | None = None) -> dict | None:
    """Use time and, when supplied, a rollout line to resolve boundary ties."""
    stamp = seconds(timestamp)
    if stamp is None:
        return None
    eligible = []
    for activity in activities:
        start, end = seconds(activity.get("timestamp")), seconds(activity.get("end_at"))
        if activity.get("turn_id") != turn or start is None or start > stamp:
            continue
        same_capture = line is not None and activity["source"] == "rollout"
        end_line = activity.get("end_line")
        if same_capture and (activity["line"] > line or end_line is not None and line >= end_line):
            continue
        if end is None and end_line is not None and not same_capture:
            continue
        if end is not None and (stamp > end or stamp == end and activity["end_source"] != "turn"
                                and not (same_capture and end_line is not None)):
            continue
        eligible.append(activity)
    return max(eligible, key=lambda a: (seconds(a["timestamp"]), a["line"], a["text_line"])) if eligible else None


def usage_totals(records: list[dict]) -> dict:
    keys = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")
    result = {key: sum(r["counters"][key] for r in records)
              if records and all(key in r["counters"] for r in records) else None for key in keys}
    result["total_inference_tokens"] = (result["input_tokens"] + result["output_tokens"]
        if result["input_tokens"] is not None and result["output_tokens"] is not None else None)
    return result


def compaction_boundaries(events, items, thread, turns, item_source, gaps):
    """Retain observed resets independently of provider usage identities.

    A completed item can describe the same reset as a compacted event. Merge
    them only when the event lies within that item's recorded interval and the
    match is unique in both directions; retain both evidence locations.
    """
    observed = {}
    for line, event in selected(events, thread, turns):
        if event.get("type") != "compacted":
            continue
        payload = event["payload"]
        turn = turn_identity(payload)
        response = payload.get("compaction_response_id")
        response = response if isinstance(response, str) and response else None
        window = payload.get("window_id")
        identity = ("response", response) if response else ("window", window) if isinstance(window, str) else (
            "record", fingerprint(json.dumps(event, sort_keys=True)))
        location = {"source": "rollout", "line": line, "timestamp": event.get("timestamp"), "kind": "compacted"}
        observed.setdefault((turn, identity), {**location, "turn_id": turn, "response_id": response,
                                               "item_id": None, "observations": [location]})
    records = list(observed.values())
    completed = [(line, item, envelope) for line, item, envelope in items
                 if item.get("type") in ("ContextCompaction", "context_compaction") and envelope.get("turn_id") in turns]
    matches = []
    for _, _, envelope in completed:
        start, end = envelope.get("started_at_ms"), envelope.get("completed_at_ms")
        matches.append([i for i, record in enumerate(records)
                        if record["source"] == item_source and record["turn_id"] == envelope.get("turn_id")
                        and finite(start) and finite(end) and seconds(record["timestamp"]) is not None
                        and start <= seconds(record["timestamp"]) * 1000 <= end])
    counts = Counter(i for match in matches for i in match)
    for (line, item, envelope), match in zip(completed, matches):
        location = {"source": item_source, "line": line, "timestamp": envelope.get("timestamp"),
                    "kind": item["type"], "item_id": item.get("id"),
                    "started_at_ms": envelope.get("started_at_ms"), "completed_at_ms": envelope.get("completed_at_ms")}
        if len(match) == 1 and counts[match[0]] == 1:
            records[match[0]]["item_id"] = item.get("id")
            records[match[0]]["observations"].append(location)
        else:
            if match:
                gaps.append({"code": "compaction-boundary-association-ambiguous", "line": line,
                             "turn_id": envelope.get("turn_id")})
            records.append({**location, "turn_id": envelope.get("turn_id"), "response_id": None,
                            "observations": [location]})
    return records


def completion(events, items, calls, analysis, lifecycle, gaps):
    thread, turns = analysis["thread_id"], set(analysis["turn_ids"]) or {e["turn_id"] for _, _, e in items if e.get("turn_id")}
    usages, boundaries, turn_entries = {}, {}, {}
    compactions = compaction_boundaries(events, items, thread, turns, analysis["items"]["source"], gaps)
    for line, event in selected(events, thread, turns):
        p = event["payload"]
        turn = turn_identity(p)
        kind = event.get("type")
        if kind == "turn_context" or kind == "event_msg" and p.get("type") == "task_started":
            turn_entries.setdefault(turn, line)
        if kind == "token_usage_record" and isinstance(p.get("response_id"), str):
            usages.setdefault((turn, p["response_id"]), {"line": line, "timestamp": event.get("timestamp"),
                "started_at_ms": p.get("started_at_ms"), "completed_at_ms": p.get("completed_at_ms")})
        if kind == "event_msg" and p.get("type") in ("task_started", "task_complete"):
            field = "start" if p["type"] == "task_started" else "end"
            stamp = seconds(event.get("timestamp"))
            if stamp is not None:
                boundaries.setdefault(turn, {}).setdefault(field, stamp)
    if len(turns) == 1:
        boundary = boundaries.setdefault(next(iter(turns)), {})
        for key, field in (("start", "started_at"), ("end", "stopped_at")):
            stamp = seconds(lifecycle.get(field))
            if stamp is not None:
                boundary[key] = stamp
    end_at = seconds(analysis["evidence"]["end_at"])
    if end_at is not None and turns:
        if len(turns) == 1:
            final_turn = next(iter(turns))
        else:
            if analysis["items"]["source"] == "cli" and not turns.issubset(turn_entries):
                # CLI items already carry the turn assigned by the CLI event
                # reader. Keep that capture's line order separate from rollout.
                turn_entries = {}
                for line, _, envelope in items:
                    turn_entries.setdefault(envelope.get("turn_id"), line)
            final_turn = max(turns, key=turn_entries.get) if turns.issubset(turn_entries) else None
        if final_turn is None:
            gaps.append({"code": "final-turn-order-unavailable", "turn_ids": sorted(turns)})
        else:
            boundary = boundaries.setdefault(final_turn, {})
            if "end" not in boundary:
                boundary.update(end=end_at, end_basis="operator-end-at")
    activities = []
    markers = analysis["items"]["activity_markers"]
    resets = [*analysis["items"]["invalid_activity_markers"], *compactions]
    for index, marker in enumerate(markers):
        turn = marker.get("turn_id")
        if turn is None and len(turns) == 1:
            turn = next(iter(turns))
        endings = [m for m in [*markers[index + 1:], *resets] if m.get("turn_id") == turn
                   and (m["source"] == marker["source"]
                        and (m["line"], m.get("text_line", 0)) > (marker["line"], marker["text_line"])
                        or m["source"] != marker["source"] and seconds(m.get("timestamp")) is not None
                        and seconds(marker.get("timestamp")) is not None
                        and seconds(m["timestamp"]) >= seconds(marker["timestamp"]))]
        # Lines identify order only within one capture. Cross-capture boundaries
        # need timestamps; an untimed boundary in this capture ends attribution.
        local = [m for m in endings if m["source"] == marker["source"]]
        candidates = ([min(local, key=lambda m: (m["line"], m.get("text_line", 0)))] if local else [])
        candidates += [m for m in endings if m["source"] != marker["source"]]
        ending = min(candidates, key=lambda m: seconds(m.get("timestamp")) or float("-inf")) if candidates else None
        end = ending.get("timestamp") if ending else None
        stop = seconds(end) if ending else boundaries.get(turn, {}).get("end")
        start = seconds(marker.get("timestamp"))
        activity = {**marker, "activity_id": f"{thread}:{turn}:marker:{marker['line']}:{marker['text_line']}", "turn_id": turn,
                    "purpose": purpose(marker), "end_at": end,
                    "end_line": ending["line"] if ending and ending["source"] == marker["source"] else None,
                    "end_source": ending["source"] if ending else "turn",
                    "self_reported_span_seconds": round(stop - start, 6)
                    if start is not None and stop is not None and stop >= start else None}
        if end is None and stop is not None:
            activity["end_at"] = datetime.fromtimestamp(stop, timezone.utc).isoformat()
        activities.append(activity)
    responses = []
    compaction_responses = {(c["turn_id"], c["response_id"]) for c in compactions if c["response_id"] is not None}
    for record in analysis["usage"].get("records", []):
        if record["view"] != "rollout_response_sum" or record["response_id"] is None:
            continue
        key = (record["turn_id"], record["response_id"])
        observation = usages.get(key, {})
        marker = activity_at(activities, record["turn_id"], observation.get("timestamp"), observation.get("line"))
        responses.append({**record, **observation, "activity_id": marker["activity_id"] if marker else None,
                          "purpose": "compaction" if key in compaction_responses else purpose(marker)})
    intervals = []
    missing = Counter()

    def interval(kind, identity, turn, start, end, basis, line=None):
        if not finite(start) or not finite(end) or end < start:
            missing[kind] += 1
            return
        intervals.append({"kind": kind, "identity": identity, "turn_id": turn,
                          "start_seconds": start, "end_seconds": end,
                          "seconds": round(end - start, 6), "basis": basis, "line": line})

    for line, item, envelope in items:
        kind = {"CommandExecution": "command", "command_execution": "command",
                "ContextCompaction": "compaction", "context_compaction": "compaction",
                "AgentMessage": "assistant-message", "agent_message": "assistant-message"}.get(item.get("type"))
        if kind:
            start, end = envelope.get("started_at_ms"), envelope.get("completed_at_ms")
            interval(kind, item.get("id"), envelope.get("turn_id"), start / 1000 if finite(start) else None,
                     end / 1000 if finite(end) else None, envelope.get("interval_basis", "retained-item-lifecycle"), line)
    for call in calls:
        interval("tool-roundtrip", call["call_id"], call["turn_id"], seconds(call["request"].get("timestamp")),
                 seconds(call["response"].get("timestamp")), "recorded-call-to-output", call["request"].get("line"))
    for record in responses:
        start, end = record.get("started_at_ms"), record.get("completed_at_ms")
        interval("provider-request", record["response_id"], record["turn_id"],
                 start / 1000 if finite(start) else None, end / 1000 if finite(end) else None,
                 "explicit-request-interval", record.get("line"))
    wall = [(b["start"], b["end"]) for b in boundaries.values()
            if "start" in b and "end" in b and b["end"] >= b["start"]]
    complete_wall = bool(turns) and len(wall) == len(turns)
    if not complete_wall:
        gaps.append({"code": "selected-turn-timing-incomplete"})
    # Clip each observation to its selected turn before deriving the uncovered wall time.
    clipped = []
    for row in intervals:
        b = boundaries.get(row["turn_id"], {})
        if "start" in b and "end" in b:
            start, end = max(b["start"], row["start_seconds"]), min(b["end"], row["end_seconds"])
            if end >= start:
                clipped.append((start, end))
    kinds = ("command", "compaction", "tool-roundtrip", "provider-request", "assistant-message")
    groups = []
    for name in (*PURPOSES, "compaction", "unattributed"):
        selected_responses = [r for r in responses if r["purpose"] == name]
        spans = [a["self_reported_span_seconds"] for a in activities if a["purpose"] == name]
        groups.append({"purpose": name, "response_count": len(selected_responses),
                       "usage": usage_totals(selected_responses),
                       "self_reported_span_seconds": round(sum(spans), 6) if spans and None not in spans else None})
    if missing["provider-request"]:
        gaps.append({"code": "provider-request-timing-unavailable", "responses": missing["provider-request"]})
    inputs = [r["counters"].get("input_tokens") for r in responses]
    return {"activities": activities, "responses": responses, "compactions": compactions,
            "by_purpose": groups, "timing": {
                "intervals": intervals, "missing_intervals": dict(missing),
                "union_seconds_by_kind": {k: union_seconds([(r["start_seconds"], r["end_seconds"])
                    for r in intervals if r["kind"] == k]) if any(r["kind"] == k for r in intervals) else None for k in kinds},
                "selected_wall_seconds": union_seconds(wall) if complete_wall else None,
                "observed_interval_union_seconds": union_seconds(clipped) if complete_wall and clipped else None,
                "unexplained_wall_seconds": round(max(0, union_seconds(wall) - union_seconds(clipped)), 6)
                    if complete_wall and clipped else None,
                "lifecycle": lifecycle,
                "turn_bounds": [{"turn_id": turn, **b} for turn, b in sorted(boundaries.items())],
                "interpretation": "Interval kinds overlap; do not add them. Marker spans attribute elapsed time by self-report. Uncovered wall time is unexplained, never inferred reasoning time. Assistant message lifecycles do not isolate output generation."},
            "provider_input_distribution": {"responses": len(responses),
                "minimum": min(inputs) if inputs and None not in inputs else None,
                "maximum": max(inputs) if inputs and None not in inputs else None,
                "mean": sum(inputs) / len(inputs) if inputs and None not in inputs else None}}
