"""Inspect retained tool responses without equating command previews with delivery.

Rollout response items have a nested turn identity, unlike command events. These
local-format observations describe recorded payloads, not provider-side context.
"""

from __future__ import annotations

import json
import re


NOTICE = re.compile(r"(?:^|\n)Warning: truncated output \(original token count: \d+\)(?=\n|$)|"
                    r"(?:…|\.{3})\s*\d+ (?:tokens|chars) truncated\s*(?:…|\.{3})")
PERSISTENCE_NOTICE = re.compile(
    r"(?:^|\n)\.\.\. command output truncated for persistence \.\.\.(?=\n|$)")


def has_notice(text: str) -> bool:
    """Recognize response truncation markers, excluding storage-only notices."""
    return bool(NOTICE.search(text))


def has_persistence_notice(text: str) -> bool:
    """Recognize the standalone marker used to clip a retained aggregate."""
    return bool(PERSISTENCE_NOTICE.search(text))


def command_notice_source(item: dict) -> str | None:
    """Identify a preview notice or, without a usable preview, storage clipping."""
    formatted = item.get("formatted_output")
    if isinstance(formatted, str) and formatted:
        return "formatted_output" if has_notice(formatted) else None
    # Without a formatted preview, only the storage marker qualifies: other
    # notice-shaped text in ordinary stdout is not evidence of clipping.
    aggregate = item.get("aggregated_output")
    if isinstance(aggregate, str) and has_persistence_notice(aggregate):
        return "aggregated_output"
    return None


def _texts(output: object) -> list[str]:
    if isinstance(output, str):
        return [output]
    if isinstance(output, list):
        return [block["text"] for block in output if isinstance(block, dict)
                and block.get("type") in ("input_text", "text")
                and isinstance(block.get("text"), str)]
    return []


def _command_outputs(value: object) -> list[str]:
    """Decode printed exec results; do not parse arbitrary source text recursively."""
    if isinstance(value, dict):
        result = [value["output"]] if (isinstance(value.get("output"), str)
                  and any(k in value for k in ("chunk_id", "exit_code", "session_id"))) else []
        for key in ("value", "result"):
            result.extend(_command_outputs(value.get(key)))
        return result
    if isinstance(value, list):
        return [text for child in value for text in _command_outputs(child)]
    return []


def inspect_outputs(events: list[tuple[int, dict]], commands: list[tuple[int, dict, dict]],
                    thread_id: str | None, turn_ids: set[str]) -> dict:
    """Report response layers and full-output matches with traceable uncertainty."""
    responses = {}
    call_names = {}
    warnings = []
    for line, event in events:
        payload = event.get("payload", {})
        if not isinstance(payload, dict) or event.get("type") != "response_item":
            continue
        metadata = payload.get("internal_chat_message_metadata_passthrough", {})
        if not isinstance(metadata, dict):
            metadata = {}
        turn = payload.get("turn_id", metadata.get("turn_id"))
        if turn not in turn_ids or payload.get("thread_id", thread_id) != thread_id:
            continue
        if payload.get("type") in ("custom_tool_call", "function_call"):
            call_names[(turn, payload.get("call_id"))] = payload.get("name")
            continue
        if payload.get("type") not in ("custom_tool_call_output", "function_call_output"):
            continue
        call = payload.get("call_id")
        if not isinstance(call, str) or not call:
            warnings.append({"code": "unidentified-tool-response", "line": line})
            continue
        key = (turn, call)
        if key in responses:
            if responses[key][1] != payload.get("output"):
                warnings.append({"code": "conflicting-tool-response", "line": line, "call_id": call})
                responses[key][2] = True
            continue
        responses[key] = [line, payload.get("output"), False]
    records = []
    complete_texts = []
    for (turn, call), (line, output, conflict) in responses.items():
        texts = _texts(output)
        nested = []
        outer = False
        for text in texts:
            # Batched tools print one JSON value per line. A clipped JSON value
            # cannot establish that its nested command output was delivered.
            for piece in text.split("\n"):
                try:
                    nested.extend(_command_outputs(json.loads(piece)))
                except (ValueError, RecursionError):
                    outer = outer or has_notice(piece)
        records.append({"line": line, "turn_id": turn, "call_id": call,
                        "outer_truncation_notice": outer,
                        "nested_outputs_with_notice": sum(has_notice(t) for t in nested),
                        "recorded_text_bytes": sum(len(t.encode()) for t in texts),
                        "conflicting_duplicate": conflict})
        if not conflict:
            complete_texts.extend((turn, line, t) for t in nested)
            # Direct exec_command responses expose text instead of printed JSON.
            if call_names.get((turn, call)) in ("exec_command", "functions.exec_command"):
                complete_texts.extend((turn, line, t) for t in texts
                                      if not t.lstrip().startswith(("{", "[")))
    previews = []
    for line, item, envelope in commands:
        if item.get("type") not in ("CommandExecution", "command_execution"):
            continue
        notice_source = command_notice_source(item)
        if notice_source is None:
            continue
        full = item.get("aggregated_output")
        resolvable = (notice_source == "formatted_output" and isinstance(full, str)
                      and bool(full) and not has_notice(full) and not has_persistence_notice(full))
        matching = sorted({n for turn, n, text in complete_texts
                           if turn == envelope.get("turn_id") and full in text}) if resolvable else []
        previews.append({"line": line, "item_id": item.get("id"),
                         "notice_source": notice_source,
                         "delivery": "full-command-output-present" if matching else "unresolved",
                         "matching_response_lines": matching})
    return {"availability": "observed" if records else "unavailable",
            "response_count": len(records),
            "responses_with_outer_notice": sum(r["outer_truncation_notice"] for r in records),
            "responses_with_nested_notice": sum(r["nested_outputs_with_notice"] > 0 for r in records),
            "command_previews_with_notice": len(previews),
            "preview_outputs_present_in_response": sum(p["delivery"] == "full-command-output-present" for p in previews),
            "preview_delivery_unresolved": sum(p["delivery"] == "unresolved" for p in previews),
            "responses": records, "command_previews": previews, "warnings": warnings,
            "interpretation": "Notice counts are layer-specific and not additive. A retained response is evidence of recorded delivery, not proof of model attention or provider-side retention. Unmatched previews do not establish data loss."}
