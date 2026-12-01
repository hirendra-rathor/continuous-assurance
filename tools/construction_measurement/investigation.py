"""Assemble external construction ledgers and a concise operator report."""

from __future__ import annotations

from .attribution import coverage
from .completion import completion
from .context import context
from .evidence import exchanges, turn_identity
from .records import MeasurementError, validate


def investigate(response_events, detail_events, items, analysis, roots, lifecycle, fallback_items):
    validate(roots, "resource_roots")
    if not isinstance(lifecycle, dict):
        raise MeasurementError("invalid-lifecycle", "Expected an operator stop record")
    if lifecycle.get("thread_ids") and lifecycle["thread_ids"] != [analysis["thread_id"]]:
        raise MeasurementError("session-mismatch", "Lifecycle evidence identifies another session")
    if len({r["name"] for r in roots}) != len(roots) or len({r["path"].rstrip("/") for r in roots}) != len(roots):
        raise MeasurementError("ambiguous-resource-binding", "Resource root names and paths must be unique")
    gaps = [{"code": "injected-resource-attribution-unavailable"}]
    calls = exchanges(response_events, analysis["thread_id"], set(analysis["turn_ids"]), gaps)
    work = completion(detail_events, items or fallback_items, calls, analysis, lifecycle, gaps)
    omitted, selected_lines = {}, []
    for line, event in [*response_events, *detail_events]:
        payload = event.get("payload")
        if not isinstance(payload, dict):
            continue
        turn = turn_identity(payload)
        if turn in analysis["turn_ids"]:
            selected_lines.append(line)
        if isinstance(turn, str) and turn not in analysis["turn_ids"]:
            omitted.setdefault(turn, []).append(line)
    for turn, lines in omitted.items():
        if selected_lines and any(min(selected_lines) < n < max(selected_lines) for n in lines):
            gaps.append({"code": "context-turn-selection-incomplete", "turn_id": turn, "first_line": min(lines)})
    loading = context(calls, items, work["activities"], work["responses"], work["compactions"], roots, gaps,
                      excluded_lines=[n for lines in omitted.values() for n in lines])
    call_records = [{"thread_id": c["thread_id"], "turn_id": c["turn_id"], "call_id": c["call_id"],
                     "response_id": c["request"].get("body", {}).get("response_id"),
                     "request_line": c["request"].get("line"), "output_line": c["response"].get("line"),
                     "started_at": c["request"].get("timestamp"), "completed_at": c["response"].get("timestamp"),
                     "conflicting_duplicate": c["conflict"]} for c in calls]
    gaps.append({"code": "provider-resource-retention-unavailable"})
    if any(c["response_id"] is None for c in call_records):
        gaps.append({"code": "call-provider-response-association-unavailable",
                     "calls": sum(c["response_id"] is None for c in call_records)})
    attribution = coverage(analysis, work, loading, gaps)
    return {"context": loading, "completion": work, "attribution": attribution, "calls": call_records,
            "gaps": gaps, "analysis_seconds": None}


def _cell(value):
    return str(value if value is not None else "unavailable").replace("|", "\\|").replace("\n", " ")


def render_report(analysis: dict) -> str:
    """Project the external ledger; never include captured source or model bodies."""
    detail = analysis["construction"]
    loading, work = detail["context"], detail["completion"]
    lines = ["# Construction measurement report", "", f"Session: `{analysis['thread_id']}`.", "",
             "This report describes recorded delivery and execution. Activity attribution is self-reported; "
             "estimated context tokens are separate from provider counters. Missing measurements remain unavailable.", "",
             "## Completion time and provider usage", "",
             "| Purpose | Responses | Input | Cached input (subset) | Output | Reasoning output (subset) | Marker span seconds |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in work["by_purpose"]:
        lines.append("| " + " | ".join(map(_cell, [row["purpose"], row["response_count"],
            *[row["usage"][k] for k in ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")],
            row["self_reported_span_seconds"]])) + " |")
    distribution = work["provider_input_distribution"]
    lines += ["", f"Distinct provider responses: {distribution['responses']}. Input tokens per response: "
              f"minimum {_cell(distribution['minimum'])}, mean {_cell(distribution['mean'])}, maximum {_cell(distribution['maximum'])}.",
              "", work["timing"]["interpretation"], "",
              f"Selected wall seconds: {_cell(work['timing']['selected_wall_seconds'])}. "
              f"Unexplained wall seconds: {_cell(work['timing']['unexplained_wall_seconds'])}.", "",
              "| Measured interval layer | Union seconds |", "| --- | ---: |"]
    for key, value in work["timing"]["union_seconds_by_kind"].items():
        lines.append(f"| {key} | {_cell(value)} |")
    guidance = loading.get("guidance_requests", [])
    lines += ["", "## Guidance requests and observed responses", "",
              f"Literal commands: {len(guidance)}; path selections: "
              f"{sum(r['mode'] == 'select' for r in guidance)}; content requests: "
              f"{sum(r['mode'] == 'read' for r in guidance)}; matched structured content responses: "
              f"{sum(r['mode'] == 'read' and r['structured_response_observed'] for r in guidance)}; "
              f"matched structured selection responses: "
              f"{sum(r['mode'] == 'select' and r['structured_response_observed'] for r in guidance)}.", "",
              "These are observed commands, not a complete inventory of instruction reads. "
              "A successful command or flattened prose does not establish complete delivery. "
              "A structured response may be one page; its delivered ranges appear below. "
              "Opaque commands remain unclassified."]
    attribution = detail["attribution"]
    markers = attribution["markers"]
    lines += ["", "## Activity attribution coverage", "", attribution["interpretation"], "",
              f"Markers: {markers['valid']} valid, {markers['invalid']} invalid, "
              f"{markers['unknown_purpose']} with unknown purpose, {markers['untimed']} without usable timestamps.", "",
              "| Attribution | Elapsed seconds | Wall % | Responses | Input | Output | Deliveries | Bytes |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in attribution["rows"]:
        lines.append("| " + " | ".join(map(_cell, [row["status"], row["elapsed_seconds"], row["elapsed_percent"],
            row["response_count"], row["usage"]["input_tokens"], row["usage"]["output_tokens"],
            row["delivery_count"], row["delivered_bytes"]])) + " |")
    lines += ["", f"Provider compaction responses reported separately: {attribution['compaction_response_count']}."]
    lines += ["", "## Ranked resource loading", "", "Top 20 by delivered bytes; the YAML retains every resource and delivery.", "",
              "| Resource | Category | Deliveries | Bytes | Overlap bytes | Estimated tokens | First delivery | Existing prerequisite |",
              "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |"]
    for row in loading["resources"][:20]:
        lines.append("| " + " | ".join(map(_cell, [row[k] for k in ("resource_id", "category", "deliveries", "bytes",
            "overlap_bytes", "estimated_tokens", "first_timestamp", "loading_requirement")])) + " |")
    lines += ["", loading["interpretation"], "", "## Resource delivery timeline", "",
              "Each row is one recorded call. Resource ranges and versions are in the YAML delivery ledger.", "",
              "| Time | Output line / call | Activity | Resources | Delivery relations | Bytes | Context window |",
              "| --- | --- | --- | ---: | --- | ---: | ---: |"]
    from collections import Counter
    grouped = {}
    for row in loading["deliveries"]:
        grouped.setdefault((row["turn_id"], row["call_id"]), []).append(row)
    for rows in grouped.values():
        row = rows[0]
        lines.append("| " + " | ".join(map(_cell, [row["timestamp"], f"{row['line']} / {row['call_id']}",
            row["purpose"], len({r["resource_id"] for r in rows}), dict(Counter(r["relation"] for r in rows)),
            sum(r["bytes"] for r in rows), row["context_window"]])) + " |")
    history = detail.get("artifacts", {})
    lines += ["", "## Artifact change history", "", history.get("interpretation", "Unavailable."), "",
              "| Time | Batch / CLI item | Origin | Changes | Classification | Findings |",
              "| --- | --- | --- | ---: | --- | ---: |"]
    for observation in history.get("observations", []):
        if not observation["changes"]:
            continue
        lines.append("| " + " | ".join(map(_cell, [observation["timestamp"],
            (observation["activity"] or {}).get("batch", observation["cli_item_id"]), observation["origin"],
            len(observation["changes"]), dict(Counter(c["classification"] for c in observation["changes"])),
            len(observation["findings"])])) + " |")
    lines += ["", "Artifact counts: " + _cell(history.get("summary")) + "."]
    validation = detail["validation"]
    summary, first = validation["summary"], validation["summary"]["first_validation"]
    lines += ["", "## Validation errors and repair effort", "", validation["interpretation"], "",
              f"Observed validation attempts: {_cell(summary['observed_attempts'])}; "
              f"failed: {_cell(summary['failed_attempts'])}; rechecks after failure: {_cell(summary['rechecks_after_failure'])}.", "",
              f"First observed representation checks: {first['failed_facets']} failed, {first['passed_facets']} passed, "
              f"{first['unknown_facets']} unknown. Failure rate among {first['evaluated_facets']} conclusive results: "
              f"{_cell(first['failure_rate'])}.", "",
              "| Report | Operation | Outcome | Coverage | First-observed errors | Repeated errors |",
              "| --- | --- | --- | --- | ---: | ---: |"]
    for attempt in validation["attempts"]:
        counts = Counter(d["occurrence"] for d in attempt["diagnostics"] if d["severity"] == "error")
        lines.append("| " + " | ".join(map(_cell, [attempt["report"], attempt["kind"], attempt["outcome"],
            attempt["coverage"], counts["first-observed"], counts["repeated"]])) + " |")
    lines += ["", "| Error code | Category | Occurrences across observed reports |", "| --- | --- | ---: |"]
    categories = {d["code"]: d["category"] for a in validation["attempts"] for d in a["diagnostics"]}
    for code, count in summary["errors_by_code"].items():
        lines.append(f"| {_cell(code)} | {categories[code]} | {count} |")
    lines += ["", "| Repair batch | Origin | Report | Observed affected facets | Marker span seconds | Input | Output |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: |"]
    for repair in validation["repairs"]:
        lines.append("| " + " | ".join(map(_cell, [repair["batch"], repair["origin"], repair["validation_report"],
            len(repair["affected_facets"]), repair["self_reported_span_seconds"],
            repair["usage"]["input_tokens"], repair["usage"]["output_tokens"]])) + " |")
    lines += ["", "## Measurement gaps and overhead", "",
              f"Analysis seconds: {_cell(detail['analysis_seconds'])}. Marker bytes: {analysis['items']['marker_bytes']}. "
              "Incremental inference cost from instrumentation is not isolated.", ""]
    gap_counts = Counter(row["code"] for row in detail["gaps"])
    lines += [f"- `{code}` ({count})" for code, count in sorted(gap_counts.items())]
    lines += ["", "Evidence locators:", ""]
    if history.get("evidence"):
        lines.append(f"- artifacts: `{history['evidence']}`")
    lines += [f"- {key}: `{value}`" for key, value in analysis["evidence"].items() if value is not None]
    return "\n".join(lines) + "\n"
