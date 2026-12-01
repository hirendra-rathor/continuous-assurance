"""Offline analysis of CLI events and explicitly selected rollout turns.

CLI and rollout usage are independent views. Item metrics prefer the detailed
rollout when present; they are never added to their CLI counterparts.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import time

from .records import MARKER, MeasurementError, read_events, union_seconds, validate
from .tool_outputs import command_notice_source, inspect_outputs
from .turns import CliTurns


USAGE_KEYS = (
    "input_tokens", "cached_input_tokens", "cache_write_input_tokens",
    "output_tokens", "reasoning_output_tokens", "total_tokens",
)


def _usage(record: dict, field: str, source: str, line: int, warnings: list) -> dict:
    if field not in record:
        return {}
    value = record[field]
    location = {"source": source, "line": line, "field": field}
    if not isinstance(value, dict):
        warnings.append({"code": "invalid-usage", **location})
        return {}
    counters = {}
    for key in USAGE_KEYS:
        if key not in value:
            continue
        if type(value[key]) is int and value[key] >= 0:
            counters[key] = value[key]
        else:
            warnings.append({"code": "invalid-usage-counter", **location, "counter": key})
    return counters


def _sum_usage(values: list[dict]) -> dict:
    # Missing counters remain unknown, including when an entire source is absent.
    return {key: sum(v[key] for v in values) for key in USAGE_KEYS
            if values and all(key in v for v in values)}


def _seconds(value: object) -> float | None:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.timestamp() if parsed.tzinfo else None
        except ValueError:
            pass
    return None


def _merge_usage(target: dict, key: object, value: dict, warning: dict, warnings: list) -> None:
    """Fill missing counters for one identity without adding duplicate usage."""
    previous = target.setdefault(key, {})
    for counter, amount in value.items():
        if counter in previous and previous[counter] != amount:
            warnings.append({**warning, "counter": counter,
                             "retained_value": previous[counter], "conflicting_value": amount})
        else:
            previous[counter] = amount


def _item_summary(items: list[tuple[int, dict, dict]], source: str) -> dict:
    counts = Counter()
    intervals: dict[str, list] = {"commands": [], "compaction": []}
    repetitions: dict[str, dict] = {}
    markers, invalid_markers = [], []
    marker_bytes = 0
    warnings = []
    for line, item, envelope in items:
        kind = item.get("type")
        if kind in ("CommandExecution", "command_execution"):
            counts["commands"] += 1
            if isinstance(item.get("exit_code"), int) and item["exit_code"] != 0:
                counts["failed_commands"] += 1
            if command_notice_source(item) is not None:
                counts["commands_with_truncation_notice"] += 1
            parsed = item.get("parsed_cmd", [])
            # A compound or opaque command is not evidence of a specific file read.
            if isinstance(parsed, list) and parsed and all(
                isinstance(p, dict) and p.get("type") in ("read", "search", "list_files") for p in parsed
            ):
                counts["retrieval_commands"] += 1
                key = hashlib.sha256(json.dumps(
                    [item.get("cwd"), parsed], sort_keys=True).encode()).hexdigest()
                entry = repetitions.setdefault(key, {"fingerprint": key, "count": 0, "lines": []})
                entry["count"] += 1
                if len(entry["lines"]) < 20:
                    entry["lines"].append(line)
            else:
                counts["unclassified_commands"] += 1
            interval_kind = "commands"
        elif kind in ("ContextCompaction", "context_compaction"):
            counts["compactions"] += 1
            interval_kind = "compaction"
        else:
            interval_kind = None
        if interval_kind:
            start, end = envelope.get("started_at_ms"), envelope.get("completed_at_ms")
            if (type(start) in (int, float) and type(end) in (int, float)
                    and math.isfinite(start) and math.isfinite(end) and end >= start):
                intervals[interval_kind].append((start / 1000, end / 1000))
            else:
                counts[interval_kind + "_without_interval"] += 1
        if kind in ("AgentMessage", "agent_message"):
            text = item.get("text")
            if not isinstance(text, str):
                content = item.get("content", [])
                text = "\n".join(
                    block["text"] for block in content
                    if isinstance(block, dict) and block.get("type") in ("Text", "text")
                    and isinstance(block.get("text"), str)
                ) if isinstance(content, list) else ""
            for text_line, content in enumerate(text.splitlines(), 1):
                if not content.startswith(MARKER):
                    continue
                marker_bytes += len(content.encode())
                identity = {"line": line, "source": source, "timestamp": envelope.get("timestamp"),
                            "turn_id": envelope.get("turn_id"), "item_id": item.get("id"), "text_line": text_line}
                try:
                    marker = json.loads(content[len(MARKER):])
                    validate(marker, "activity")
                except (ValueError, MeasurementError):
                    warnings.append({"code": "invalid-activity-marker", "line": line})
                    invalid_markers.append(identity)
                    continue
                markers.append({**marker, **identity, "encoded_bytes": len(content.encode())})
    repeated = sorted((r for r in repetitions.values() if r["count"] > 1),
                      key=lambda r: (-r["count"], r["fingerprint"]))
    return {
        "source": source,
        "counts": dict(counts),
        "interval_union_seconds": {k: union_seconds(v) if v else None for k, v in intervals.items()},
        "repeated_retrieval_commands": {"distinct_fingerprints": len(repeated),
                                        "top_20": repeated[:20]},
        "activity_markers": markers,
        "invalid_activity_markers": invalid_markers,
        "marker_bytes": marker_bytes,
        "warnings": warnings,
    }


def analyze(cli_path: Path | None, rollout_path: Path | None = None, *,
            thread_id: str | None = None, turn_ids: set[str] | None = None,
            receipts_path: Path | None = None, end_at: str | None = None,
            resource_roots: list[dict] | None = None, lifecycle: dict | None = None,
            artifacts_path: Path | None = None) -> dict:
    """Return evidence-qualified measurements; require turn selection for rollouts."""
    analysis_started = time.monotonic()
    warnings: list[dict] = []
    receipts = {event.get("line"): event.get("received_at")
                for _, event in read_events(receipts_path, warnings) if type(event.get("line")) is int}
    cli_usage, cli_items, cli_starts = {}, {}, {}
    cli_threads = set()
    turns = CliTurns()
    for line, event in read_events(cli_path, warnings):
        kind = event.get("type")
        if kind == "thread.started":
            if isinstance(event.get("thread_id"), str):
                cli_threads.add(event["thread_id"])
            else:
                warnings.append({"code": "invalid-thread-identity", "line": line})
        try:
            key, renamed = turns.receive(event)
        except ValueError:
            warnings.append({"code": "invalid-cli-turn-identity", "line": line})
            continue
        if renamed is not None:
            cli_usage[key] = cli_usage.pop(renamed)
            for item_key in list(cli_items):
                if item_key[0] == renamed:
                    value = cli_items.pop(item_key)
                    value[2]["turn_id"] = str(key)
                    value[2]["turn_identity"] = "provider"
                    cli_items[(key, item_key[1])] = value
            for item_key in list(cli_starts):
                if item_key[0] == renamed:
                    cli_starts[(key, item_key[1])] = cli_starts.pop(item_key)
        if kind == "turn.started":
            cli_usage.setdefault(key, {})
        if kind in ("turn.completed", "turn.failed"):
            _merge_usage(cli_usage, key, _usage(event, "usage", "cli", line, warnings),
                         {"code": "conflicting-cli-usage", "source": "cli", "line": line}, warnings)
        if kind == "item.started" and isinstance(event.get("item"), dict):
            item_id = event["item"].get("id")
            if isinstance(item_id, str):
                cli_starts.setdefault((turns.current, item_id), _seconds(receipts.get(line)))
        if kind == "item.completed" and isinstance(event.get("item"), dict):
            item = event["item"]
            if not isinstance(item.get("id"), str):
                warnings.append({"code": "unidentified-cli-item", "line": line})
                continue
            key = (turns.current, item["id"])
            if key in cli_items and cli_items[key][1] != item:
                warnings.append({"code": "conflicting-cli-item", "line": line})
            else:
                start, end = cli_starts.get(key), _seconds(receipts.get(line))
                cli_items.setdefault(key, (line, item, {"timestamp": receipts.get(line),
                    "turn_id": str(turns.current), "turn_identity": "provider" if isinstance(turns.current, str) else "cli-ordinal",
                    "started_at_ms": start * 1000 if start is not None else None,
                    "completed_at_ms": end * 1000 if end is not None else None, "interval_basis": "cli-receipt"}))
    if thread_id is None and len(cli_threads) == 1:
        thread_id = next(iter(cli_threads))
    if len(cli_threads) > 1 or (cli_threads and cli_threads != {thread_id}):
        raise MeasurementError("session-mismatch", "CLI log contains a different or multiple sessions")
    if rollout_path is not None and (not thread_id or not turn_ids):
        raise MeasurementError("missing-turn-selection", "rollout analysis needs thread_id and turn_ids")
    responses, snapshots, rollout_items, contexts = {}, {}, {}, []
    selected_records = 0
    response_events = []
    detail_events = []
    all_rollout_turns = set()
    for line, event in read_events(rollout_path, warnings):
        metadata = event.get("payload")
        if event.get("type") == "session_meta" and (not isinstance(metadata, dict) or metadata.get("id") != thread_id):
            raise MeasurementError("session-mismatch", "Rollout metadata identifies a different session")
        if event.get("type") == "response_item":
            response_events.append((line, event))
        elif event.get("type") in ("token_usage_record", "compacted", "event_msg", "turn_context"):
            detail_events.append((line, event))
        payload = event.get("payload", {})
        if event.get("type") == "turn_context" and isinstance(payload, dict) and isinstance(payload.get("turn_id"), str):
            all_rollout_turns.add(payload["turn_id"])
        if (not isinstance(payload, dict) or not isinstance(payload.get("turn_id"), str)
                or payload["turn_id"] not in (turn_ids or set())):
            continue
        if payload.get("thread_id", thread_id) != thread_id:
            continue
        selected_records += 1
        if event.get("type") == "turn_context":
            contexts.append({"line": line, "turn_id": payload["turn_id"],
                             **{k: payload.get(k) for k in ("model", "effort", "service_tier")}})
        if event.get("type") == "token_usage_record":
            response_id = payload.get("response_id")
            if not isinstance(response_id, str) or not response_id:
                warnings.append({"code": "unidentified-usage", "line": line})
                continue
            key = (payload["turn_id"], response_id)
            _merge_usage(responses, key, _usage(payload, "usage", "rollout", line, warnings),
                         {"code": "conflicting-response-usage", "source": "rollout", "line": line}, warnings)
            totals = _usage(payload, "turn_token_usage", "rollout", line, warnings)
            observed = _seconds(event.get("timestamp"))
            if observed is None and "turn_token_usage" in payload:
                warnings.append({"code": "unusable-usage-timestamp", "source": "rollout", "line": line})
            elif observed is not None:
                previous = snapshots.get(payload["turn_id"])
                if previous is None or observed > previous[0]:
                    snapshots[payload["turn_id"]] = (observed, totals)
                elif observed == previous[0]:
                    _merge_usage({payload["turn_id"]: previous[1]}, payload["turn_id"], totals,
                                 {"code": "conflicting-turn-usage", "source": "rollout", "line": line}, warnings)
        if payload.get("type") == "item_completed" and isinstance(payload.get("item"), dict):
            item = payload["item"]
            if not isinstance(item.get("id"), str):
                warnings.append({"code": "unidentified-rollout-item", "line": line})
                continue
            key = (payload["turn_id"], item["id"])
            envelope = {**payload, "timestamp": event.get("timestamp")}
            if key in rollout_items and rollout_items[key][1] != item:
                warnings.append({"code": "conflicting-rollout-item", "line": line})
            else:
                rollout_items.setdefault(key, (line, item, envelope))
    if rollout_path and not selected_records:
        warnings.append({"code": "no-selected-rollout-records"})
    observed_turns = {context["turn_id"] for context in contexts}
    for missing in sorted((turn_ids or set()) - observed_turns):
        contexts.append({"turn_id": missing, "model": None, "effort": None, "service_tier": None,
                         "availability": "unavailable"})
    usage_views = {
        "cli_turn_totals": _sum_usage(list(cli_usage.values())),
        "rollout_response_sum": _sum_usage([
            _sum_usage([value for (turn, _), value in responses.items() if turn == selected_turn])
            for selected_turn in sorted(turn_ids or [])]),
        "rollout_last_turn_totals": _sum_usage([snapshots.get(turn, (None, {}))[1]
                                               for turn in sorted(turn_ids or [])]),
    }
    # Retain the identities behind totals for aggregation across required sessions.
    usage_records = []
    for turn, counters in cli_usage.items():
        usage_records.append({"view": "cli_turn_totals", "thread_id": thread_id,
                              "turn_id": str(turn), "turn_identity": "provider" if isinstance(turn, str) else "cli-ordinal",
                              "response_id": None, "counters": counters})
    for turn in sorted(turn_ids or []):
        selected_responses = [(response, value) for (identity, response), value in responses.items() if identity == turn]
        for response, counters in selected_responses or [(None, {})]:
            usage_records.append({"view": "rollout_response_sum", "thread_id": thread_id,
                                  "turn_id": turn, "turn_identity": "provider", "response_id": response,
                                  "counters": counters})
        usage_records.append({"view": "rollout_last_turn_totals", "thread_id": thread_id,
                              "turn_id": turn, "turn_identity": "provider", "response_id": None,
                              "counters": snapshots.get(turn, (None, {}))[1]})
    conflicts = []
    keys = list(usage_views)
    for i, left in enumerate(keys):
        for right in keys[i + 1:]:
            for key in sorted(usage_views[left].keys() & usage_views[right].keys()):
                if usage_views[left][key] != usage_views[right][key]:
                    conflicts.append({"counter": key, "left": left, "right": right,
                                      "left_value": usage_views[left][key], "right_value": usage_views[right][key]})
    selected = rollout_items if rollout_items else cli_items
    metrics = _item_summary(list(selected.values()), "rollout" if rollout_items else "cli")
    warnings.extend(metrics.pop("warnings"))
    cli_capture = None
    if cli_path and cli_path.is_file():
        with cli_path.open("rb") as stream:
            cli_capture = hashlib.file_digest(stream, "sha256").hexdigest()
    report = {
        "thread_id": thread_id, "turn_ids": sorted(turn_ids or []),
        "evidence": {"cli": str(cli_path) if cli_path else None,
                     "rollout": str(rollout_path) if rollout_path else None,
                     "receipts": str(receipts_path) if receipts_path else None, "end_at": end_at},
        "usage": {"views": usage_views, "conflicts": conflicts,
                  "records": usage_records,
                  "cli_capture_sha256": cli_capture,
                  "unique_response_records": len(responses),
                  "counting": "Cached input and reasoning are subsets; views are not additive."},
        "effective_settings": contexts or [{"model": None, "effort": None, "service_tier": None,
                                             "availability": "unavailable"}],
        "items": metrics,
        "tool_outputs": inspect_outputs(response_events, list(rollout_items.values()), thread_id, turn_ids or set()),
        "warnings": warnings,
        "limitations": [
            "Missing counters and missing intervals are unavailable, not zero.",
            "Activity markers are self-reports, not observed allocations of reasoning time.",
            "The legacy commands_with_truncation_notice counter includes formatted previews and aggregate persistence notices, not model-visible losses; use tool_outputs for notice sources and response-layer evidence.",
            "Repeated parsed retrieval commands are inferred rereads; opaque commands are unclassified.",
            "Counts and file reads do not establish semantic coverage or model quality.",
            "Marker byte counts describe recorded overhead; incremental token or latency cost is not isolated.",
            "Detailed rollout formats are local CLI observations and require live qualification after CLI changes.",
            "Item metrics use one source; partial rollout evidence can omit items present only in CLI logs.",
            "Usage covers the selected session and turns; use account with an explicit inventory to include required helper and repair sessions.",
        ],
    }
    from .investigation import investigate

    report["construction"] = investigate(response_events, detail_events, list(rollout_items.values()),
                                          report, resource_roots or [], lifecycle or {}, fallback_items=list(cli_items.values()))
    activities = report["construction"]["completion"]["activities"]
    activity_seconds = Counter()
    timed = [a for a in activities if a["self_reported_span_seconds"] is not None]
    for activity in timed:
        activity_seconds[activity["activity"]] += activity["self_reported_span_seconds"]
    report["items"]["self_reported_activity_spans"] = {
        "seconds_by_activity": {key: round(value, 6) for key, value in activity_seconds.items()},
        "timed_spans": len(timed), "untimed_spans": len(activities) - len(timed),
        "interpretation": "Self-reported boundaries within each turn; invalid markers and compaction end attribution. Includes overlapping tools.",
    }
    from .artifacts import artifact_history
    report["construction"]["artifacts"] = artifact_history(artifacts_path, report, report["construction"]["gaps"], all_rollout_turns)
    from .validation import validation_history
    report["construction"]["validation"] = validation_history(artifacts_path, report["construction"])
    report["construction"]["analysis_seconds"] = time.monotonic() - analysis_started
    validate(report, "analysis")
    return report
