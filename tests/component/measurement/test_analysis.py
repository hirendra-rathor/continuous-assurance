"""Exercise the offline measurement analyzer with synthetic CLI and rollout logs.

These cases exercise identity, marker coverage, incomplete evidence, overlapping
timing, summary records and candidate snapshots without invoking Codex or asserting
semantic quality from counts. Retained-audit fixtures carry explicit evidence
qualifications; they do not replay captured writer scripts.
"""

import json

from jsonschema import Draft202012Validator
import pytest

from tools.construction_measurement.analysis import analyze
from tools.construction_measurement.accounting import account, settings_record
from tools.construction_measurement.records import MeasurementError, PACKAGE, union_seconds, validate
from tools.construction_measurement.records import analysis_summary, write_yaml
from tools.yaml_loader import load_yaml


def log(tmp_path, name, events):
    path = tmp_path / name
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    return path


def usage(response, value, stamp="2026-09-21T17:00:00Z", turn="t"):
    return {"type": "token_usage_record", "timestamp": stamp, "payload": {
        "thread_id": "s", "turn_id": turn, "response_id": response,
        "usage": {"input_tokens": value}, "turn_token_usage": {"input_tokens": value},
    }}


def item(identity, kind, start, end, **fields):
    return {"type": "event_msg", "payload": {"type": "item_completed",
        "thread_id": "s", "turn_id": "t", "started_at_ms": start, "completed_at_ms": end,
        "item": {"id": identity, "type": kind, **fields}}}


@pytest.mark.contract
def test_schema_and_activity_examples_are_valid():
    Draft202012Validator.check_schema(load_yaml(PACKAGE / "measurement.schema.yaml"))
    validate({"activity": "context-loading", "purpose": "guidance-loading", "subject": "semantic models", "reason": "initial"}, "activity")
    with pytest.raises(MeasurementError, match="invalid-record"):
        validate({"activity": "invented", "subject": "x", "reason": "initial"}, "activity")


@pytest.mark.parametrize("outputs", [True, False])
def test_corpus_summary_preserves_aggregates_and_diagnostics_without_event_lists(outputs):
    full = analyze(None)
    full["usage"]["views"]["cli_turn_totals"] = {"input_tokens": 12, "output_tokens": 3}
    full["usage"]["conflicts"] = [{"counter": "input_tokens", "left_value": 12, "right_value": 10}]
    full["warnings"] = [{"code": "incomplete-rollout-turn-coverage"}]
    full["items"]["activity_markers"] = [{"subject": "investigation"}] * 30
    full["items"]["repeated_retrieval_commands"] = {"distinct_fingerprints": 1, "top_20": [{"command": "read source", "count": 50}]}
    if not outputs:
        full.pop("tool_outputs")
    before = json.dumps(full, sort_keys=True)
    summary = analysis_summary(full)
    assert summary["usage"]["views"] == full["usage"]["views"]
    assert summary["usage"]["conflicts"] == full["usage"]["conflicts"]
    assert summary["items"]["activity_marker_count"] == 30
    assert summary["items"]["repeated_retrieval_distinct_commands"] == 1
    assert summary["warnings"] == full["warnings"] and summary["limitations"] == full["limitations"]
    assert not {"records", "cli_capture_sha256"}.intersection(summary["usage"])
    assert not {"activity_markers", "repeated_retrieval_commands"}.intersection(summary["items"])
    if outputs:
        assert not {"responses", "command_previews"}.intersection(summary["tool_outputs"])
        assert summary["tool_outputs"]["availability"] == full["tool_outputs"]["availability"]
    else:
        assert "tool_outputs" not in summary
    summary["warnings"].append({"code": "consumer-edit"})
    assert json.dumps(full, sort_keys=True) == before


def test_duplicate_responses_do_not_double_count_and_conflicting_sources_stay_separate(tmp_path):
    cli = log(tmp_path, "cli.jsonl", [
        {"type": "thread.started", "thread_id": "s"}, {"type": "turn.started"},
        {"type": "turn.completed", "usage": {"input_tokens": 90}},
        {"type": "turn.completed", "usage": {"input_tokens": 90}},
    ])
    event = usage("r1", 100)
    rollout = log(tmp_path, "rollout.jsonl", [event, event, usage("unselected", 999, turn="old")])
    report = analyze(cli, rollout, turn_ids={"t"})
    assert report["usage"]["views"] == {
        "cli_turn_totals": {"input_tokens": 90},
        "rollout_response_sum": {"input_tokens": 100},
        "rollout_last_turn_totals": {"input_tokens": 100},
    }
    assert report["usage"]["unique_response_records"] == 1
    assert len(report["usage"]["conflicts"]) == 2


def test_snapshot_uses_timestamp_when_an_old_event_is_duplicated_later(tmp_path):
    first = usage("r1", 10)
    second = usage("r2", 20, "2026-09-21T17:01:00Z")
    second["payload"]["turn_token_usage"]["input_tokens"] = 30
    path = log(tmp_path, "rollout.jsonl", [first, second, first])
    report = analyze(None, path, thread_id="s", turn_ids={"t"})
    assert report["usage"]["views"]["rollout_last_turn_totals"] == {"input_tokens": 30}


def test_conflicting_duplicate_response_is_flagged(tmp_path):
    path = log(tmp_path, "rollout.jsonl", [usage("r", 10), usage("r", 20)])
    report = analyze(None, path, thread_id="s", turn_ids={"t"})
    assert report["warnings"][0]["code"] == "conflicting-response-usage"
    assert report["warnings"][0]["retained_value"] == 10
    assert report["warnings"][0]["conflicting_value"] == 20
    assert report["usage"]["views"]["rollout_response_sum"] == {"input_tokens": 10}
    assert report["usage"]["unique_response_records"] == 1


@pytest.mark.parametrize("compaction_kind", ["ContextCompaction", "context_compaction"])
def test_overlapping_commands_and_compactions_are_unions_and_items_are_deduplicated(tmp_path, compaction_kind):
    a = item("a", "CommandExecution", 1000, 4000, exit_code=0, parsed_cmd=[{"type": "read", "path": "main.py"}])
    b = item("b", "CommandExecution", 3000, 5000, exit_code=1,
             formatted_output="Warning: truncated output (original token count: 100)")
    c = item("c", compaction_kind, 2000, 4500)
    path = log(tmp_path, "rollout.jsonl", [a, a, b, c])
    report = analyze(None, path, thread_id="s", turn_ids={"t"})
    counts = report["items"]["counts"]
    assert counts["commands"] == 2
    assert counts["failed_commands"] == 1
    assert counts["commands_with_truncation_notice"] == 1
    assert counts["unclassified_commands"] == 1
    assert counts["compactions"] == 1
    assert report["items"]["interval_union_seconds"] == {"commands": 4.0, "compaction": 2.5}
    assert union_seconds([(1, 2), (2, 3), (1, 4)]) == 3


@pytest.mark.parametrize("message_shape", ["text", "content"])
def test_markers_are_self_reported_and_retrieval_fingerprints_retain_evidence(tmp_path, message_shape):
    marker = {"activity": "investigation", "purpose": "source-investigation", "subject": "entry point", "reason": "new-question"}
    events = [item(str(i), "CommandExecution", i, i + 1, cwd="/repo",
                   parsed_cmd=[{"type": "read", "path": "main.py"}]) for i in range(2)]
    text = "CONSTRUCTION_ACTIVITY " + json.dumps(marker)
    message = {"text": text} if message_shape == "text" else {"content": [{"type": "Text", "text": text}]}
    events.append(item("msg", "AgentMessage", 1, 2, **message))
    events.append(item("bad", "AgentMessage", 2, 3, text="CONSTRUCTION_ACTIVITY {}"))
    report = analyze(None, log(tmp_path, "r.jsonl", events), thread_id="s", turn_ids={"t"})
    assert report["items"]["activity_markers"][0]["subject"] == "entry point"
    assert report["items"]["repeated_retrieval_commands"]["top_20"][0]["lines"] == [1, 2]
    assert {w["code"] for w in report["warnings"]} == {"invalid-activity-marker"}


def test_missing_truncated_and_incomplete_evidence_remains_visible(tmp_path):
    path = log(tmp_path, "partial.jsonl", [{"type": "turn.started"}])
    with path.open("a") as stream:
        stream.write('{"type":')
    report = analyze(path, tmp_path / "absent", thread_id="s", turn_ids={"t"})
    assert {w["code"] for w in report["warnings"]} == {"invalid-event", "missing-log", "no-selected-rollout-records"}
    assert report["usage"]["views"]["cli_turn_totals"] == {}
    assert report["items"]["interval_union_seconds"]["compaction"] is None


@pytest.mark.parametrize("identity", [[], {}, 7, True])
def test_invalid_cli_turn_identity_is_reported_without_discarding_other_usage(tmp_path, identity):
    path = log(tmp_path, "cli.jsonl", [
        {"type": "turn.completed", "turn_id": identity, "usage": {"input_tokens": 99}},
        {"type": "turn.completed", "turn_id": "t", "usage": {"input_tokens": 5}},
    ])
    report = analyze(path)
    assert report["warnings"] == [{"code": "invalid-cli-turn-identity", "line": 1}]
    assert report["usage"]["views"]["cli_turn_totals"] == {"input_tokens": 5}


def test_rollout_requires_explicit_turn_selection_and_cli_identity_agreement(tmp_path):
    path = log(tmp_path, "r.jsonl", [])
    with pytest.raises(MeasurementError, match="missing-turn-selection"):
        analyze(None, path, thread_id="s")
    cli = log(tmp_path, "cli.jsonl", [{"type": "thread.started", "thread_id": "different"}])
    with pytest.raises(MeasurementError, match="session-mismatch"):
        analyze(cli, thread_id="s")


def test_cli_receipts_bound_self_reported_activity_spans_without_inventing_reasoning_time(tmp_path):
    events = [{"type": "item.completed", "item": {"id": str(i), "type": "agent_message", "text":
               "CONSTRUCTION_ACTIVITY " + json.dumps({"activity": activity,
                   "purpose": "source-investigation" if activity == "investigation" else activity,
                   "subject": "fixture", "reason": "continuation"})}}
              for i, activity in enumerate(("investigation", "finalization"))]
    cli = log(tmp_path, "events.jsonl", events)
    receipts = log(tmp_path, "receipts.jsonl", [
        {"line": 1, "received_at": "2026-09-21T17:00:00Z"},
        {"line": 2, "received_at": "2026-09-21T17:00:05Z"}])
    report = analyze(cli, receipts_path=receipts, end_at="2026-09-21T17:00:08Z")
    spans = report["items"]["self_reported_activity_spans"]
    assert spans["seconds_by_activity"] == {"investigation": 5, "finalization": 3}
    assert spans["timed_spans"] == 2 and spans["untimed_spans"] == 0
    partial = analyze(cli, receipts_path=receipts)
    assert partial["items"]["self_reported_activity_spans"]["untimed_spans"] == 1


@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_usage_fills_missing_counters_without_counting_twice(tmp_path, reverse):
    values = [{}, {"input_tokens": 12}, {"input_tokens": 12, "output_tokens": 3}]
    if reverse:
        values.reverse()
    cli = log(tmp_path, "cli.jsonl", [{"type": "turn.completed", "usage": v} for v in values])
    events = [usage("r", 0) for _ in values]
    for event, value in zip(events, values):
        event["payload"].update(usage=value, turn_token_usage=value)
    report = analyze(cli, log(tmp_path, "rollout.jsonl", events), thread_id="s", turn_ids={"t"})
    assert all(v == {"input_tokens": 12, "output_tokens": 3} for v in report["usage"]["views"].values())
    assert report["usage"]["unique_response_records"] == 1
    assert report["warnings"] == []


@pytest.mark.parametrize("bad", ["20", -1, True, None, 2.5])
def test_invalid_counters_report_source_and_line_without_partial_sum(tmp_path, bad):
    events = [usage("r1", 10), usage("r2", 20, "2026-09-21T17:01:00Z")]
    events[0]["payload"]["usage"]["total_tokens"] = 10
    events[1]["payload"]["usage"]["total_tokens"] = bad
    report = analyze(None, log(tmp_path, "rollout.jsonl", events), thread_id="s", turn_ids={"t"})
    assert report["usage"]["views"]["rollout_response_sum"] == {"input_tokens": 30}
    assert report["warnings"] == [{"code": "invalid-usage-counter", "source": "rollout",
                                   "line": 2, "field": "usage", "counter": "total_tokens"}]


@pytest.mark.parametrize("bad", [None, [], "unavailable"])
def test_invalid_usage_container_can_be_recovered_from_duplicate(tmp_path, bad):
    path = log(tmp_path, "cli.jsonl", [{"type": "turn.completed", "usage": bad},
                                     {"type": "turn.completed", "usage": {"input_tokens": 5}}])
    report = analyze(path)
    assert report["usage"]["views"]["cli_turn_totals"] == {"input_tokens": 5}
    assert report["warnings"] == [{"code": "invalid-usage", "source": "cli", "line": 1, "field": "usage"}]


@pytest.mark.parametrize("stamp", [None, "2026-09-21T17:00:00", "invalid"])
def test_unusable_snapshot_timestamp_is_visible_and_does_not_discard_response_usage(tmp_path, stamp):
    report = analyze(None, log(tmp_path, "rollout.jsonl", [usage("r", 20, stamp)]),
                     thread_id="s", turn_ids={"t"})
    assert report["usage"]["views"]["rollout_response_sum"] == {"input_tokens": 20}
    assert report["usage"]["views"]["rollout_last_turn_totals"] == {}
    assert report["warnings"] == [{"code": "unusable-usage-timestamp", "source": "rollout", "line": 1}]


def test_conflict_order_is_stable_across_hash_seeds(tmp_path):
    import os
    import subprocess
    import sys

    cli = log(tmp_path, "cli.jsonl", [{"type": "turn.completed", "usage": {
        "input_tokens": 1, "output_tokens": 2, "total_tokens": 3}}])
    event = usage("r", 4)
    event["payload"]["usage"].update(output_tokens=5, total_tokens=9)
    rollout = log(tmp_path, "rollout.jsonl", [event])
    command = [sys.executable, "-m", "tools.construction_measurement", "analyze", "--cli", str(cli),
               "--rollout", str(rollout), "--thread-id", "s", "--turn-id", "t"]
    outputs = [subprocess.run(command, env={**os.environ, "PYTHONHASHSEED": seed},
                              capture_output=True, text=True, check=True).stdout for seed in ("1", "2", "3")]
    # Only the measured analyzer overhead varies across identical invocations.
    normalized = []
    import yaml
    for output in outputs:
        value = yaml.safe_load(output)
        assert value["construction"].pop("analysis_seconds") >= 0
        normalized.append(json.dumps(value, sort_keys=True))
    assert len(set(normalized)) == 1


def analysis_entry(tmp_path, name, role="modeler", counters=None, *, thread=None, effort="xhigh"):
    """Make one synthetic provider-identified turn for the accounting tests."""
    counters = counters if counters is not None else {
        "input_tokens": 100, "cached_input_tokens": 60, "output_tokens": 20, "reasoning_output_tokens": 8,
    }
    event = usage("response", 0)
    event["payload"].update(thread_id=thread or name, usage=counters, turn_token_usage=counters)
    rollout = log(tmp_path, name + ".jsonl", [event, event, {
        "type": "turn_context", "payload": {"turn_id": "t", "model": "operator-model", "effort": effort, "service_tier": "standard"}}])
    report = analyze(None, rollout, thread_id=thread or name, turn_ids={"t"})
    path = tmp_path / (name + ".yaml")
    write_yaml(path, report)
    return {"path": str(path), "role": role, "usage_view": "rollout_response_sum"}


def test_accounting_deduplicates_sessions_and_keeps_subsets_and_roles_separate(tmp_path):
    entries = [analysis_entry(tmp_path, name, name, effort="max" if name == "comparison-analysis" else "xhigh") for name in
               ("modeler", "helper", "repair", "comparison-analysis", "development-setup")]
    value = {"analyses": entries + [entries[0]], "modeling_sessions_complete": True,
             "observations": {"total_elapsed_seconds": 100,
                              "queries": [{"query_id": "q", "response_bytes": 123,
                                           "estimated_payload_tokens": 99999, "estimator": "bytes/4"}]}}
    report = account(value)
    assert len(report["usage_records"]) == len(entries)
    assert report["modeler_including_helpers_and_repairs"] == {
        "input_tokens": 300, "cached_input_tokens": 180, "output_tokens": 60,
        "reasoning_output_tokens": 24, "total_inference_tokens": 360,
    }
    assert all(total["total_inference_tokens"] == 120 for total in report["totals_by_role"].values())
    assert report["observations"] == value["observations"]
    assert "Inference totals exclude query payload token estimates." in report["limitations"]
    assert all(check["status"] == "consistent" for check in report["modeler_settings"].values())
    assert report["warnings"] == []


def test_accounting_includes_all_turns_and_preserves_unknown_counters(tmp_path):
    event = usage("r", 10, turn="one")
    later = usage("r", 20, turn="two")
    path = tmp_path / "analysis.yaml"
    write_yaml(path, analyze(None, log(tmp_path, "r.jsonl", [event, later, later]), thread_id="s", turn_ids={"one", "two"}))
    report = account({"analyses": [{"path": str(path), "role": "repair", "usage_view": "rollout_response_sum"}]})
    assert len(report["usage_records"]) == 2
    total = report["modeler_including_helpers_and_repairs"]
    assert total["input_tokens"] == 30 and total["output_tokens"] is None
    assert total["total_inference_tokens"] is None
    assert {w["code"] for w in report["warnings"]} == {"session-inventory-unconfirmed"}
    assert report["modeler_settings"]["effort"]["status"] == "unknown"


def test_started_but_unfinished_cli_turn_prevents_claiming_complete_usage(tmp_path):
    cli = log(tmp_path, "cli.jsonl", [{"type": "thread.started", "thread_id": "s"},
        {"type": "turn.started", "turn_id": "one"},
        {"type": "turn.completed", "turn_id": "one", "usage": {"input_tokens": 10, "output_tokens": 2}},
        {"type": "turn.started", "turn_id": "two"}])
    report = analyze(cli)
    assert report["usage"]["views"]["cli_turn_totals"] == {}
    assert [r["turn_id"] for r in report["usage"]["records"]] == ["one", "two"]


def test_late_duplicate_does_not_steal_another_turns_identity_or_failed_usage(tmp_path):
    first = {"type": "turn.completed", "turn_id": "one", "usage": {"input_tokens": 10}}
    cli = log(tmp_path, "cli.jsonl", [{"type": "thread.started", "thread_id": "s"},
        {"type": "turn.started"}, first, {"type": "turn.started"}, first,
        {"type": "turn.failed", "turn_id": "two", "usage": {"input_tokens": 5}}])
    report = analyze(cli)
    assert report["usage"]["views"]["cli_turn_totals"] == {"input_tokens": 15}
    assert [r["turn_id"] for r in report["usage"]["records"]] == ["one", "two"]


def test_accounting_rejects_a_report_with_mixed_record_sessions(tmp_path):
    entry = analysis_entry(tmp_path, "mixed")
    report = load_yaml(tmp_path / "mixed.yaml")
    report["usage"]["records"][0]["thread_id"] = "unrelated"
    write_yaml(tmp_path / "mixed.yaml", report)
    with pytest.raises(MeasurementError, match="session-mismatch"):
        account({"analyses": [entry]})


def test_requested_turn_without_rollout_usage_is_unknown_instead_of_omitted(tmp_path):
    report = analyze(None, log(tmp_path, "r.jsonl", [usage("r", 10)]), thread_id="s", turn_ids={"t", "missing"})
    assert report["usage"]["views"]["rollout_response_sum"] == {}
    assert report["usage"]["views"]["rollout_last_turn_totals"] == {}
    missing = [r for r in report["usage"]["records"] if r["turn_id"] == "missing"]
    assert missing and all(r["counters"] == {} for r in missing)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("uncovered", [False, True])
def test_later_response_evidence_supersedes_only_its_turns_placeholder(tmp_path, reverse, uncovered):
    turns = {"t", "uncovered"} if uncovered else {"t"}
    early = analyze(None, log(tmp_path, "early.jsonl", []), thread_id="same", turn_ids=turns)
    early_path = tmp_path / "early.yaml"
    write_yaml(early_path, early)
    first = {"path": str(early_path), "role": "modeler", "usage_view": "rollout_response_sum"}
    later = analysis_entry(tmp_path, "later", thread="same", counters={"input_tokens": 10, "output_tokens": 2})
    assert account({"analyses": [first]})["modeler_including_helpers_and_repairs"]["input_tokens"] is None
    entries = [later, first] if reverse else [first, later]
    report = account({"analyses": entries})
    assert report["modeler_including_helpers_and_repairs"]["total_inference_tokens"] == (None if uncovered else 12)
    missing = [record["turn_id"] for record in report["usage_records"] if record["response_id"] is None]
    assert missing == (["uncovered"] if uncovered else [])
    assert load_yaml(early_path)["usage"]["records"] == early["usage"]["records"]


def test_response_cannot_supersede_a_placeholder_attributed_to_another_role(tmp_path):
    early_path = tmp_path / "early.yaml"
    write_yaml(early_path, analyze(None, log(tmp_path, "early.jsonl", []), thread_id="same", turn_ids={"t"}))
    first = {"path": str(early_path), "role": "helper", "usage_view": "rollout_response_sum"}
    later = analysis_entry(tmp_path, "later", thread="same")
    with pytest.raises(MeasurementError, match="conflicting-usage-attribution"):
        account({"analyses": [first, later]})


@pytest.mark.parametrize("fault,code", [("role", "conflicting-usage-attribution"),
                                      ("view", "conflicting-usage-view"), ("relative", "relative-analysis-path")])
def test_accounting_rejects_ambiguous_attribution_before_returning_totals(tmp_path, fault, code):
    first = analysis_entry(tmp_path, "worker")
    other = {**first}
    if fault == "role": other["role"] = "development-setup"
    if fault == "view": other["usage_view"] = "rollout_last_turn_totals"
    if fault == "relative": other["path"] = "analysis.yaml"
    with pytest.raises(MeasurementError, match=code):
        account({"analyses": [first, other]})


def test_conflicting_copies_and_invalid_subsets_remain_visible(tmp_path):
    first = analysis_entry(tmp_path, "first", counters={"input_tokens": 10, "cached_input_tokens": 11,
                           "output_tokens": 2, "reasoning_output_tokens": 3, "total_tokens": 999}, thread="same")
    second = analysis_entry(tmp_path, "second", counters={"input_tokens": 12}, thread="same")
    report = account({"analyses": [first, second]})
    assert report["modeler_including_helpers_and_repairs"]["total_inference_tokens"] == 12
    codes = [w["code"] for w in report["warnings"]]
    assert codes.count("invalid-usage-subset") == 2
    assert "provider-total-mismatch" in codes and "conflicting-accounted-usage" in codes


def test_ordinal_cli_turns_require_the_same_capture_for_deduplication(tmp_path):
    entries = []
    for i in range(2):
        cli = log(tmp_path, f"cli{i}.jsonl", [{"type": "thread.started", "thread_id": "same"},
            {"type": "turn.started"}, {"type": "turn.completed", "usage": {"input_tokens": i + 10}}])
        path = tmp_path / f"analysis{i}.yaml"
        write_yaml(path, analyze(cli))
        entries.append({"path": str(path), "role": "modeler", "usage_view": "cli_turn_totals"})
    assert len(account({"analyses": [entries[0], entries[0]]})["usage_records"]) == 1
    with pytest.raises(MeasurementError, match="ambiguous-cli-turn-identity"):
        account({"analyses": entries})


def test_historical_analysis_without_identity_records_is_retained_as_unknown(tmp_path):
    entry = analysis_entry(tmp_path, "old")
    report = load_yaml(tmp_path / "old.yaml")
    report["usage"].pop("records")
    write_yaml(tmp_path / "old.yaml", report)
    result = account({"analyses": [entry]})
    assert result["modeler_including_helpers_and_repairs"]["total_inference_tokens"] is None
    assert "usage-identities-unavailable" in {w["code"] for w in result["warnings"]}


def test_worker_effort_mismatch_and_unknown_launch_settings_are_visible(tmp_path):
    entry = analysis_entry(tmp_path, "wrong", effort="max")
    entry["requested_settings"] = {"model": "chosen-model", "effort": "max"}
    report = account({"analyses": [entry]})
    assert report["modeler_settings"]["effort"]["status"] == "mismatch"
    assert {w["setting"] for w in report["warnings"] if w["code"] == "effective-setting-mismatch"} == {"model", "effort"}
    assert report["sessions"][0]["settings"]["launch"]["effort"] is None
    observed = settings_record({"effort": "max"}, [{"effort": "xhigh"}], launched={"effort": "xhigh"})
    assert observed["request_overrides"] == ["effort"]
    assert observed["checks"][1]["status"] == "match"


def test_rollout_metadata_cannot_claim_another_session(tmp_path):
    path = log(tmp_path, "r.jsonl", [{"type": "session_meta", "payload": {"id": "other"}}, usage("r", 10)])
    with pytest.raises(MeasurementError, match="session-mismatch"):
        analyze(None, path, thread_id="s", turn_ids={"t"})


@pytest.mark.parametrize(("value", "field"), [
    ({"analyses": [{"path": "/analysis.yaml", "role": "unknown", "usage_view": "cli_turn_totals"}]}, "role"),
    ({"analyses": [], "observations": {"unknown": {}}}, "unknown"),
    ({"analyses": [], "observations": {"queries": [{"query_id": "q", "estimated_payload_tokens": 100}]}}, "estimator"),
])
def test_accounting_rejects_invalid_input_before_reading_reports(value, field):
    with pytest.raises(MeasurementError, match="invalid-record") as error:
        account(value)
    assert field in str(error.value)


def reader_events(call, text, start=1, cursor=None, next_cursor=None, stamp=1, turn="t"):
    """Return a literal read request, command observation and recorded delivery."""
    timestamp = f"2026-09-21T17:00:{stamp:02d}Z"
    result = {"operation": "files.read", "root": "/tooling", "segments": [{
        "path": "semantic-areas/example/semantic-model.md", "start_line": start,
        "start_column": 1, "text": text}], "complete": next_cursor is None, "next_cursor": next_cursor}
    output = json.dumps(result)
    command = "python -m agent_tools files read --root /tooling semantic-areas/example/semantic-model.md"
    if cursor:
        command += f" --cursor {cursor}"
    return [
        {"type": "response_item", "timestamp": timestamp, "payload": {"type": "custom_tool_call",
            "call_id": call, "name": "exec", "input": "opaque code", "turn_id": turn}},
        {"type": "event_msg", "timestamp": timestamp, "payload": {"type": "item_completed", "turn_id": turn,
            "item": {"type": "CommandExecution", "id": call + "-command", "command": command, "aggregated_output": output}}},
        {"type": "response_item", "timestamp": timestamp, "payload": {"type": "custom_tool_call_output",
            "call_id": call, "output": output, "internal_chat_message_metadata_passthrough": {"turn_id": turn}}},
    ]


def test_resource_delivery_separates_continuation_reread_changes_and_compaction(tmp_path):
    events = reader_events("a", "first\n", next_cursor="page2")
    events += reader_events("b", "second\n", start=2, cursor="page2", stamp=2)
    events += reader_events("c", "first\nsecond\n", stamp=3)
    events += reader_events("d", "FIRST\nsecond\n", stamp=4)
    events += [{"type": "compacted", "timestamp": "2026-09-21T17:00:05Z", "payload": {
        "compaction_response_id": "compact", "latest_token_usage_record": {"thread_id": "s", "turn_id": "t"}}}]
    events += reader_events("e", "FIRST\nsecond\n", stamp=6)
    # Identical event copies and unselected turns cannot inflate deliveries.
    events += events[-3:] + reader_events("e", "foreign", turn="old")
    report = analyze(None, log(tmp_path, "resources.jsonl", events), thread_id="s", turn_ids={"t"},
                     resource_roots=[{"name": "tooling", "path": "/tooling", "role": "tooling", "revision": "a" * 40}])
    ctx = report["construction"]["context"]
    rows = ctx["deliveries"]
    assert [r["relation"] for r in rows] == ["first-delivery", "pagination-continuation", "overlapping-reread",
                                              "changed-content", "overlapping-reread"]
    assert rows[-1]["post_compaction_redelivery"]
    assert rows[2]["overlap_bytes"] == len("first\nsecond\n")
    assert rows[0]["range"]["end_line_exclusive"] == 2
    assert rows[0]["version"]["repository_revision"] == "a" * 40
    assert rows[0]["version"]["file_sha256"] is None
    assert rows[0]["exposure"]["observed_request_inclusions"] is None
    assert ctx["resources"][0]["loading_requirement"] == "selected vocabulary before discovery"
    assert "text" not in rows[0]


@pytest.mark.parametrize("clipped", [False, True])
def test_guidance_bundle_deliveries_remain_visible_without_reopening_invocation_files(tmp_path, clipped):
    events = reader_events("bundle", "Meaning é🙂\n")
    value = {"operation": "construction.guidance", "stage": "discovery",
             "reading": json.loads(events[-1]["payload"]["output"])}
    output = json.dumps(value)
    events[1]["payload"]["item"].update(
        command="python -I -m agent_tools construction guidance --input /prepared/input.yaml --stage discovery",
        aggregated_output=output,
    )
    events[-1]["payload"]["output"] = (
        '{"operation":"construction.guidance","reading":…123 tokens truncated…' if clipped else output)
    report = analyze(None, log(tmp_path, "bundles.jsonl", events), thread_id="s", turn_ids={"t"},
                     resource_roots=[{"name": "tooling", "path": "/tooling", "role": "tooling"}])
    context = report["construction"]["context"]
    assert context["summary"]["guidance_request_count"] == 1
    assert context["summary"]["guidance_content_requests"] == 1
    assert context["guidance_requests"][0]["structured_response_observed"] == (not clipped)
    if clipped:
        assert context["deliveries"] == []
        assert "reader-delivery-unavailable" in {gap["code"] for gap in report["construction"]["gaps"]}
    else:
        assert context["summary"]["delivered_bytes"] == len("Meaning é🙂\n".encode())
        delivery, = context["deliveries"]
        assert delivery["range"]["start_line"] == 1
        assert not delivery["request_observed"]  # The resolved query was not recorded as a literal read command.


@pytest.mark.parametrize("delivery", ["structured", "nested", "flattened", "clipped", "missing", "conflict", "failed"])
def test_guidance_command_intent_is_not_promoted_to_delivered_content(tmp_path, delivery):
    events = reader_events("bundle", "Required vocabulary\n")
    bundle = {"operation": "construction.guidance", "stage": "final-review",
              "reading": json.loads(events[-1]["payload"]["output"])}
    full = json.dumps(bundle)
    item = events[1]["payload"]["item"]
    item.update(command="/runtime/python3 -m agent_tools construction guidance --input /old/input.yaml "
                "--stage final-review --max-bytes 128000", aggregated_output=full, exit_code=0)
    events[-1]["payload"]["output"] = full
    if delivery == "nested":
        events[-1]["payload"]["output"] = [{"type": "input_text", "text": json.dumps({
            "status": "fulfilled", "value": {"chunk_id": "chunk", "exit_code": 0, "output": full}})}]
    elif delivery == "flattened":
        events[-1]["payload"]["output"] = "semantic-model.md\nRequired vocabulary\n"
    elif delivery == "clipped":
        events[-1]["payload"]["output"] = 'Warning: truncated output (original token count: 20000)\n{"output":'
    elif delivery == "missing":
        events.pop()
    elif delivery == "conflict":
        events.append({**events[-1], "payload": {**events[-1]["payload"], "output": "different"}})
    elif delivery == "failed":
        item.update(exit_code=2, aggregated_output="invalid-guidance-selection")
        events[-1]["payload"]["output"] = "invalid-guidance-selection"
    # Copies and a foreign turn must not inflate command or delivery counts.
    events += [events[1], *reader_events("foreign", "Other content", turn="other")]
    report = analyze(None, log(tmp_path, "guidance.jsonl", events), thread_id="s", turn_ids={"t"})
    context = report["construction"]["context"]
    observed = delivery in ("structured", "nested")
    assert context["summary"]["guidance_content_requests"] == 1
    assert context["summary"]["guidance_structured_responses"] == int(observed)
    request, = context["guidance_requests"]
    assert request["max_bytes"] == 128000
    assert request["max_bytes_argument"] == "128000"
    assert request["exit_code"] == (2 if delivery == "failed" else 0)
    assert request["association"] == ("full-output-match" if observed or delivery == "failed" else "unresolved")
    assert context["summary"]["delivered_bytes"] == (len("Required vocabulary\n") if observed else 0)
    codes = {g["code"] for g in report["construction"]["gaps"]}
    assert ("guidance-delivery-unavailable" in codes) == (not observed and delivery != "failed")
    assert ("guidance-command-failed" in codes) == (delivery == "failed")
    assert report["usage"]["views"]["rollout_response_sum"] == {}


@pytest.mark.parametrize("delivery", ["complete", "page", "clipped", "missing"])
def test_guidance_path_selection_is_observed_without_claiming_instruction_delivery(tmp_path, delivery):
    events = reader_events("list", "unused")
    full = json.dumps({"operation": "construction.guidance.select", "entries": [{"path": "/old/rules.md"}],
                       "complete": delivery != "page", "next_cursor": "selection-page2" if delivery == "page" else None})
    events[1]["payload"]["item"].update(command="python -m agent_tools construction guidance "
        "--modeler-root /old/modeler --group architecture --stage discovery --list", aggregated_output=full)
    events[-1]["payload"]["output"] = full
    if delivery == "clipped":
        events[-1]["payload"]["output"] = 'Warning: truncated output (original token count: 20000)\n{"output":'
    elif delivery == "missing":
        events.pop()
    report = analyze(None, log(tmp_path, "selection.jsonl", events), thread_id="s", turn_ids={"t"})
    context = report["construction"]["context"]
    assert context["summary"]["guidance_selection_requests"] == 1
    assert context["summary"]["guidance_content_requests"] == 0
    assert context["summary"]["delivered_bytes"] == 0
    observed = delivery in ("complete", "page")
    request, = context["guidance_requests"]
    assert request["mode"] == "select"
    assert request["modeler_root"] == "/old/modeler"
    assert request["group"] == "architecture"
    assert request["resources"] == []
    assert request["association"] == ("full-output-match" if observed else "unresolved")
    assert request["structured_response_observed"] == observed
    assert request["response_complete"] == (delivery == "complete" if observed else None)
    assert request["response_next_cursor"] == ("selection-page2" if delivery == "page" else None)
    assert context["summary"]["guidance_structured_selection_responses"] == int(observed)
    assert ("guidance-selection-delivery-unavailable" in {g["code"] for g in report["construction"]["gaps"]}) == (not observed)
    assert "guidance-delivery-unavailable" not in {g["code"] for g in report["construction"]["gaps"]}


@pytest.mark.parametrize("suffix", ["--resource /old/a --resource /old/b --cursor page2", "--list", ""])
def test_guidance_request_parser_accepts_literal_commands_and_shell_envelopes(suffix):
    from tools.construction_measurement.evidence import guidance_request
    import shlex

    command = "python3 -m agent_tools construction guidance --input '/old/input file.yaml' --stage authoring " + suffix
    expected = guidance_request(command)
    assert expected["input"] == "/old/input file.yaml"
    assert expected["stage"] == "authoring"
    assert expected["mode"] == ("select" if suffix == "--list" else "read")
    assert expected["resources"] == (["/old/a", "/old/b"] if suffix.startswith("--resource") else [])
    assert expected["cursor"] == ("page2" if suffix.startswith("--resource") else None)
    assert guidance_request(["zsh", "-lc", command]) == expected
    assert guidance_request(shlex.split(command)) == expected
    for launcher in ("ca modeler", "/runtime/bin/python -I -m continuous_assurance modeler"):
        assert guidance_request(command.replace("python3 -m agent_tools", launcher)) == expected



@pytest.mark.parametrize("prefix", ['"$CA_PYTHON"', '"${CA_PYTHON}"', "uv run python", "uv run --locked python3"])
@pytest.mark.parametrize("budget,expected", [("128000", 128000), ("$PAGE_BYTES", None)])
def test_guidance_request_retains_documented_interpreter_and_numeric_or_unresolved_budget(prefix, budget, expected):
    from tools.construction_measurement.evidence import guidance_request

    value = guidance_request(f"{prefix} -m agent_tools construction guidance --input /old/input.yaml "
                             f"--stage final-review --max-bytes {budget}")
    assert value["max_bytes"] == expected
    assert value["max_bytes_argument"] == budget


@pytest.mark.parametrize("command", [
    "echo python -m agent_tools construction guidance --input a --stage discovery",
    "python -m agent_tools construction guidance --input a --stage discovery; cat other",
    "python -m agent_tools construction guidance --input a --stage discovery | cat",
    "python -m agent_tools construction guidance --input a --stage",
    "python -m agent_tools construction guidance --input a --modeler-root b --stage discovery",
    "python -m agent_tools construction guidance --input a --stage discovery --list --resource b",
    "python -m agent_tools construction guidance --input a --stage discovery --unknown value",
    "python -m agent_tools construction guidance --input a --stage discovery --stage authoring",
    "python-fake -m agent_tools construction guidance --input a --stage discovery",
    {"command": "opaque"}, None,
])
def test_guidance_request_parser_does_not_guess_opaque_or_ambiguous_commands(command):
    from tools.construction_measurement.evidence import guidance_request

    assert guidance_request(command) is None


def test_persisted_aggregate_cannot_establish_a_reader_request_match(tmp_path):
    marker = "\n... command output truncated for persistence ...\n"
    events = reader_events("a", "content" + marker)
    # An agent can print a stored aggregate verbatim. That text alone cannot
    # establish the reader command's complete output or its response identity.
    aggregate = "stored prefix" + marker + "stored suffix"
    events[1]["payload"]["item"]["aggregated_output"] = aggregate
    events[-1]["payload"]["output"] += "\n" + aggregate
    result = analyze(None, log(tmp_path, "persistence.jsonl", events), thread_id="s", turn_ids={"t"})
    ctx = result["construction"]["context"]
    assert ctx["requests"][0]["association"] == "unresolved"
    assert ctx["deliveries"][0]["request_observed"] is False
    assert ctx["deliveries"][0]["truncation_notice_in_response"] is False
    assert result["tool_outputs"]["responses_with_outer_notice"] == 0


@pytest.mark.parametrize("hazard", ["conflict", "clipped", "missing", "malformed-segment"])
def test_unusable_deliveries_remain_gaps_not_requested_bytes(tmp_path, hazard):
    events = reader_events("a", "secret content")
    if hazard == "conflict":
        other = json.loads(json.dumps(events[-1]))
        other["payload"]["output"] = "different"
        events.append(other)
    elif hazard == "clipped":
        events[-1]["payload"]["output"] = '{"operation":"files.read","segments": [\n…123 tokens truncated…'
    elif hazard == "missing":
        events.pop()
    else:
        value = json.loads(events[-1]["payload"]["output"])
        value["segments"][0]["start_line"] = -1
        events[-1]["payload"]["output"] = json.dumps(value)
    report = analyze(None, log(tmp_path, "broken.jsonl", events), thread_id="s", turn_ids={"t"})
    detail = report["construction"]
    assert detail["context"]["summary"]["delivered_bytes"] == 0
    assert len(detail["context"]["requests"]) == 1
    assert detail["gaps"]


def test_delivery_identity_includes_turn_and_unicode_ranges_use_lf(tmp_path):
    body = "a\u2028é\n"
    events = reader_events("same", body, turn="one") + reader_events("same", body, turn="two")
    detail = analyze(None, log(tmp_path, "turns.jsonl", events), thread_id="s", turn_ids={"one", "two"})["construction"]
    rows = detail["context"]["deliveries"]
    assert len({r["delivery_id"] for r in rows}) == 2
    assert [r["relation"] for r in rows] == ["first-delivery", "overlapping-reread"]
    assert rows[1]["overlap_bytes"] == len(body.encode())
    assert all(r["bytes"] == len(body.encode()) and r["estimated_tokens"] == len(body) / 4 for r in rows)
    assert all(r["range"]["end_line_exclusive"] == 2 for r in rows)


@pytest.mark.parametrize("root,cwd,matched", [
    ("/tooling/", None, True), ("/tooling/../tooling", None, True),
    (".", "/tooling", True), ("../tooling/", "/other", True),
    (".", None, False), ("/historical-symlink", None, False),
])
def test_reader_roots_use_recorded_paths_and_qualify_unresolved_aliases(tmp_path, root, cwd, matched):
    events = reader_events("first", "first\n", next_cursor="next")
    events += reader_events("second", "second\n", start=2, cursor="next", stamp=2)
    for event in events:
        command = event["payload"].get("item")
        if command:
            command["command"] = command["command"].replace("--root /tooling", f"--root {root}")
            if cwd:
                command["cwd"] = cwd
    detail = analyze(None, log(tmp_path, "roots.jsonl", events), thread_id="s", turn_ids={"t"})["construction"]
    ctx = detail["context"]
    assert all(r["request_observed"] == matched for r in ctx["deliveries"])
    assert ctx["deliveries"][1]["relation"] == ("pagination-continuation" if matched else "new-range")
    assert all(r["association"] == "full-output-match" for r in ctx["requests"])
    assert ("reader-request-root-unmatched" in {g["code"] for g in detail["gaps"]}) == (not matched)


@pytest.mark.parametrize("middle", ["response", "compaction", "omitted-turn"])
def test_resource_history_and_exposure_span_selected_turns(tmp_path, middle):
    events = reader_events("first", "content\n", turn="one")
    if middle == "compaction":
        events.append({"type": "compacted", "timestamp": "2026-09-21T17:00:02Z", "payload": {
            "compaction_response_id": "c", "latest_token_usage_record": {"thread_id": "s", "turn_id": "two"}}})
    elif middle == "omitted-turn":
        events.append({"type": "turn_context", "payload": {"turn_id": "skipped"}})
    events += reader_events("second", "content\n", turn="two", stamp=3)
    response = usage("later", 10, "2026-09-21T17:00:04Z")
    response["payload"]["turn_id"] = "two"
    events.append(response)
    detail = analyze(None, log(tmp_path, "history.jsonl", events), thread_id="s", turn_ids={"one", "two"})["construction"]
    first, second = detail["context"]["deliveries"]
    assert second["relation"] == "overlapping-reread"
    assert second["post_compaction_redelivery"] == (middle == "compaction")
    assert first["exposure"]["subsequent_responses_before_compaction"] == (1 if middle == "response" else 0)
    assert ("context-turn-selection-incomplete" in {g["code"] for g in detail["gaps"]}) == (middle == "omitted-turn")


def test_completion_correlates_usage_without_adding_subsets_or_overlaps(tmp_path):
    from datetime import datetime
    base = datetime.fromisoformat("2026-09-21T17:00:00+00:00").timestamp() * 1000
    marker = item("mark", "AgentMessage", base, base,
                  text='CONSTRUCTION_ACTIVITY {"activity":"authoring","subject":"question","reason":"initial","purpose":"initial-authoring","batch":"b"}')
    marker["timestamp"] = "2026-09-21T17:00:00Z"
    u = usage("r", 100, "2026-09-21T17:00:08Z")
    u["payload"]["usage"].update(cached_input_tokens=80, output_tokens=20, reasoning_output_tokens=5)
    compact = item("compact", "ContextCompaction", base + 4000, base + 9000)
    compact["timestamp"] = "2026-09-21T17:00:09Z"
    events = [marker, item("cmd", "CommandExecution", base + 1000, base + 6000), u, u, compact]
    result = analyze(None, log(tmp_path, "timing.jsonl", events), thread_id="s", turn_ids={"t"},
                     lifecycle={"started_at": "2026-09-21T17:00:00Z", "stopped_at": "2026-09-21T17:00:10Z"})
    work = result["construction"]["completion"]
    assert work["timing"]["observed_interval_union_seconds"] == 8
    assert work["timing"]["unexplained_wall_seconds"] == 2
    row = next(r for r in work["by_purpose"] if r["purpose"] == "initial-authoring")
    assert row["response_count"] == 1 and row["usage"]["total_inference_tokens"] == 120
    assert row["self_reported_span_seconds"] == 9
    assert work["timing"]["union_seconds_by_kind"]["provider-request"] is None
    assert work["responses"][0]["activity_id"] == work["activities"][0]["activity_id"]


def test_resource_binding_identity_is_unambiguous_and_schema_checked():
    with pytest.raises(MeasurementError, match="ambiguous-resource-binding"):
        analyze(None, resource_roots=[{"name": "x", "path": p, "role": "source"} for p in ("/a", "/b")])
    with pytest.raises(MeasurementError, match="invalid-record"):
        analyze(None, resource_roots=[{"name": "x", "path": "relative", "role": "source"}])


def test_construction_report_keeps_counter_and_evidence_qualifications(tmp_path):
    from tools.construction_measurement.investigation import render_report
    report = analyze(None, log(tmp_path, "read.jsonl", reader_events("a", "private payload")), thread_id="s", turn_ids={"t"})
    text = render_report(report)
    assert "private payload" not in text
    assert "Resource delivery timeline" in text and "provider-resource-retention-unavailable" in text
    assert "unexplained" in text.lower() and "subset" in text
    compact = analysis_summary(report)["construction"]
    assert "deliveries" not in compact["context"]
    assert "intervals" not in compact["timing"]
    assert "lifecycle" not in compact["timing"]
    assert "changes" not in compact["artifacts"]


def test_report_counts_repeated_gaps_and_summary_keeps_process_details_external():
    from tools.construction_measurement.investigation import render_report

    process = {"signals": ["SIGTERM"], "artifact_collection_errors": [{"code": "example"}]}
    report = analyze(None, lifecycle=process)
    report["construction"]["gaps"].extend([{"code": "example", "line": n} for n in (1, 2, 3)])
    rendered = render_report(report)
    assert rendered.count("- `example` (3)") == 1
    assert len([g for g in report["construction"]["gaps"] if g["code"] == "example"]) == 3
    assert report["construction"]["completion"]["timing"]["lifecycle"] == process
    assert "lifecycle" not in analysis_summary(report)["construction"]["timing"]


def test_artifact_collector_preserves_versions_sections_and_observation_boundary(tmp_path):
    from tools.construction_measurement.artifacts import ArtifactCollector
    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    evidence.mkdir()
    facet = root / "model/area/kind/facet.md"
    facet.parent.mkdir(parents=True)
    collector = ArtifactCollector(root, evidence, root / "construction/group")
    collector.thread_id, collector.turn_id, collector.turn_identity = "s", "t", "provider"
    facet.write_text("# Facet\n## Claim\nOriginal\n## Support\nStable\n")
    collector.capture("item-completed", cli_item_id="create")
    collector.activity = {"activity": "validation-repair", "subject": "narrow claim", "reason": "repair",
                          "purpose": "semantic-correction", "batch": "review-one"}
    validation = root / "construction/group/validation.json"
    validation.parent.mkdir(parents=True)
    validation.write_text(json.dumps({"diagnostics": [{"code": "example-finding"}]}))
    facet.write_text("# Facet\n## Claim\nNarrowed\n## Support\nStable\n")
    collector.capture("item-completed", cli_item_id="repair")
    collector.capture("item-completed", cli_item_id="no-change")
    facet.unlink()
    collector.capture("item-completed", cli_item_id="delete")
    facet.write_text("# Facet\n## Claim\nRestored\n")
    collector.capture("final")
    analysis = analyze(None, artifacts_path=collector.path, thread_id="s", turn_ids={"t"})
    history = analysis["construction"]["artifacts"]
    assert [c["operation"] for c in history["changes"]] == ["created", "modified", "deleted", "recreated"]
    change = history["changes"][1]
    assert [s["section"] for s in change["changed_sections"]] == ["Facet / Claim [1]"]
    assert change["classification"] == "semantic-correction" and change["batch"] == "review-one"
    assert change["findings"][0]["diagnostic_codes"] == {"example-finding": 1}
    assert change["before"]["sha256"] == history["changes"][0]["after"]["sha256"]
    assert history["summary"]["observed_revisions"] == 4
    assert history["summary"]["audited_logical_writes"] is None
    assert not collector.errors and collector.total_seconds > 0
    # Corruption cannot silently retain a verified artifact version.
    from pathlib import Path
    Path(change["before"]["payload"]).write_text("corrupted")
    report = analyze(None, artifacts_path=collector.path, thread_id="s", turn_ids={"t"})
    assert "artifact-version-mismatch" in {g["code"] for g in report["construction"]["gaps"]}


def audit_observation():
    return {"observation_id": "retained-batch", "origin": "retained-audit",
        "boundary": "Logical writes named by the retained audit; intermediate bytes were not captured.",
        "thread_id": "s", "turn_id": "t", "turn_identity": "provider", "cli_item_id": "item", "line": None,
        "timestamp": "2026-09-21T17:00:01Z", "activity": None, "findings": [], "collection_seconds": None, "gaps": [],
        "changes": [{"path": "model/area/kind/a.md", "operation": "modified", "before": None, "after": None,
            "changed_sections": [], "classification": "representation-repair", "classification_basis": "Retained audit finding",
            "logical_writes": 2, "evidence": ["/retained/audit.json#batch-one"]}]}


def test_retained_artifact_audit_deduplicates_without_inventing_versions(tmp_path):
    value = audit_observation()
    path = log(tmp_path, "audit.jsonl", [value, value])
    detail = analyze(None, artifacts_path=path, thread_id="s", turn_ids={"t"})["construction"]
    assert detail["artifacts"]["summary"]["audited_logical_writes"] == 2
    assert detail["artifacts"]["summary"]["observed_revisions"] is None
    assert detail["artifacts"]["changes"][0]["after"] is None
    assert "artifact-versions-unavailable" in {g["code"] for g in detail["gaps"]}
    # Evidence is mandatory for a classification imported from an earlier audit.
    value["changes"][0]["evidence"] = []
    with pytest.raises(MeasurementError, match="invalid-record"):
        analyze(None, artifacts_path=log(tmp_path, "invalid-audit.jsonl", [value]), thread_id="s", turn_ids={"t"})


def test_artifact_snapshot_symlinks_and_missing_versions_are_gaps(tmp_path):
    from tools.construction_measurement.artifacts import ArtifactCollector
    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    evidence.mkdir()
    (root / "model").mkdir(parents=True)
    external = tmp_path / "outside.md"
    external.write_text("not candidate evidence")
    (root / "model/link.md").symlink_to(external)
    collector = ArtifactCollector(root, evidence, root / "construction/group")
    collector.thread_id, collector.turn_id, collector.turn_identity = "s", "t", "provider"
    collector.capture("final")
    detail = analyze(None, artifacts_path=collector.path, thread_id="s", turn_ids={"t"})["construction"]
    assert detail["artifacts"]["summary"]["observed_revisions"] == 0
    assert "artifact-snapshot-unavailable" in {g["code"] for g in detail["gaps"]}
    assert not list((evidence / "artifact-versions").iterdir())


def test_collector_resolves_selected_root_aliases_and_future_records(tmp_path):
    from tools.construction_measurement.artifacts import ArtifactCollector

    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    (root / "model").mkdir(parents=True)
    evidence.mkdir()
    (root / "model/facet.md").write_text("# Facet\n")
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path, target_is_directory=True)
    collector = ArtifactCollector(alias / "candidate", alias / "evidence",
                                  alias / "candidate/construction/current")
    assert collector.candidate == root and collector.directory == evidence
    assert collector.records == root / "construction/current"
    collector.records.mkdir(parents=True)
    (collector.records / "validation.json").write_text(json.dumps({"diagnostics": [{"code": "current"}]}))
    collector.capture("record-created")
    observations = [json.loads(line) for line in collector.path.read_text().splitlines()]
    assert not any(observation["gaps"] for observation in observations)
    assert observations[0]["changes"][0]["path"] == "model/facet.md"
    assert observations[1]["findings"][0]["diagnostic_codes"] == {"current": 1}
    (root / "model/link.md").symlink_to(tmp_path / "unapproved.md")
    collector.capture("linked-member")
    latest = json.loads(collector.path.read_text().splitlines()[-1])
    assert [gap["code"] for gap in latest["gaps"]] == ["artifact-snapshot-unavailable"]


def test_artifact_capture_from_empty_candidate_through_model_directory_removal(tmp_path):
    import shutil
    from tools.construction_measurement.artifacts import ArtifactCollector

    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    records = root / "construction/group"
    records.mkdir(parents=True)
    evidence.mkdir()
    collector = ArtifactCollector(root, evidence, records)
    collector.capture("before-authoring")
    facet = root / "model/area/kind/facet.md"
    facet.parent.mkdir(parents=True)
    facet.write_text("# Facet\nCreated\n")
    collector.capture("after-authoring")
    shutil.rmtree(root / "model")
    collector.capture("after-removal")
    observations = [json.loads(line) for line in collector.path.read_text().splitlines()]
    assert not any(row["gaps"] for row in observations)
    assert [row["changes"] for row in observations[:2]] == [[], []]
    created, deleted = [row["changes"][0] for row in observations[2:]]
    assert created["operation"] == "created" and deleted["operation"] == "deleted"
    assert deleted["before"] == created["after"] and deleted["after"] is None


def test_artifact_findings_are_current_reports_from_the_assigned_group(tmp_path):
    from tools.construction_measurement.artifacts import ArtifactCollector

    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    records = root / "construction/current"
    earlier = root / "construction/earlier"
    records.mkdir(parents=True)
    earlier.mkdir()
    evidence.mkdir()
    (earlier / "validation.json").write_text(json.dumps({"diagnostics": [{"code": "predecessor"}]}))
    report = records / "validation.json"
    report.write_text(json.dumps({"diagnostics": [{"code": "current"}]}))
    collector = ArtifactCollector(root, evidence, records)
    report.unlink()
    collector.capture("report-removed")
    first, last = [json.loads(line) for line in collector.path.read_text().splitlines()]
    assert [f["diagnostic_codes"] for f in first["findings"]] == [{"current": 1}]
    assert first["findings"][0]["path"] == "construction/current/validation.json"
    assert not last["findings"] and not first["gaps"] and not last["gaps"]


def test_failed_artifact_traversal_does_not_report_observed_files_as_deleted(tmp_path, monkeypatch):
    from tools.construction_measurement import artifacts

    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    (root / "model").mkdir(parents=True)
    evidence.mkdir()
    (root / "model/facet.md").write_text("# Existing\n")
    collector = artifacts.ArtifactCollector(root, evidence, root / "construction/group")
    def denied(root, *, onerror, followlinks):
        onerror(PermissionError("unreadable candidate"))
    monkeypatch.setattr(artifacts.os, "walk", denied)
    collector.capture("unreadable")
    last = json.loads(collector.path.read_text().splitlines()[-1])
    assert last["changes"] == [] and "model/facet.md" in collector.versions
    assert [g["code"] for g in last["gaps"]] == ["artifact-scan-unavailable"]


def test_partial_turn_selection_cannot_admit_unmapped_cli_artifact_ordinals(tmp_path):
    value = audit_observation()
    value.update(origin="collector", turn_id="1", turn_identity="cli-ordinal")
    value["changes"][0]["logical_writes"] = None
    turns = [{"type": "turn_context", "payload": {"turn_id": turn}} for turn in ("first", "second")]
    report = analyze(None, log(tmp_path, "turns.jsonl", turns), thread_id="s", turn_ids={"second"},
                     artifacts_path=log(tmp_path, "observations.jsonl", [value]))
    assert report["construction"]["artifacts"]["changes"] == []
    assert "artifact-turn-selection-unavailable" in {g["code"] for g in report["construction"]["gaps"]}


def test_missing_selected_turn_timing_cannot_establish_total_wall_time(tmp_path):
    event = item("cmd", "CommandExecution", 0, 2000)
    report = analyze(None, log(tmp_path, "partial-time.jsonl", [event]), thread_id="s", turn_ids={"t", "other"},
                     end_at="2026-09-21T17:00:20Z")
    assert report["construction"]["completion"]["timing"]["selected_wall_seconds"] is None
    assert "selected-turn-timing-incomplete" in {g["code"] for g in report["construction"]["gaps"]}


def test_unrelated_lifecycle_cannot_supply_selected_session_timing():
    with pytest.raises(MeasurementError, match="session-mismatch"):
        analyze(None, thread_id="s", lifecycle={"thread_ids": ["another"]})


def test_cli_only_receipts_supply_command_intervals_without_provider_response_usage(tmp_path):
    cli = log(tmp_path, "cli-only.jsonl", [{"type": "thread.started", "thread_id": "s"}, {"type": "turn.started"},
        {"type": "item.started", "item": {"id": "c", "type": "command_execution"}},
        {"type": "item.completed", "item": {"id": "c", "type": "command_execution"}},
        {"type": "turn.completed", "turn_id": "provider-turn", "usage": {"input_tokens": 5}}])
    receipts = log(tmp_path, "receipts.jsonl", [{"line": line, "received_at": f"2026-09-21T17:00:{stamp:02d}Z"}
                                               for line, stamp in ((3, 1), (4, 3))])
    detail = analyze(cli, receipts_path=receipts)["construction"]["completion"]
    assert detail["timing"]["union_seconds_by_kind"]["command"] == 2
    assert detail["timing"]["intervals"][0]["basis"] == "cli-receipt"
    assert detail["timing"]["intervals"][0]["turn_id"] == "provider-turn"
    assert detail["responses"] == []


def activity_event(identity, stamp, purpose="initial-authoring", turn="t"):
    """Build an explicit activity boundary for synthetic attribution histories."""
    event = item(identity, "AgentMessage", None, None, text="CONSTRUCTION_ACTIVITY " + json.dumps({
        "activity": "authoring", "purpose": purpose, "subject": "fixture batch", "reason": "continuation"}))
    event["timestamp"] = f"2026-09-21T17:00:{stamp:02d}Z" if stamp is not None else None
    event["payload"]["turn_id"] = turn
    return event


def turn_boundary(kind, stamp, turn="t"):
    return {"type": "event_msg", "timestamp": f"2026-09-21T17:00:{stamp:02d}Z",
            "payload": {"type": kind, "thread_id": "s", "turn_id": turn}}


@pytest.mark.parametrize("invalid", ["missing-purpose", "unsupported-purpose", "bad-json"])
def test_attribution_coverage_partitions_elapsed_usage_and_resources(tmp_path, invalid):
    from tools.construction_measurement.investigation import render_report

    bad = activity_event("invalid", 6)
    body = json.loads(bad["payload"]["item"]["text"].split(" ", 1)[1])
    body.pop("purpose")
    if invalid == "unsupported-purpose":
        body["purpose"] = "invented"
    bad["payload"]["item"]["text"] = "CONSTRUCTION_ACTIVITY " + ("{" if invalid == "bad-json" else json.dumps(body))
    boundaries = {2: activity_event("author", 2), 4: activity_event("uncertain", 4, "unknown"), 6: bad,
                  8: activity_event("review", 8, "author-self-review"),
                  12: activity_event("recover", 12, "context-recovery")}
    events = [turn_boundary("task_started", 0)]
    for stamp in range(1, 14):
        if stamp in boundaries:
            events.append(boundaries[stamp])
        elif stamp == 10:
            compact = usage("compact", 15, "2026-09-21T17:00:10Z")
            compact["payload"]["usage"]["output_tokens"] = 3
            events += [compact, {"type": "compacted", "timestamp": compact["timestamp"], "payload": {
                "turn_id": "t", "compaction_response_id": "compact"}}]
        else:
            events += reader_events(str(stamp), "payload", stamp=stamp)
            response = usage(str(stamp), 10, f"2026-09-21T17:00:{stamp:02d}Z")
            response["payload"]["usage"].update(output_tokens=2, cached_input_tokens=4, reasoning_output_tokens=1)
            events += [response, response]  # Duplicate copies are one provider response.
    events.append(turn_boundary("task_complete", 14))
    report = analyze(None, log(tmp_path, "coverage.jsonl", events), thread_id="s", turn_ids={"t"})
    detail = report["construction"]
    coverage = detail["attribution"]
    assert coverage["markers"] == {"valid": 4, "invalid": 1, "unknown_purpose": 1, "untimed": 0}
    assert coverage["elapsed_coverage_available"]
    rows = {r["status"]: r for r in coverage["rows"]}
    assert [rows[k]["elapsed_seconds"] for k in ("attributed", "unknown-purpose", "unattributed")] == [6, 2, 6]
    assert sum(r["elapsed_percent"] for r in rows.values()) == pytest.approx(100, abs=0.001)
    for name, count in (("attributed", 3), ("unknown-purpose", 1), ("unattributed", 3)):
        row = rows[name]
        assert row["response_count"] == row["delivery_count"] == count
        assert row["delivered_bytes"] == count * len("payload")
        assert row["usage"] == {"input_tokens": 10 * count, "cached_input_tokens": 4 * count,
            "output_tokens": 2 * count, "reasoning_output_tokens": count, "total_inference_tokens": 12 * count}
    assert coverage["compaction_response_count"] == 1
    assert coverage["compaction_usage"]["total_inference_tokens"] == 18
    assert {"invalid-activity-marker", "activity-purpose-unknown", "activity-attribution-incomplete"} <= {
        g["code"] for g in detail["gaps"]}
    assert report["items"]["marker_bytes"] == sum(len(e["payload"]["item"]["text"].encode()) for e in boundaries.values())
    assert analysis_summary(report)["construction"]["attribution"] == coverage
    text = render_report(report)
    assert "| unknown-purpose | 2.0 |" in text and "Markers: 4 valid, 1 invalid" in text
    assert "Provider compaction responses reported separately: 1" in text


@pytest.mark.parametrize("kind", ["compacted", "ContextCompaction", "context_compaction"])
def test_compaction_without_provider_usage_identity_requires_a_fresh_marker(tmp_path, kind):
    if kind == "compacted":
        compact = {"type": kind, "payload": {"turn_id": "t"}}
    else:
        compact = item("compact", kind, None, None)
    compact["timestamp"] = "2026-09-21T17:00:02Z"
    events = [turn_boundary("task_started", 0), activity_event("author", 0), *reader_events("before", "content"), compact, compact,
              *reader_events("after", "content", stamp=3), usage("after", 10, "2026-09-21T17:00:03Z"),
              activity_event("recover", 4, "context-recovery"), *reader_events("recovered", "content", stamp=5),
              usage("recovered", 20, "2026-09-21T17:00:05Z"), turn_boundary("task_complete", 6)]
    detail = analyze(None, log(tmp_path, "compact.jsonl", events), thread_id="s", turn_ids={"t"})["construction"]
    assert [r["purpose"] for r in detail["completion"]["responses"]] == ["unattributed", "context-recovery"]
    assert [r["elapsed_seconds"] for r in detail["attribution"]["rows"]] == [4, 0, 2]
    assert len(detail["completion"]["compactions"]) == 1
    deliveries = detail["context"]["deliveries"]
    assert [d["context_window"] for d in deliveries] == [0, 1, 1]
    assert [d["post_compaction_redelivery"] for d in deliveries] == [False, True, False]
    assert [d["purpose"] for d in deliveries] == ["initial-authoring", "unattributed", "context-recovery"]
    assert [d["exposure"]["subsequent_responses_before_compaction"] for d in deliveries] == [0, 2, 1]


@pytest.mark.parametrize("identified", [False, True])
def test_compacted_event_and_completed_item_share_one_boundary(tmp_path, identified):
    from datetime import datetime

    base = datetime.fromisoformat("2026-09-21T17:00:00+00:00").timestamp() * 1000
    compact = {"type": "compacted", "timestamp": "2026-09-21T17:00:03Z", "payload": {"turn_id": "t"}}
    if identified:
        compact["payload"]["compaction_response_id"] = "compact-response"
    completed = item("compact-item", "ContextCompaction", base + 2000, base + 4000)
    completed["timestamp"] = "2026-09-21T17:00:04Z"
    events = [activity_event("author", 0), *reader_events("before", "content"),
              usage("before", 1, "2026-09-21T17:00:02Z"), compact, compact,
              usage("compact-response", 10, "2026-09-21T17:00:03Z"), completed, completed,
              *reader_events("after", "content", stamp=5)]
    detail = analyze(None, log(tmp_path, "paired-compaction.jsonl", events), thread_id="s", turn_ids={"t"})["construction"]
    boundaries = detail["completion"]["compactions"]
    assert len(boundaries) == 1 and len(boundaries[0]["observations"]) == 2
    assert boundaries[0]["item_id"] == "compact-item"
    assert boundaries[0]["response_id"] == ("compact-response" if identified else None)
    assert detail["completion"]["activities"][0]["end_at"] == compact["timestamp"]
    assert detail["completion"]["responses"][-1]["purpose"] == ("compaction" if identified else "unattributed")
    before, after = detail["context"]["deliveries"]
    assert before["exposure"]["subsequent_responses_before_compaction"] == 1
    assert after["context_window"] == 1 and after["post_compaction_redelivery"]


def test_ambiguous_compaction_pairing_keeps_observations_and_diagnostics(tmp_path):
    from datetime import datetime

    base = datetime.fromisoformat("2026-09-21T17:00:00+00:00").timestamp() * 1000
    compact = {"type": "compacted", "timestamp": "2026-09-21T17:00:03Z", "payload": {"turn_id": "t"}}
    items = [item(name, "ContextCompaction", base + 2000, base + 4000) for name in ("a", "b")]
    for completed in items:
        completed["timestamp"] = "2026-09-21T17:00:04Z"
    detail = analyze(None, log(tmp_path, "ambiguous-compaction.jsonl", [compact, *items]),
                     thread_id="s", turn_ids={"t"})["construction"]
    assert len(detail["completion"]["compactions"]) == 3
    assert len([g for g in detail["gaps"] if g["code"] == "compaction-boundary-association-ambiguous"]) == 2


@pytest.mark.parametrize("evidence", ["timed", "untimed", "unselected-turn"])
def test_cli_compaction_uses_timestamps_for_rollout_resource_history(tmp_path, evidence):
    turn = "other" if evidence == "unselected-turn" else "t"
    marker = activity_event("marker", 0, turn=turn)["payload"]["item"]
    marker["type"] = "agent_message"
    cli = log(tmp_path, "cli.jsonl", [{"type": "thread.started", "thread_id": "s"},
        {"type": "turn.started", "turn_id": turn}, {"type": "item.completed", "item": marker},
        {"type": "item.completed", "item": {"id": "compact", "type": "context_compaction"}}])
    receipts = [{"line": 3, "received_at": "2026-09-21T17:00:00Z"}]
    if evidence != "untimed":
        receipts.append({"line": 4, "received_at": "2026-09-21T17:00:02Z"})
    events = reader_events("before", "content") + reader_events("after", "content", stamp=3)
    events = [e for e in events if e["type"] == "response_item"]
    events += [usage("after", 10, "2026-09-21T17:00:04Z")]
    detail = analyze(cli, log(tmp_path, "rollout.jsonl", events), thread_id="s", turn_ids={"t"},
                     receipts_path=log(tmp_path, "receipts.jsonl", receipts))["construction"]
    before, after = detail["context"]["deliveries"]
    assert before["context_window"] == 0
    assert after["context_window"] == (1 if evidence == "timed" else 0)
    assert after["post_compaction_redelivery"] == (evidence == "timed")
    assert before["exposure"]["subsequent_responses_before_compaction"] == (0 if evidence == "timed" else 1)
    assert ("compaction-order-unavailable" in {g["code"] for g in detail["gaps"]}) == (evidence == "untimed")


def test_each_turn_needs_a_marker_and_elapsed_coverage_excludes_interturn_gaps(tmp_path):
    events = [turn_boundary("task_started", 0), activity_event("first", 0), turn_boundary("task_complete", 5),
              turn_boundary("task_started", 6, "two"), usage("before", 10, "2026-09-21T17:00:07Z", "two"),
              activity_event("inventory", 8, "inventory", "two"), usage("after", 20, "2026-09-21T17:00:10Z", "two"),
              turn_boundary("task_complete", 10, "two")]
    detail = analyze(None, log(tmp_path, "turns.jsonl", events), thread_id="s", turn_ids={"t", "two"})["construction"]
    assert [r["purpose"] for r in detail["completion"]["responses"]] == ["unattributed", "inventory"]
    assert detail["completion"]["timing"]["selected_wall_seconds"] == 9
    assert [r["elapsed_seconds"] for r in detail["attribution"]["rows"]] == [7, 0, 2]


@pytest.mark.parametrize("entry,first_complete", [("task_started", True), ("task_started", False), ("turn_context", False)])
def test_operator_stop_closes_only_the_final_selected_turn(tmp_path, entry, first_complete):
    def start(stamp, turn):
        event = turn_boundary("task_started", stamp, turn)
        if entry == "turn_context":
            event["type"] = "turn_context"
        return event

    events = [start(0, "z-first"), activity_event("first", 1, turn="z-first")]
    if first_complete:
        events.append(turn_boundary("task_complete", 5, "z-first"))
    events += [start(6, "a-last"), activity_event("last", 7, turn="a-last"),
               usage("last", 10, "2026-09-21T17:00:08Z", "a-last"),
               {"type": "turn_context", "payload": {"turn_id": "z-first"}}]
    # Neither lexical turn order nor a repeated earlier context chooses the end.
    report = analyze(None, log(tmp_path, "interrupted-turns.jsonl", events), thread_id="s",
                     turn_ids={"z-first", "a-last"}, end_at="2026-09-21T17:00:10Z")
    work = report["construction"]["completion"]
    spans = {a["turn_id"]: a["self_reported_span_seconds"] for a in work["activities"]}
    assert spans == {"z-first": 4 if first_complete else None, "a-last": 3}
    final = next(b for b in work["timing"]["turn_bounds"] if b["turn_id"] == "a-last")
    assert final["end_basis"] == "operator-end-at"
    assert report["construction"]["attribution"]["elapsed_coverage_available"] == first_complete
    assert work["timing"]["selected_wall_seconds"] == (9 if first_complete else None)
    assert "final-turn-order-unavailable" not in {g["code"] for g in report["construction"]["gaps"]}


def test_operator_stop_never_extends_a_completed_final_turn_or_closes_an_earlier_one(tmp_path):
    events = [turn_boundary("task_started", 0, "first"), activity_event("first", 1, turn="first"),
              turn_boundary("task_started", 6, "last"), activity_event("last", 7, turn="last"),
              turn_boundary("task_complete", 8, "last")]
    work = analyze(None, log(tmp_path, "completed-final.jsonl", events), thread_id="s", turn_ids={"first", "last"},
                   end_at="2026-09-21T17:00:10Z")["construction"]["completion"]
    assert [a["self_reported_span_seconds"] for a in work["activities"]] == [None, 1]
    assert all("end_basis" not in b for b in work["timing"]["turn_bounds"])


@pytest.mark.parametrize("missing", ["all-entries", "one-entry"])
def test_operator_stop_cannot_guess_final_turn_when_entry_evidence_is_missing(tmp_path, missing):
    events = [activity_event("first", 1, turn="first")]
    if missing == "one-entry":
        events.append(turn_boundary("task_started", 6, "last"))
    events += [activity_event("last", 7, turn="last"), usage("r", 10, "2026-09-21T17:00:08Z", "last")]
    detail = analyze(None, log(tmp_path, "unknown-order.jsonl", events), thread_id="s", turn_ids={"first", "last"},
                     end_at="2026-09-21T17:00:10Z")["construction"]
    assert "final-turn-order-unavailable" in {g["code"] for g in detail["gaps"]}
    assert all(a["self_reported_span_seconds"] is None for a in detail["completion"]["activities"])
    assert detail["completion"]["responses"][0]["counters"]["input_tokens"] == 10


def test_cli_only_operator_stop_uses_observed_turn_order(tmp_path):
    events, receipts = [], []
    for identity, stamp in (("z-first", 1), ("a-last", 7)):
        marker = activity_event(identity, stamp)["payload"]["item"]
        marker["type"] = "agent_message"
        events += [{"type": "turn.started", "turn_id": identity}, {"type": "item.completed", "item": marker},
                   {"type": "turn.completed", "turn_id": identity}]
        receipts.append({"line": len(events) - 1, "received_at": f"2026-09-21T17:00:{stamp:02d}Z"})
    work = analyze(log(tmp_path, "cli.jsonl", events), receipts_path=log(tmp_path, "receipts.jsonl", receipts),
                   end_at="2026-09-21T17:00:10Z")["construction"]["completion"]
    assert [a["self_reported_span_seconds"] for a in work["activities"]] == [None, 3]


@pytest.mark.parametrize("fault", ["no-markers", "untimed-marker", "incomplete-turn", "overlapping-turns"])
def test_missing_attribution_evidence_keeps_usage_and_reports_timing_limits(tmp_path, fault):
    events = [turn_boundary("task_started", 0), usage("r", 10, "2026-09-21T17:00:01Z")]
    turns = {"t"}
    if fault == "untimed-marker":
        events.insert(1, activity_event("untimed", None))
    if fault != "incomplete-turn":
        events.append(turn_boundary("task_complete", 2))
    if fault == "overlapping-turns":
        turns.add("two")
        events += [turn_boundary("task_started", 1, "two"), turn_boundary("task_complete", 3, "two")]
    detail = analyze(None, log(tmp_path, "missing.jsonl", events), thread_id="s", turn_ids=turns)["construction"]
    coverage = detail["attribution"]
    row = next(r for r in coverage["rows"] if r["status"] == "unattributed")
    assert row["response_count"] == 1 and row["usage"]["input_tokens"] == 10
    assert coverage["elapsed_coverage_available"] == (fault == "no-markers")
    assert row["elapsed_seconds"] == (2 if fault == "no-markers" else None)
    codes = {g["code"] for g in detail["gaps"]}
    assert ("activity-attribution-time-unavailable" in codes) == (fault != "no-markers")
    assert ("activity-markers-unavailable" in codes) == (fault != "untimed-marker")
    assert coverage["markers"]["untimed"] == (1 if fault == "untimed-marker" else 0)
    assert next(r for r in coverage["rows"] if r["status"] == "unknown-purpose")["usage"]["input_tokens"] is None


def test_shared_timestamp_uses_record_order_for_responses_and_deliveries(tmp_path):
    bad = activity_event("invalid", 1)
    bad["payload"]["item"]["text"] = "CONSTRUCTION_ACTIVITY {}"
    events = [turn_boundary("task_started", 0), *reader_events("before", "x"),
              usage("before", 1, "2026-09-21T17:00:01Z"), activity_event("author", 1),
              *reader_events("during", "x"), usage("during", 2, "2026-09-21T17:00:01Z"), bad,
              *reader_events("after", "x"), usage("after", 3, "2026-09-21T17:00:01Z"),
              activity_event("recover", 1, "context-recovery"), usage("recovered", 4, "2026-09-21T17:00:01Z"),
              turn_boundary("task_complete", 2)]
    detail = analyze(None, log(tmp_path, "ties.jsonl", events), thread_id="s", turn_ids={"t"})["construction"]
    assert [r["purpose"] for r in detail["completion"]["responses"]] == [
        "unattributed", "initial-authoring", "unattributed", "context-recovery"]
    assert [d["purpose"] for d in detail["context"]["deliveries"]] == ["unattributed", "initial-authoring", "unattributed"]


@pytest.mark.parametrize("last", ["valid", "invalid", "unknown"])
def test_multiple_markers_in_one_message_use_the_last_boundary(tmp_path, last):
    event = activity_event("multiple", 1)
    valid = event["payload"]["item"]["text"]
    invalid = "CONSTRUCTION_ACTIVITY {}"
    event["payload"]["item"]["text"] = "\n".join({
        "valid": [invalid, valid], "invalid": [valid, invalid],
        "unknown": [valid, activity_event("unknown", 1, "unknown")["payload"]["item"]["text"]]}[last])
    events = [turn_boundary("task_started", 0), event, usage("r", 10, "2026-09-21T17:00:02Z"),
              turn_boundary("task_complete", 3)]
    detail = analyze(None, log(tmp_path, "multiple.jsonl", events), thread_id="s", turn_ids={"t"})["construction"]
    expected = {"valid": "initial-authoring", "invalid": "unattributed", "unknown": "unknown"}[last]
    assert detail["completion"]["responses"][0]["purpose"] == expected
    assert len({a["activity_id"] for a in detail["completion"]["activities"]}) == (2 if last == "unknown" else 1)
    row = next(r for r in detail["attribution"]["rows"] if r["status"] == "unattributed")
    assert row["elapsed_seconds"] == (3 if last == "invalid" else 1)


def test_cli_markers_and_rollout_boundaries_compare_times_without_mixing_line_numbers(tmp_path):
    marker = activity_event("marker", 0)["payload"]["item"]
    marker["type"] = "agent_message"
    cli = log(tmp_path, "cli.jsonl", [{"type": "thread.started", "thread_id": "s"},
        {"type": "turn.started", "turn_id": "t"}, {"type": "item.completed", "item": marker}])
    receipts = log(tmp_path, "receipts.jsonl", [{"line": 3, "received_at": "2026-09-21T17:00:00Z"}])
    rollout = log(tmp_path, "rollout.jsonl", [usage("before", 10, "2026-09-21T17:00:01Z"),
        {"type": "compacted", "timestamp": "2026-09-21T17:00:02Z", "payload": {"turn_id": "t"}},
        usage("after", 20, "2026-09-21T17:00:03Z")])
    detail = analyze(cli, rollout, thread_id="s", turn_ids={"t"}, receipts_path=receipts,
        lifecycle={"started_at": "2026-09-21T17:00:00Z", "stopped_at": "2026-09-21T17:00:04Z"})["construction"]
    assert [r["purpose"] for r in detail["completion"]["responses"]] == ["initial-authoring", "unattributed"]
    assert [r["elapsed_seconds"] for r in detail["attribution"]["rows"]] == [2, 0, 2]


@pytest.mark.parametrize("reset", ["invalid-marker", "compaction", "new-turn"])
def test_artifact_collector_clears_activity_until_a_fresh_valid_marker(tmp_path, reset):
    from tools.construction_measurement.artifacts import ArtifactCollector

    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    evidence.mkdir()
    facet = root / "model/area/kind/facet.md"
    facet.parent.mkdir(parents=True)
    facet.write_text("# Facet\nBefore\n")
    collector = ArtifactCollector(root, evidence, root / "construction/group")
    collector.capture("initial")
    marker = activity_event("marker", 0, "semantic-correction")["payload"]["item"]
    marker["type"] = "agent_message"
    collector.receive({"type": "item.completed", "item": marker}, 1, "2026-09-21T17:00:01Z", "s", "t", "provider")
    event = {"type": "item.completed", "item": {"id": "reset", "type": "agent_message", "text": "CONSTRUCTION_ACTIVITY {}"}}
    turn = "two" if reset == "new-turn" else "t"
    if reset == "compaction":
        event["item"]["type"] = "context_compaction"
    elif reset == "new-turn":
        event = {"type": "turn.started"}
    collector.receive(event, 2, "2026-09-21T17:00:02Z", "s", turn, "provider")
    assert collector.activity is None
    facet.write_text("# Facet\nChanged without a marker\n")
    collector.capture("item-completed")
    collector.receive({"type": "item.completed", "item": marker}, 3, "2026-09-21T17:00:03Z", "s", turn, "provider")
    facet.write_text("# Facet\nCorrection with a marker\n")
    collector.capture("final")
    observations = [json.loads(line) for line in collector.path.read_text().splitlines()]
    assert observations[-2]["changes"][0]["classification"] == "unknown"
    assert observations[-1]["changes"][0]["classification"] == "semantic-correction"


@pytest.mark.parametrize("workflow,purpose", [
    ("construction", "initial-authoring"), ("reconciliation", "semantic-correction"),
    ("construction", "source-investigation"),
])
def test_compact_workflow_markers_use_offline_analysis_without_invented_usage(tmp_path, workflow, purpose):
    marker = {"activity": "investigation" if purpose == "source-investigation" else "authoring",
              "purpose": purpose, "subject": "compact " + workflow, "reason": "initial"}
    event = item("compact-marker", "AgentMessage", 0, 1,
                 text="CONSTRUCTION_ACTIVITY " + json.dumps(marker))
    report = analyze(None, log(tmp_path, workflow + ".jsonl", [event]), thread_id="s", turn_ids={"t"})
    retained = report["items"]["activity_markers"]
    assert len(retained) == 1 and retained[0]["subject"] == marker["subject"]
    assert retained[0]["purpose"] == purpose
    assert all(not counters for counters in report["usage"]["views"].values())
    assert "invalid-activity-marker" not in {warning["code"] for warning in report["warnings"]}


@pytest.mark.parametrize("damaged", ["intact", "report", "duplicate-reference"])
def test_artifact_collector_follows_only_assigned_references_and_deduplicates_reports(tmp_path, damaged):
    from tests.integration.measurement.report_support import publish_report
    from tools.construction_measurement.artifacts import ArtifactCollector

    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    records = root / "construction/current"
    records.mkdir(parents=True)
    evidence.mkdir()
    report, reference = publish_report(root, {"outcome": "fail", "coverage": "complete", "diagnostics": [
        {"code": "current", "message": "Repair current content.", "severity": "error"}]})
    publish_report(root, {"outcome": "fail", "coverage": "complete", "diagnostics": [
        {"code": "unreferenced", "message": "Historical only.", "severity": "error"}]})
    duplicate = {**reference, "sha256": "0" * 64} if damaged == "duplicate-reference" else reference
    (records / "validation.json").write_text(json.dumps(duplicate))
    (records / "record-validation.json").write_text(json.dumps(reference))
    if damaged == "report":
        report.write_text(report.read_text() + " ")
    collector = ArtifactCollector(root, evidence, records)
    observation = json.loads(collector.path.read_text().splitlines()[0])
    if damaged == "report":
        assert not observation["findings"]
        assert {gap["code"] for gap in observation["gaps"]} == {"validation-snapshot-unavailable"}
    else:
        assert len(observation["findings"]) == 1
        assert [gap["code"] for gap in observation["gaps"]] == (
            ["validation-snapshot-unavailable"] if damaged == "duplicate-reference" else [])
        assert observation["findings"][0]["diagnostic_codes"] == {"current": 1}
        assert observation["findings"][0]["path"] == report.relative_to(root).as_posix()


@pytest.mark.parametrize('launcher', [
    'python -I -m agent_tools', 'ca modeler', 'python -I -m continuous_assurance modeler',
    'cd /x && python -m agent_tools',
    'uv run --locked --group dev python -m agent_tools',
    'uv run --group=dev ca modeler',
    'env FOO=1 python -m agent_tools',
    'CA_PYTHON=/rt/bin/python; "$CA_PYTHON" -I -m agent_tools',
    'python -B -m agent_tools', 'python -IB -m continuous_assurance modeler',
])
def test_read_request_recognizes_installed_and_isolated_cli(launcher):
    import shlex
    from tools.construction_measurement.evidence import read_request
    arguments = "files read --root /model model/source.yaml"
    expected = read_request("python -I -m agent_tools " + arguments)
    assert expected["paths"] == ["model/source.yaml"]
    command = launcher + ' ' + arguments
    assert read_request(command) == expected
    assert read_request('/bin/zsh -lc ' + shlex.quote(command)) == expected


@pytest.mark.parametrize('command', [
    'echo -m agent_tools files read --root /m a.md',
    'echo ca modeler files read --root /m a.md',
    'python -c "print(1)" -m agent_tools files read --root /m a.md',
    'uv run --unsupported python -m agent_tools files read --root /m a.md',
    'unknown && python -m agent_tools files read --root /m a.md',
    'python -m agent_tools files read --root /m a.md; echo done',
    'python -m agent_tools files read --root /m a.md | cat',
])
def test_read_request_rejects_unsupported_launchers_and_multiple_commands(command):
    from tools.construction_measurement.evidence import read_request
    assert read_request(command) is None
