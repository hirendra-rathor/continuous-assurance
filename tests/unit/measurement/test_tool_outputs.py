"""Qualify response-layer attribution from synthetic retained rollout evidence.

These unit cases distinguish preview notices, printed command results, outer
clipping, persistence-clipped aggregates, ambiguous duplicates and missing
selected-turn evidence.
"""

import json
import pytest

from tools.construction_measurement.analysis import analyze
from tools.construction_measurement.tool_outputs import has_notice, has_persistence_notice, inspect_outputs


NOTICE = "Warning: truncated output (original token count: 2000)\n"
PERSISTED = "prefix\n... command output truncated for persistence ...\nsuffix"


def response(output, turn="t", call="c"):
    return {"type": "response_item", "payload": {"type": "custom_tool_call_output",
            "call_id": call, "output": [{"type": "input_text", "text": output}],
            "internal_chat_message_metadata_passthrough": {"turn_id": turn}}}


def command(full="all the source\n"):
    return (10, {"type": "CommandExecution", "id": "cmd",
                 "formatted_output": NOTICE + "partial", "aggregated_output": full},
            {"turn_id": "t"})


def test_preview_is_not_loss_when_enclosing_response_retains_full_output():
    payload = json.dumps({"status": "fulfilled", "value": {
        "chunk_id": "a", "output": "all the source\n", "exit_code": 0}})
    result = inspect_outputs([(20, response(payload))], [command()], "s", {"t"})
    assert result["preview_outputs_present_in_response"] == 1
    assert result["preview_delivery_unresolved"] == 0
    assert result["responses_with_outer_notice"] == 0
    assert result["command_previews"][0]["matching_response_lines"] == [20]
    assert result["command_previews"][0]["notice_source"] == "formatted_output"


def test_outer_and_nested_notices_are_distinct_and_unresolved_is_not_loss():
    nested = json.dumps({"chunk_id": "x", "output": NOTICE + "partial"})
    events = [(20, response(nested)), (30, response(NOTICE + '{"output":', call="b"))]
    result = inspect_outputs(events, [command()], "s", {"t"})
    assert result["responses_with_outer_notice"] == 1
    assert result["responses_with_nested_notice"] == 1
    assert result["preview_delivery_unresolved"] == 1


def test_unselected_and_conflicting_records_cannot_establish_delivery():
    same = response("all the source\n")
    events = [(20, same), (21, same), (22, response("different")),
              (23, response("all the source\n", turn="old"))]
    result = inspect_outputs(events, [command()], "s", {"t"})
    assert result["response_count"] == 1
    assert result["preview_delivery_unresolved"] == 1
    assert result["warnings"][0]["code"] == "conflicting-tool-response"


def test_plain_mentions_and_missing_responses_are_not_clipping():
    result = inspect_outputs([(1, response("The fixture expects 123 tokens truncated in this example."))], [], "s", {"t"})
    assert result["responses_with_outer_notice"] == 0
    assert inspect_outputs([], [command()], "s", {"t"})["availability"] == "unavailable"


@pytest.mark.parametrize("payload,full", [
    ({"chunk_id": "a", "output": "a\nb"}, r"a\nb"),
    ({"chunk_id": "a", "output": "different", "metadata": "all the source\n"}, "all the source\n"),
])
def test_json_escapes_and_metadata_are_not_command_output(payload, full):
    result = inspect_outputs([(20, response(json.dumps(payload)))], [command(full)], "s", {"t"})
    assert result["preview_delivery_unresolved"] == 1


def test_known_direct_command_response_can_establish_presence():
    call = {"type": "response_item", "payload": {"type": "function_call", "name": "exec_command",
            "call_id": "c", "turn_id": "t"}}
    result = inspect_outputs([(1, call), (20, response("all the source\n"))], [command()], "s", {"t"})
    assert result["preview_outputs_present_in_response"] == 1


def test_analyzer_reads_nested_turn_identity_without_changing_usage(tmp_path):
    path = tmp_path / "rollout.jsonl"
    path.write_text(json.dumps(response(NOTICE)) + "\n")
    result = analyze(None, path, thread_id="s", turn_ids={"t"})
    assert result["tool_outputs"]["responses_with_outer_notice"] == 1
    assert result["usage"]["views"]["rollout_response_sum"] == {}


@pytest.mark.parametrize("marker", [
    "…123 tokens truncated…", "…42 chars truncated…", "... 123 tokens truncated ...",
])
def test_middle_truncation_markers_count_in_each_output_layer(marker):
    clipped = "kept prefix" + marker + "kept suffix"
    assert has_notice(clipped)
    item = command()[1]
    item["formatted_output"] = clipped
    nested = json.dumps({"exit_code": 0, "output": clipped}, ensure_ascii=False)
    result = inspect_outputs([(1, response(clipped)), (2, response(nested, call="nested"))],
                             [(10, item, {"turn_id": "t"})], "s", {"t"})
    assert result["command_previews_with_notice"] == 1
    assert result["responses_with_outer_notice"] == 1
    assert result["responses_with_nested_notice"] == 1


@pytest.mark.parametrize("preview", [{}, {"formatted_output": ""}, {"formatted_output": None}])
def test_persisted_aggregate_notice_keeps_delivery_unresolved(tmp_path, preview):
    item = {"type": "CommandExecution", "id": "cmd", "aggregated_output": PERSISTED, **preview}
    events = [
        {"type": "event_msg", "payload": {"type": "item_completed", "thread_id": "s",
         "turn_id": "t", "item": item}},
        response(json.dumps({"exit_code": 0, "output": PERSISTED})),
    ]
    path = tmp_path / "rollout.jsonl"
    path.write_text("\n".join(json.dumps(event) for event in events) + "\n")
    result = analyze(None, path, thread_id="s", turn_ids={"t"})
    assert result["items"]["counts"]["commands_with_truncation_notice"] == 1
    outputs = result["tool_outputs"]
    assert outputs["command_previews_with_notice"] == 1
    assert outputs["preview_delivery_unresolved"] == 1
    assert outputs["preview_outputs_present_in_response"] == 0
    assert outputs["responses_with_outer_notice"] == 0
    assert outputs["responses_with_nested_notice"] == 0
    assert outputs["command_previews"][0]["matching_response_lines"] == []
    assert outputs["command_previews"][0]["notice_source"] == "aggregated_output"
    assert result["usage"]["views"]["rollout_response_sum"] == {}


@pytest.mark.parametrize("fields", [
    {"formatted_output": "complete preview", "aggregated_output": PERSISTED},
    {"formatted_output": PERSISTED, "aggregated_output": PERSISTED},
    {"aggregated_output": 'fixture = "…123 tokens truncated…"'},
    {"aggregated_output": 'marker = "... command output truncated for persistence ..."'},
    {"formatted_output": ["…123 tokens truncated…"], "aggregated_output": "complete"},
    {"aggregated_output": [PERSISTED]},
])
def test_command_notice_counts_exclude_content_and_unusable_fields(tmp_path, fields):
    item = {"type": "CommandExecution", "id": "cmd", **fields}
    path = tmp_path / "rollout.jsonl"
    path.write_text(json.dumps({"type": "event_msg", "payload": {
        "type": "item_completed", "thread_id": "s", "turn_id": "t", "item": item}}) + "\n")
    result = analyze(None, path, thread_id="s", turn_ids={"t"})
    assert result["items"]["counts"].get("commands_with_truncation_notice", 0) == 0
    assert result["tool_outputs"]["command_previews_with_notice"] == 0


def test_persistence_marker_is_content_in_response_layers():
    nested = json.dumps({"exit_code": 0, "output": PERSISTED})
    result = inspect_outputs([(1, response(PERSISTED)), (2, response(nested, call="nested"))],
                             [command(PERSISTED)], "s", {"t"})
    assert not has_notice(PERSISTED)
    assert has_persistence_notice(PERSISTED)
    assert result["responses_with_outer_notice"] == 0
    assert result["responses_with_nested_notice"] == 0
    assert result["preview_delivery_unresolved"] == 1
    assert result["command_previews"][0]["notice_source"] == "formatted_output"


@pytest.mark.parametrize("text", [
    'The tool prints "... command output truncated for persistence ..." in its preview.',
    'marker = "... command output truncated for persistence ..."',
])
def test_persistence_notice_requires_its_own_line(text):
    assert not has_persistence_notice(text)


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085"])
def test_unicode_line_characters_inside_json_do_not_split_a_response(separator):
    full = "first" + separator + "second"
    payload = json.dumps({"exit_code": 0, "output": full}, ensure_ascii=False)
    result = inspect_outputs([(1, response(payload))], [command(full)], "s", {"t"})
    assert result["preview_outputs_present_in_response"] == 1


def test_analyzer_does_not_retain_unneeded_rollout_events(monkeypatch, tmp_path):
    import weakref
    from tools.construction_measurement import analysis

    class TrackedEvent(dict):
        pass

    live = weakref.WeakValueDictionary()
    peak = 0
    def events(path, warnings):
        nonlocal peak
        if path is None:
            return
        for index in range(30):
            event = TrackedEvent(type="unselected-record", payload={"text": "irrelevant"})
            live[index] = event
            peak = max(peak, len(live))
            yield index, event
        yield 31, response(NOTICE)

    monkeypatch.setattr(analysis, "read_events", events)
    result = analyze(None, tmp_path / "rollout", thread_id="s", turn_ids={"t"})
    assert peak <= 2
    assert result["tool_outputs"]["responses_with_outer_notice"] == 1
