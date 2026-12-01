"""Summarize activity attribution coverage without treating labels as proof of work.

The elapsed partition follows usable marker boundaries. Provider compaction
usage is identified mechanically and kept separate from modeler attribution.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .completion import activity_at, usage_totals
from .evidence import seconds
from .records import union_seconds


def status(purpose: str) -> str:
    return {"unknown": "unknown-purpose", "unattributed": "unattributed"}.get(purpose, "attributed")


def coverage(analysis: dict, work: dict, loading: dict, gaps: list) -> dict:
    activities, timing = work["activities"], work["timing"]
    valid = analysis["items"]["activity_markers"]
    invalid = analysis["items"]["invalid_activity_markers"]
    markers = {"valid": len(valid), "invalid": len(invalid),
               "unknown_purpose": sum(m["purpose"] == "unknown" for m in valid),
               "untimed": sum(seconds(m.get("timestamp")) is None for m in [*valid, *invalid])}
    gaps.extend({"code": "invalid-activity-marker", **m} for m in invalid)
    if not valid:
        gaps.append({"code": "activity-markers-unavailable"})
    if markers["unknown_purpose"]:
        gaps.append({"code": "activity-purpose-unknown", "markers": markers["unknown_purpose"]})

    bounds = timing["turn_bounds"]
    wall = timing["selected_wall_seconds"]
    complete = (wall is not None and not markers["untimed"]
                and all(a["self_reported_span_seconds"] is not None for a in activities))
    # Overlapping turn bounds cannot supply an additive partition of wall time.
    if complete and abs(sum(b["end"] - b["start"] for b in bounds) - wall) > 1e-6:
        complete = False
    intervals = {name: [] for name in ("attributed", "unknown-purpose", "unattributed")}
    if complete:
        for bound in bounds:
            start, end, turn = bound["start"], bound["end"], bound["turn_id"]
            points = {start, end}
            for activity in activities:
                if activity["turn_id"] == turn:
                    points.update(max(start, min(end, seconds(activity[key]))) for key in ("timestamp", "end_at"))
            ordered = sorted(points)
            for left, right in zip(ordered, ordered[1:]):
                timestamp = datetime.fromtimestamp((left + right) / 2, timezone.utc).isoformat()
                marker = activity_at(activities, turn, timestamp)
                intervals[status(marker["purpose"] if marker else "unattributed")].append((left, right))
    else:
        gaps.append({"code": "activity-attribution-time-unavailable"})

    rows = []
    for name, spans in intervals.items():
        responses = [r for r in work["responses"] if r["purpose"] != "compaction" and status(r["purpose"]) == name]
        deliveries = [d for d in loading["deliveries"] if status(d["purpose"]) == name]
        elapsed = union_seconds(spans) if complete else None
        rows.append({"status": name, "elapsed_seconds": elapsed,
                     "elapsed_percent": round(100 * elapsed / wall, 3) if complete and wall else None,
                     "response_count": len(responses), "usage": usage_totals(responses),
                     "delivery_count": len(deliveries), "delivered_bytes": sum(d["bytes"] for d in deliveries)})
    if any(r["status"] != "attributed" and (r["response_count"] or r["delivery_count"] or r["elapsed_seconds"])
           for r in rows):
        gaps.append({"code": "activity-attribution-incomplete"})
    compactions = [r for r in work["responses"] if r["purpose"] == "compaction"]
    return {"markers": markers, "rows": rows, "elapsed_coverage_available": complete,
            "compaction_response_count": len(compactions), "compaction_usage": usage_totals(compactions),
            "interpretation": "Attribution uses recorded self-reports, not verified activity or reasoning time. Invalid markers and compaction end prior attribution; each turn needs its own marker. Elapsed coverage partitions selected wall time only when turn bounds and marker times are usable. It includes overlapping tool and compaction work. Mechanically identified provider compaction usage is reported separately from modeler attribution. Coverage cannot detect an unannounced purpose change."}
