"""Reconstruct resource deliveries and loading order from retained reader output.

This generalizes the retained context audit: request syntax is evidence of
intent, while only decodable, non-conflicting output establishes delivery.
"""

from __future__ import annotations

from collections import Counter
import posixpath

from .completion import activity_at
from .evidence import fingerprint, guidance_request, guidance_responses, json_values, read_request, reader_results, seconds
from .tool_outputs import _command_outputs, _texts, has_notice, has_persistence_notice


ESTIMATOR = "unicode-characters-divided-by-4 (heuristic; not provider usage)"


def resource(path: str, roots: list[dict]) -> dict:
    path = posixpath.normpath(path)
    matches = [r for r in roots if path == r["path"].rstrip("/") or path.startswith(r["path"].rstrip("/") + "/")]
    binding = max(matches, key=lambda r: len(r["path"])) if matches else {}
    relative = path[len(binding["path"].rstrip("/")) + 1:] if binding else path
    role = binding.get("role")
    category = "unclassified"
    if role == "source":
        category = "production-source"
    elif role == "candidate":
        category = "candidate-model" if relative.startswith("model/") else "construction-or-validation-records"
    elif role == "invocation":
        category = "construction-or-validation-records"
    elif role in ("tooling", "areas") or "/semantic-areas/" in path:
        if relative.endswith(("semantic-model.md", "glossary.md")):
            category = "semantic-models-and-glossaries"
        elif "/representation-profile/" in path:
            category = "representation-profiles-and-templates"
        elif "/local-methods/" in path or relative.endswith("discovery-and-review.md"):
            category = "local-methods"
        elif relative.startswith(("workflows/", "guidance/", "contracts/")) or relative.endswith("AGENTS.md"):
            category = "shared-guidance-and-contracts"
        else:
            category = "tooling-and-area-navigation"
    requirement = {"semantic-models-and-glossaries": "selected vocabulary before discovery",
                   "local-methods": "applicable method before dependent investigation",
                   "representation-profiles-and-templates": "representation rules before authoring or review"}.get(category)
    return {"resource_id": f"{binding['name']}:{relative}" if binding else path,
            "path": path, "category": category, "repository_revision": binding.get("revision"),
            "area_release": binding.get("area_release"), "loading_requirement": requirement}


def pieces(segment):
    line, column = segment["start_line"], segment.get("start_column", 1)
    for text in segment["text"].split("\n")[:-1]:
        yield line, column, text + "\n"
        line, column = line + 1, 1
    text = segment["text"].rsplit("\n", 1)[-1]
    if text:
        yield line, column, text


def overlap(previous, current):
    characters, byte_count, changed = 0, 0, False
    for line, column, text in current:
        matches = [(c, t) for n, c, t in previous if n == line and c < column + len(text) and c + len(t) > column]
        boundaries = sorted({column, column + len(text), *(max(column, c) for c, t in matches),
                             *(min(column + len(text), c + len(t)) for c, t in matches)})
        for start, end in zip(boundaries, boundaries[1:]):
            old = next(((c, t) for c, t in reversed(matches) if c <= start and c + len(t) >= end), None)
            if old is not None:
                body = text[start - column:end - column]
                characters += end - start
                byte_count += len(body.encode())
                changed |= body != old[1][start - old[0]:end - old[0]]
    return characters, byte_count, changed


def context(calls, commands, activities, responses, compactions, roots, gaps, excluded_lines):
    requests, deliveries, resources, guidance_requests = [], [], {}, []
    unplaced = set()

    def context_window(line, timestamp):
        count = 0
        for index, boundary in enumerate(compactions):
            if boundary["source"] == "rollout":
                count += boundary["line"] < (line or 0)
            else:
                before, after = seconds(boundary["timestamp"]), seconds(timestamp)
                if before is None or after is None:
                    if index not in unplaced:
                        gaps.append({"code": "compaction-order-unavailable", "source": boundary["source"],
                                     "line": boundary["line"], "turn_id": boundary["turn_id"]})
                        unplaced.add(index)
                else:
                    count += before <= after
        return count

    # Link a parsed command only when its complete output occurs in one call.
    # Timestamp proximity is not a call identity.
    call_texts = {}
    for call in calls:
        texts = _texts(call["response"].get("body", {}).get("output"))
        nested = [t for text in texts for value in json_values(text) for t in _command_outputs(value)]
        call_texts[(call["turn_id"], call["call_id"])] = texts + nested
    command_requests = {}
    for line, item, envelope in commands:
        if item.get("type") not in ("CommandExecution", "command_execution"):
            continue
        request = read_request(item.get("command"))
        guidance = guidance_request(item.get("command"))
        if not request and not guidance:
            continue
        if request:
            root, cwd = request["root"], item.get("cwd")
            request["normalized_root"] = (posixpath.normpath(root) if posixpath.isabs(root) else
                posixpath.normpath(posixpath.join(cwd, root)) if isinstance(cwd, str) and posixpath.isabs(cwd) else None)
        full = item.get("aggregated_output")
        resolvable = (isinstance(full, str) and bool(full.strip())
                      and not has_notice(full) and not has_persistence_notice(full))
        matches = []
        for call in calls:
            if call["turn_id"] != envelope.get("turn_id") or call["conflict"]:
                continue
            texts = call_texts[(call["turn_id"], call["call_id"])]
            if resolvable and any(full.strip() in t for t in texts):
                matches.append(call)
        start, end = envelope.get("started_at_ms"), envelope.get("completed_at_ms")
        timed = [c for c in matches if type(start) in (int, float) and type(end) in (int, float)
                 and seconds(c["request"].get("timestamp")) is not None
                 and seconds(c["response"].get("timestamp")) is not None
                 and seconds(c["request"]["timestamp"]) <= start / 1000 <= end / 1000 <= seconds(c["response"]["timestamp"])]
        if len(matches) > 1 and len(timed) == 1:
            matches = timed
        call_id = matches[0]["call_id"] if len(matches) == 1 else None
        if guidance:
            decoded = list(guidance_responses(full, guidance["mode"])) if call_id else []
            response = decoded[0] if len(decoded) == 1 else {}
            observed = bool(response)
            exit_code = item.get("exit_code") if type(item.get("exit_code")) is int else None
            guidance_requests.append({**guidance, "line": line, "turn_id": envelope.get("turn_id"),
                "item_id": item.get("id"), "exit_code": exit_code, "call_id": call_id,
                "association": "full-output-match" if call_id else "unresolved",
                "structured_response_observed": observed,
                "response_complete": response.get("complete") if type(response.get("complete")) is bool else None,
                "response_next_cursor": response.get("next_cursor") if isinstance(response.get("next_cursor"), str) else None})
            if exit_code is not None and exit_code != 0:
                gap = "guidance-command-failed"
            elif not observed:
                gap = "guidance-delivery-unavailable" if guidance["mode"] == "read" else "guidance-selection-delivery-unavailable"
            else:
                gap = None
            if gap:
                gaps.append({"code": gap, "line": line, "item_id": item.get("id"), "exit_code": exit_code})
            continue
        requests.append({**request, "line": line, "turn_id": envelope.get("turn_id"),
                         "item_id": item.get("id"), "call_id": call_id,
                         "timestamp": envelope.get("timestamp"), "association": "full-output-match" if call_id else "unresolved"})
        if call_id:
            command_requests.setdefault((envelope.get("turn_id"), call_id), []).append(request)
    previous, windows, cursors = {}, {}, {}
    consumed_cursors = set()
    for call in sorted(calls, key=lambda c: c["response"].get("line", float("inf"))):
        output = call["response"].get("body", {}).get("output")
        texts = _texts(output)
        timestamp = call["response"].get("timestamp")
        turn = call["turn_id"]
        line = call["response"].get("line")
        marker = activity_at(activities, turn, timestamp, line)
        window = context_window(line, timestamp)
        if call["conflict"]:
            gaps.append({"code": "delivery-conflict", "turn_id": turn, "call_id": call["call_id"]})
            continue
        decoded = list(reader_results(output))
        if not decoded:
            if command_requests.get((turn, call["call_id"])) or any(
                    prefix in text for text in texts for operation in ("files.read", "construction.guidance")
                    for prefix in (f'{{"operation":"{operation}"', f'{{"operation": "{operation}"')):
                gaps.append({"code": "reader-delivery-unavailable", "turn_id": turn, "call_id": call["call_id"], "line": line})
            continue
        for result_index, result in enumerate(decoded):
            if not isinstance(result.get("root"), str) or not isinstance(result.get("segments"), list):
                gaps.append({"code": "invalid-reader-result", "line": line})
                continue
            candidates = command_requests.get((turn, call["call_id"]), [])
            matching = [r for r in candidates if r["normalized_root"] == posixpath.normpath(result["root"])]
            if candidates and not matching:
                gaps.append({"code": "reader-request-root-unmatched", "turn_id": turn,
                             "call_id": call["call_id"], "line": line, "result_root": result["root"]})
            request = matching[0] if len(matching) == 1 else None
            cursor_key = request["cursor"] if request else None
            continuation = bool(request and request["cursor"] and cursor_key not in consumed_cursors
                                and cursors.get(cursor_key) == (request["normalized_root"], request["paths"]))
            if request and request["cursor"]:
                consumed_cursors.add(cursor_key)
            for segment_index, segment in enumerate(result["segments"]):
                if (not isinstance(segment, dict) or not isinstance(segment.get("text"), str)
                        or not isinstance(segment.get("path"), str)
                        or type(segment.get("start_line")) is not int or segment["start_line"] < 1
                        or type(segment.get("start_column", 1)) is not int or segment.get("start_column", 1) < 1):
                    gaps.append({"code": "invalid-reader-segment", "line": line})
                    continue
                info = resource(posixpath.join(result["root"], segment["path"]), roots)
                rid = info["resource_id"]
                resources.setdefault(rid, info)
                key = rid  # The selected records belong to one thread, whose context spans turns.
                body = segment["text"]
                parts = list(pieces(segment))
                chars, repeated_bytes, changed = overlap(previous.get(key, []), parts)
                relation = ("first-delivery" if key not in previous else "changed-content" if changed else
                            "pagination-continuation" if continuation else "overlapping-reread" if chars else "new-range")
                after_compaction = key in windows and windows[key] < window
                previous.setdefault(key, []).extend(parts)
                windows[key] = window
                last_line, last_column = segment["start_line"], segment.get("start_column", 1)
                for char in body:
                    if char == "\n":
                        last_line, last_column = last_line + 1, 1
                    else:
                        last_column += 1
                cutoff = min([n for n in excluded_lines if n > (line or 0)] + [float("inf")])
                subsequent = [r for r in responses if (line or 0) < r.get("line", 0) < cutoff
                              and context_window(r.get("line"), r.get("timestamp")) == window]
                deliveries.append({"delivery_id": f"{call['thread_id']}:{turn}:{call['call_id']}:{result_index}:{segment_index}",
                    "resource_id": rid, "thread_id": call["thread_id"], "turn_id": turn, "call_id": call["call_id"],
                    "line": line, "timestamp": timestamp, "activity_id": marker["activity_id"] if marker else None,
                    "purpose": marker["purpose"] if marker else "unattributed", "range": {
                        "start_line": segment["start_line"], "start_column": segment.get("start_column", 1),
                        "end_line_exclusive": last_line, "end_column_exclusive": last_column},
                    "version": {"fragment_sha256": fingerprint(body), "repository_revision": info["repository_revision"],
                                "file_sha256": None, "basis": "delivered fragment; full mutable file version unavailable"},
                    "bytes": len(body.encode()), "characters": len(body), "estimated_tokens": len(body) / 4,
                    "estimator": ESTIMATOR, "relation": relation, "overlap_characters": chars,
                    "overlap_bytes": repeated_bytes, "changed_overlap": changed,
                    "post_compaction_redelivery": after_compaction,
                    "declared_context_restoration": bool(marker and marker.get("reason") == "context-restoration"),
                    "context_window": window, "reader_complete": result.get("complete"),
                    "request_observed": request is not None, "continuation_observed": continuation,
                    "truncation_notice_in_response": any(has_notice(t) for t in texts),
                    "exposure": {"status": "estimated", "subsequent_responses_before_compaction": len(subsequent),
                                 "observed_request_inclusions": None}})
            if isinstance(result.get("next_cursor"), str):
                cursors[result["next_cursor"]] = (request["normalized_root"], request["paths"]) if request else None
    ranked = []
    for rid, info in resources.items():
        rows = [d for d in deliveries if d["resource_id"] == rid]
        first = rows[0]
        following = [a for a in activities if a["line"] > first["line"]
                     and a["purpose"] not in ("guidance-loading", "context-recovery")]
        ranked.append({**info, "deliveries": len(rows), "bytes": sum(d["bytes"] for d in rows),
                       "estimated_tokens": sum(d["estimated_tokens"] for d in rows),
                       "overlap_bytes": sum(d["overlap_bytes"] for d in rows),
                       "changed_deliveries": sum(d["changed_overlap"] for d in rows),
                       "first_timestamp": first["timestamp"], "first_activity_id": first["activity_id"],
                       "next_non_loading_activity_id": following[0]["activity_id"] if following else None,
                       "activity_ids": list(dict.fromkeys(d["activity_id"] for d in rows)),
                       "post_compaction_redeliveries": sum(d["post_compaction_redelivery"] for d in rows)})
    if not roots:
        gaps.append({"code": "resource-root-bindings-unavailable"})
    if not deliveries:
        gaps.append({"code": "structured-resource-delivery-unavailable"})
    unmatched = sum(r["call_id"] is None for r in requests)
    if unmatched:
        gaps.append({"code": "reader-request-association-unavailable", "requests": unmatched})
    return {"resources": sorted(ranked, key=lambda r: (-r["bytes"], r["resource_id"])),
            "deliveries": deliveries, "requests": requests, "guidance_requests": guidance_requests,
            "summary": {"resource_count": len(resources), "delivery_count": len(deliveries),
                        "guidance_request_count": len(guidance_requests),
                        "guidance_selection_requests": sum(r["mode"] == "select" for r in guidance_requests),
                        "guidance_content_requests": sum(r["mode"] == "read" for r in guidance_requests),
                        "guidance_structured_responses": sum(r["mode"] == "read" and r["structured_response_observed"] for r in guidance_requests),
                        "guidance_structured_selection_responses": sum(r["mode"] == "select" and r["structured_response_observed"] for r in guidance_requests),
                        "delivered_bytes": sum(d["bytes"] for d in deliveries),
                        "estimated_tokens": sum(d["estimated_tokens"] for d in deliveries), "estimator": ESTIMATOR,
                        "relations": dict(Counter(d["relation"] for d in deliveries)),
                        "post_compaction_redeliveries": sum(d["post_compaction_redelivery"] for d in deliveries)},
            "interpretation": "Ranges describe recorded delivery, not attention. Fragment hashes identify delivered content, not whole-file versions. Overlap compares selected deliveries across turns in one thread and can include changed content. Exposure counts subsequent response completions until compaction or an omitted turn; request inclusion and provider retention are unavailable. Omitted turns qualify context history as incomplete. The next non-loading activity is temporal context, not proof of dependency or permission to defer. Opaque shell reads and injected instructions have no resource attribution."}
