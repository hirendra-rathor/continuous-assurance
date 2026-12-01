"""Select and correlate retained observations without executing captured input."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import math
import re
import shlex

from .tool_outputs import _command_outputs, _texts


def seconds(value: object) -> float | None:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.timestamp() if parsed.tzinfo else None
        except ValueError:
            pass
    return None


def finite(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def fingerprint(value: str | bytes) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def turn_identity(payload: dict) -> str | None:
    metadata = payload.get("internal_chat_message_metadata_passthrough")
    metadata = metadata if isinstance(metadata, dict) else {}
    latest = payload.get("latest_token_usage_record")
    latest = latest if isinstance(latest, dict) else {}
    return payload.get("turn_id", metadata.get("turn_id", latest.get("turn_id")))


def selected(events, thread: str | None, turns: set[str]):
    for line, event in events:
        payload = event.get("payload")
        if not isinstance(payload, dict):
            continue
        latest = payload.get("latest_token_usage_record")
        latest = latest if isinstance(latest, dict) else {}
        if (turn_identity(payload) in turns
                and payload.get("thread_id", latest.get("thread_id", thread)) == thread):
            yield line, event


def json_values(text: str):
    """Decode consecutive JSON values; leave prose and clipped payloads opaque."""
    decoder = json.JSONDecoder()
    offset = 0
    while offset < len(text):
        while offset < len(text) and text[offset].isspace():
            offset += 1
        if offset == len(text):
            return
        try:
            value, offset = decoder.raw_decode(text, offset)
        except (ValueError, RecursionError):
            return
        yield value


def _reader_result(value):
    if isinstance(value, dict) and value.get("operation") == "construction.guidance":
        value = value.get("reading")
    if isinstance(value, dict) and value.get("operation") == "files.read":
        return value
    return None


def structured_results(output: object):
    # Reuse the retained context audit's decoder and the tool-layer adapter.
    for text in _texts(output):
        for value in json_values(text):
            yield value
            for nested in _command_outputs(value):
                yield from json_values(nested)


def reader_results(output: object):
    for value in structured_results(output):
        if (reading := _reader_result(value)) is not None:
            yield reading


def guidance_responses(output: object, mode: str):
    """Return selection or content paging metadata without conflating the two."""
    for value in structured_results(output):
        if not isinstance(value, dict):
            continue
        if mode == "select" and value.get("operation") == "construction.guidance.select":
            if (isinstance(value.get("entries"), list)
                    and all(isinstance(e, dict) and isinstance(e.get("path"), str) for e in value["entries"])):
                yield value
        elif mode == "read" and value.get("operation") == "construction.guidance":
            if (reading := _reader_result(value)) is not None:
                yield reading


def exchanges(events, thread, turns, gaps):
    """Deduplicate by session, turn and call; conflicts cannot prove delivery."""
    calls, outputs = {}, {}
    for line, event in selected(events, thread, turns):
        payload = event["payload"]
        kind = payload.get("type")
        target = (calls if kind in ("custom_tool_call", "function_call") else
                  outputs if kind in ("custom_tool_call_output", "function_call_output") else None)
        if event.get("type") != "response_item" or target is None:
            continue
        call = payload.get("call_id")
        if not isinstance(call, str) or not call:
            gaps.append({"code": "unidentified-context-call", "line": line})
            continue
        key = (turn_identity(payload), call)
        # IDs and creation metadata can differ on copies; compare the evidence.
        body = ({"name": payload.get("name"), "input": payload.get("input", payload.get("arguments")),
                 "response_id": payload.get("response_id")}
                if target is calls else {"output": payload.get("output")})
        previous = target.get(key)
        if previous is not None:
            if previous["body"] != body:
                previous["conflict"] = True
                gaps.append({"code": "conflicting-context-call", "turn_id": key[0], "call_id": call, "line": line})
            continue
        target[key] = {"line": line, "timestamp": event.get("timestamp"), "body": body, "conflict": False}
    result = []
    for turn, call in sorted(calls.keys() | outputs.keys(), key=lambda k: min(
            calls.get(k, {}).get("line", float("inf")), outputs.get(k, {}).get("line", float("inf")))):
        request, response = calls.get((turn, call), {}), outputs.get((turn, call), {})
        result.append({"thread_id": thread, "turn_id": turn, "call_id": call,
                       "request": request, "response": response,
                       "conflict": request.get("conflict", False) or response.get("conflict", False)})
    return result


def _shell_tokens(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def _modeler_tokens(command):
    """Recognize one invocation after bounded shell and environment prefixes.

    Retained traces use cd, variable assignments, env, and uv run. Strip only
    those literal launch forms; never evaluate their values or scan arbitrary
    commands for a module name.
    """
    if not isinstance(command, (str, list)) or (isinstance(command, list)
            and not all(isinstance(token, str) for token in command)):
        return []
    tokens = command if isinstance(command, list) else _shell_tokens(command)
    if (len(tokens) == 3 and tokens[1] in ("-lc", "-c")
            and tokens[0].rsplit("/", 1)[-1] in ("sh", "bash", "zsh")):
        tokens = _shell_tokens(tokens[2])
    if len(tokens) >= 3 and tokens[0] == "cd" and tokens[2] == "&&":
        tokens = tokens[3:]
    if tokens and tokens[0].rsplit("/", 1)[-1] == "env":
        tokens = tokens[1:]
    assigned = False
    while tokens and re.match(r"[A-Za-z_][A-Za-z_0-9]*=", tokens[0]):
        tokens, assigned = tokens[1:], True
    if assigned and tokens[:1] == [";"]:
        tokens = tokens[1:]
    if len(tokens) > 2 and tokens[0].rsplit("/", 1)[-1] == "uv" and tokens[1] == "run":
        tokens = tokens[2:]
        while tokens:
            if tokens[0] in ("--locked", "--frozen", "--offline", "--no-sync"):
                tokens = tokens[1:]
            elif tokens[0] in ("--extra", "--group", "--project", "--python"):
                tokens = tokens[2:]
            elif tokens[0].startswith(("--extra=", "--group=", "--project=", "--python=")):
                tokens = tokens[1:]
            else:
                break
    if not tokens:
        return []
    executable = tokens[0].rsplit("/", 1)[-1]
    if executable == "ca" and tokens[1:2] == ["modeler"]:
        return tokens[2:]
    if tokens[0] not in ("$CA_PYTHON", "${CA_PYTHON}") and not re.fullmatch(r"python(?:\d+(?:\.\d+)*)?", executable):
        return []
    args = tokens[1:]
    while args and re.fullmatch(r"-[bBEIsSuOv]+", args[0]):
        args = args[1:]
    if args[:3] == ["-m", "continuous_assurance", "modeler"]:
        return args[3:]
    if args[:2] == ["-m", "agent_tools"]:
        return args[2:]
    return []


def read_request(command: object) -> dict | None:
    """Recognize only one literal bounded-reader command, never evaluate shell."""
    try:
        tokens = _modeler_tokens(command)
        if tokens[:2] != ["files", "read"]:
            return None
        tokens = tokens[2:]
        if any(t in (";", "&&", "||", "|", ">", "<") for t in tokens):
            return None
        result = {"paths": [], "cursor": None, "max_bytes": None}
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if token in ("--root", "--cursor", "--max-bytes"):
                result[{"--root": "root", "--cursor": "cursor", "--max-bytes": "max_bytes"}[token]] = tokens[i + 1]
                i += 2
            elif token.startswith("-"):
                return None
            else:
                result["paths"].append(token)
                i += 1
        return result if "root" in result and result["paths"] else None
    except (ValueError, IndexError, TypeError, AttributeError):
        return None


def guidance_request(command: object) -> dict | None:
    """Observe literal guidance requests without reconstructing their resources.

    Native command events retain intent even when the agent prints only the
    returned prose or an outer response is clipped. Neither proves delivery.
    Shell programs and unsupported options remain unclassified.
    """
    try:
        tokens = _modeler_tokens(command)
        if tokens[:2] != ["construction", "guidance"]:
            return None
        result = {"mode": "read", "resources": [], "cursor": None, "max_bytes": None}
        options = {"--input": "input", "--modeler-root": "modeler_root", "--group": "group",
                   "--construction-mode": "construction_mode", "--stage": "stage",
                   "--max-bytes": "max_bytes", "--cursor": "cursor"}
        index, seen = 2, set()
        while index < len(tokens):
            token = tokens[index]
            if token == "--list" and token not in seen:
                result["mode"] = "select"
                index += 1
            elif token == "--resource":
                result["resources"].append(tokens[index + 1])
                index += 2
            elif token in options and token not in seen:
                result[options[token]] = tokens[index + 1]
                index += 2
            else:
                return None
            seen.add(token)
        if (not result.get("stage") or ("input" in result) == ("modeler_root" in result)
                or (result["mode"] == "select" and result["resources"])):
            return None
        result["max_bytes_argument"] = result["max_bytes"]
        try:
            result["max_bytes"] = int(result["max_bytes"]) if result["max_bytes"] is not None else None
        except ValueError:
            result["max_bytes"] = None
        return result
    except (ValueError, IndexError, TypeError, AttributeError):
        return None
