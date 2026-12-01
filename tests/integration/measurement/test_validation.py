"""Integration coverage of validation-error accounting and repair attribution.

Artifact capture operates in temporary directories. A test-only helper writes
historical report bytes to exercise counting, incomplete evidence and marker
contracts after retirement of that report producer. No case invokes a modeler
or replaces the corpus validators' own tests.
"""

from collections import Counter
import json
from pathlib import Path

import pytest

from tests.integration.measurement.report_support import publish_report
from tools.construction_measurement.analysis import analyze
from tools.construction_measurement.artifacts import ArtifactCollector
from tools.construction_measurement.investigation import render_report
from tools.construction_measurement.records import MeasurementError, analysis_summary, validate


pytestmark = pytest.mark.checkpoint_baseline


FACET = "model/state-management/state-elements/buffer.md"
OTHER = "model/state-management/state-elements/queue.md"


def diagnostic(code="corpus.field-required", path=FACET, **fields):
    return {"code": code, "severity": "error", "owner": "corpus", "message": "Required field missing",
            "location": {"repository": "repo:example", "path": path}, "pointer": "/content/definition", **fields}


def result(*diagnostics, files=(FACET,), blocked=()):
    report = {"outcome": "fail" if diagnostics else "incomplete" if blocked else "pass",
        "coverage": "partial" if blocked else "complete", "diagnostics": list(diagnostics),
        "scope": {"files": [{"repository": "repo:example", "path": path} for path in files]},
        "phases": ["source", "compilation", "graph"],
        "execution": {"source": {"completed": ["source-structure"], "blocked": list(blocked)}}}
    return report


def record_result(*locations):
    return {"operation": "construction.records.validate", "outcome": "fail", "coverage": "complete",
            "diagnostics": [{"code": "handoff-missing", "severity": "error", "detail": "Missing record",
                             "location": location} for location in locations]}


def marker_event(n, value):
    return {"type": "event_msg", "timestamp": f"2026-10-21T12:00:0{n}Z", "payload": {"type": "item_completed",
        "thread_id": "s", "turn_id": "t", "item": {"id": str(n), "type": "AgentMessage",
            "text": "CONSTRUCTION_ACTIVITY " + json.dumps(value)}}}


@pytest.fixture
def capture(tmp_path):
    root, evidence = tmp_path / "candidate", tmp_path / "evidence"
    records = root / "construction/state-and-subsystem"
    records.mkdir(parents=True)
    evidence.mkdir()
    collector = ArtifactCollector(root, evidence, records)
    collector.thread_id, collector.turn_id, collector.turn_identity = "s", "t", "provider"
    for path in (FACET, OTHER):
        facet = root / path
        facet.parent.mkdir(parents=True, exist_ok=True)
        facet.write_text("# Buffer\n\n## Definition\n\nDraft.\n")
    collector.capture("authored", timestamp="2026-10-21T12:00:00Z")
    return collector


def publish(collector, report, stamp="2026-10-21T12:00:01Z"):
    path, reference = publish_report(collector.candidate, report)
    name = "record-validation.json" if report.get("operation") else "validation.json"
    (collector.records / name).write_text(json.dumps(reference))
    collector.capture("item-completed", timestamp=stamp)
    return path


def analysis(collector, rollout=None):
    return analyze(None, rollout, artifacts_path=collector.path, thread_id="s", turn_ids={"t"})


@pytest.mark.parametrize("bindings,accepted", [
    ({"input_token": "a" * 64, "corpus_id": "corpus:example"}, True),
    ({"corpus_id": "corpus:example"}, False),
    ({"input_token": "a" * 64}, False),
    ({"input_token": "invalid", "corpus_id": "corpus:example"}, False),
    ({"input_token": "a" * 64, "corpus_id": ""}, False),
])
def test_archived_model_reference_preserves_complete_comparison_bindings(capture, bindings, accepted):
    path, reference = publish_report(capture.candidate, result(diagnostic()))
    (capture.records / "validation.json").write_text(json.dumps({**reference, **bindings}))
    capture.capture("model-validation")
    observation = json.loads(capture.path.read_text().splitlines()[-1])
    if accepted:
        finding, = observation["findings"]
        assert finding["path"] == path.relative_to(capture.candidate).as_posix()
        assert finding["immutable"] and finding["diagnostic_codes"] == {"corpus.field-required": 1}
        assert observation["gaps"] == []
    else:
        assert observation["findings"] == []
        assert {gap["code"] for gap in observation["gaps"]} == {"validation-snapshot-unavailable"}


def test_failed_repeated_and_repaired_reports_are_distinct_from_rereads(capture):
    first = publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    capture.capture("diagnostic-page")
    second = publish(capture, result(diagnostic(message="Still missing", location={
        "repository": "repo:example", "path": FACET, "span": {"start": {"line": 25}}}), files=(FACET, OTHER)))
    capture.activity = {"activity": "validation-repair", "purpose": "representation-repair", "subject": "buffer fields",
        "reason": "repair", "batch": "fix-1", "repair_origin": "validation", "validation_report": str(second)}
    (capture.candidate / FACET).write_text("# Buffer\n\n## Definition\n\nCorrected.\n")
    capture.capture("repair")
    third = publish(capture, result(files=(FACET, OTHER)))
    capture.capture("reused")
    full = analysis(capture)
    detail = full["construction"]["validation"]
    summary = detail["summary"]
    assert summary["observed_attempts"] == 3
    assert summary["failed_attempts"] == 2 and summary["rechecks_after_failure"] == 2
    assert summary["errors_by_code"] == {"corpus.field-required": 2}
    assert summary["error_occurrences"] == {"first-observed": 1, "repeated": 1}
    assert summary["first_validation"] == {"failed_facets": 1, "passed_facets": 1, "unknown_facets": 0,
        "evaluated_facets": 2, "failure_rate": .5}
    assert [a["previous_report"] for a in detail["attempts"]] == [None,
        first.relative_to(capture.candidate).as_posix(), second.relative_to(capture.candidate).as_posix()]
    assert detail["attempts"][-1]["report"] == third.relative_to(capture.candidate).as_posix()
    repair, = detail["repairs"]
    assert repair["report_available"] and repair["affected_facets"] == [FACET]
    assert repair["diagnostic_codes"] == ["corpus.field-required"]
    assert summary["repair_batches"] == 1
    assert analysis_summary(full)["construction"]["validation"] == summary
    rendered = render_report(full)
    assert "Validation errors and repair effort" in rendered and "profile-conformance" in rendered
    assert "Corrected." not in rendered


@pytest.mark.parametrize("fault", ["blocked", "unclassified", "tooling", "unlocated"])
def test_unknown_first_checks_never_become_passes_from_a_later_success(capture, fault):
    diagnostics = {"unclassified": [diagnostic("area.new-check")],
        "tooling": [diagnostic("corpus.policy-evaluation-failed")],
        "unlocated": [{k: v for k, v in diagnostic().items() if k != "location"}], "blocked": []}[fault]
    publish(capture, result(*diagnostics, files=(FACET, OTHER), blocked=["source-declarations"] if fault == "blocked" else []))
    publish(capture, result(files=(FACET, OTHER)))
    detail = analysis(capture)["construction"]["validation"]
    assert detail["summary"]["first_validation"]["unknown_facets"] == (1 if fault == "unclassified" else 2)
    assert detail["summary"]["first_validation"]["failure_rate"] == (0 if fault == "unclassified" else None)


@pytest.mark.parametrize("code", [
    "corpus.input-limit-exceeded", "corpus.validation-size-exceeded", "corpus.validation-depth-exceeded",
])
def test_capacity_failures_leave_first_representation_results_unknown(capture, code):
    # Capacity prevents a conclusive check, even for another Facet without a
    # local diagnostic. A later success cannot recover the first-check result.
    publish(capture, result(diagnostic(code, message="Input exceeds supported capacity"), files=(FACET, OTHER)))
    publish(capture, result(files=(FACET, OTHER)))
    full = analysis(capture)
    detail = full["construction"]["validation"]
    summary = detail["summary"]
    assert summary["errors_by_category"] == {"tooling-contract": 1}
    assert summary["errors_by_code"] == {code: 1}
    assert summary["failed_attempts"] == 1 and summary["rechecks_after_failure"] == 1
    assert summary["first_validation"] == {"failed_facets": 0, "passed_facets": 0,
        "unknown_facets": 2, "evaluated_facets": 0, "failure_rate": None}
    assert {row["path"]: row["result"] for row in detail["first_validation"]} == {
        FACET: "unknown", OTHER: "unknown"}
    assert "validation-diagnostic-unclassified" not in {gap["code"] for gap in full["construction"]["gaps"]}


def test_mixed_errors_only_exclude_the_facet_with_an_unclassified_error(capture):
    third = "model/state-management/state-elements/clean.md"
    (capture.candidate / third).write_text("# Clean\n")
    capture.capture("third-facet")
    publish(capture, result(diagnostic("corpus.aspect-required"), diagnostic("area.new-check", path=OTHER),
                            files=(FACET, OTHER, third)))
    detail = analysis(capture)["construction"]["validation"]
    assert detail["summary"]["first_validation"] == {"failed_facets": 1, "passed_facets": 1, "unknown_facets": 1,
        "evaluated_facets": 2, "failure_rate": .5}
    assert {row["path"]: row["result"] for row in detail["first_validation"]} == {
        FACET: "fail", OTHER: "unknown", third: "pass"}


def test_located_representation_error_is_conclusive_when_other_checks_are_blocked(capture):
    publish(capture, result(diagnostic("corpus.relationship-table-invalid"), files=(FACET, OTHER), blocked=["source-declarations"]))
    detail = analysis(capture)["construction"]["validation"]
    assert detail["summary"]["first_validation"] == {"failed_facets": 1, "passed_facets": 0, "unknown_facets": 1,
        "evaluated_facets": 1, "failure_rate": 1}


def test_records_warnings_and_semantic_findings_do_not_inflate_representation_failures(capture):
    publish(capture, result(diagnostic("corpus.reference-unresolved"),
        diagnostic("corpus.field-required", severity="warning"), files=(FACET, OTHER)))
    publish(capture, record_result("construction/state-and-subsystem/handoff.md"))
    detail = analysis(capture)["construction"]["validation"]
    assert detail["summary"]["first_validation"]["failed_facets"] == 0
    assert detail["summary"]["errors_by_category"] == {"semantic-reference-evidence": 1, "unknown": 1}
    assert detail["summary"]["record_attempts"] == 1 and detail["summary"]["model_attempts"] == 1


def test_record_locations_preserve_subjects_and_pointers_without_affecting_model_checks(capture):
    handoff = "construction/state-and-subsystem/handoff.md"
    report = record_result(handoff, handoff + " (source:main)", handoff + "#/outcome")
    publish(capture, report)
    path = publish(capture, report)
    capture.activity = {"activity": "validation-repair", "purpose": "semantic-correction", "subject": "handoff",
        "reason": "repair", "batch": "records", "repair_origin": "validation", "validation_report": str(path)}
    capture.capture("records-repair")
    publish(capture, result(files=(FACET, OTHER)))
    full = analysis(capture)
    detail = full["construction"]["validation"]
    assert detail["summary"]["record_attempts"] == 2
    assert detail["summary"]["errors_by_code"] == {"handoff-missing": 6}
    assert detail["summary"]["error_occurrences"] == {"first-observed": 3, "repeated": 3}
    assert detail["summary"]["first_validation"]["passed_facets"] == 2
    assert [(d["path"], d["subject"], d["pointer"]) for d in detail["attempts"][0]["diagnostics"]] == [
        (handoff, None, None), (handoff, "source:main", None), (handoff, None, "/outcome")]
    assert detail["repairs"][0]["report_available"]
    assert "validation-report-unavailable" not in {g["code"] for g in full["construction"]["gaps"]}




def test_baseline_reports_and_unchanged_facets_do_not_enter_first_check_denominator(capture):
    path, reference = publish_report(capture.candidate, result(diagnostic(), files=(FACET, OTHER)))
    (capture.records / "validation.json").write_text(json.dumps(reference))
    evidence = capture.directory / "next-run"
    evidence.mkdir()
    resumed = ArtifactCollector(capture.candidate, evidence, capture.records)
    resumed.thread_id, resumed.turn_id, resumed.turn_identity = "s", "t", "provider"
    resumed.capture("reused")
    (capture.candidate / FACET).write_text("# Changed\n")
    resumed.capture("modified")
    publish(resumed, result(files=(FACET, OTHER)))
    detail = analysis(resumed)["construction"]["validation"]
    assert detail["summary"]["observed_attempts"] == 1
    assert detail["first_validation"] == [{"path": FACET, "report": detail["attempts"][0]["report"], "result": "pass"}]
    assert path.relative_to(capture.candidate).as_posix() not in [a["report"] for a in detail["attempts"]]


@pytest.mark.parametrize("fault", ["missing", "changed", "outside", "invalid", "mutable"])
def test_unusable_reports_remain_measurement_gaps(capture, fault):
    publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    observations = [json.loads(line) for line in capture.path.read_text().splitlines()]
    finding = observations[-1]["findings"][0]
    if fault == "missing":
        Path(finding["payload"]).unlink()
    elif fault == "changed":
        Path(finding["payload"]).write_text("{}")
    elif fault == "outside":
        finding["payload"] = str(capture.candidate / "model/corpus-context.yaml")
    elif fault == "invalid":
        from tools.construction_measurement.evidence import fingerprint
        Path(finding["payload"]).write_text("[]")
        finding["sha256"] = fingerprint(b"[]")
    else:
        finding["immutable"] = False
    capture.path.write_text("".join(json.dumps(o) + "\n" for o in observations))
    full = analysis(capture)
    assert full["construction"]["validation"]["summary"]["observed_attempts"] is None
    assert full["construction"]["validation"]["summary"]["first_validation"]["unknown_facets"] == 2
    expected = "validation-attempt-identity-unavailable" if fault == "mutable" else "validation-report-unavailable"
    assert expected in {g["code"] for g in full["construction"]["gaps"]}


@pytest.mark.contract
def test_repair_origin_and_report_are_a_conditional_contract():
    marker = {"activity": "validation-repair", "purpose": "representation-repair", "subject": "buffer",
        "reason": "repair", "batch": "b", "repair_origin": "validation", "validation_report": "validation/id/report.json"}
    validate(marker, "activity")
    validate({**marker, "validation_report": "a" * 1024}, "activity")
    for change in ({"purpose": "initial-authoring"}, {"repair_origin": "self-review"},
                   {"validation_report": ""}, {"validation_report": "a" * 1025}):
        with pytest.raises(MeasurementError, match="invalid-record"):
            validate({**marker, **change}, "activity")
    del marker["validation_report"]
    with pytest.raises(MeasurementError, match="invalid-record"):
        validate(marker, "activity")
    marker["repair_origin"] = "self-review"
    validate(marker, "activity")
    del marker["repair_origin"]  # Retained older markers have unknown attribution.
    validate(marker, "activity")


def test_missing_earlier_report_cannot_turn_a_later_success_into_a_first_pass(capture):
    publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    observations = [json.loads(line) for line in capture.path.read_text().splitlines()]
    Path(observations[-1]["findings"][0]["payload"]).unlink()
    publish(capture, result(files=(FACET, OTHER)))
    detail = analysis(capture)["construction"]["validation"]
    assert detail["summary"]["first_validation"]["unknown_facets"] == 2
    assert detail["summary"]["first_validation"]["passed_facets"] == 0


def test_failed_report_capture_cannot_turn_a_later_success_into_a_first_pass(capture):
    (capture.records / "validation.json").write_text("invalid JSON")
    capture.capture("failed-capture")
    publish(capture, result(files=(FACET, OTHER)))
    full = analysis(capture)
    assert full["construction"]["validation"]["summary"]["first_validation"]["unknown_facets"] == 2
    assert "validation-snapshot-unavailable" in {g["code"] for g in full["construction"]["gaps"]}


@pytest.mark.parametrize("reference", ["validation.json", "record-validation.json", "custom-validation.json"])
def test_persistent_failed_reference_does_not_hide_later_authored_facets(capture, reference):
    (capture.records / reference).write_text("")
    capture.capture("failed-validation")
    later = "model/state-management/state-elements/later.md"
    (capture.candidate / later).write_text("# Later\n")
    capture.capture("authored-later")
    capture.capture("still-empty")
    publish(capture, result(files=(FACET, OTHER, later)))
    detail = analysis(capture)["construction"]["validation"]
    expected = "unknown" if reference == "validation.json" else "pass"
    assert {r["path"]: r["result"] for r in detail["first_validation"]} == {
        FACET: expected, OTHER: expected, later: "pass"}


def test_a_new_failed_capture_after_recovery_still_hides_a_first_check(capture):
    (capture.records / "validation.json").write_text("")
    capture.capture("first-failure")
    publish(capture, result(files=(FACET, OTHER)))
    later = "model/state-management/state-elements/later.md"
    (capture.candidate / later).write_text("# Later\n")
    (capture.records / "validation.json").write_text("")
    capture.capture("second-failure")
    publish(capture, result(files=(FACET, OTHER, later)))
    assert analysis(capture)["construction"]["validation"]["summary"]["first_validation"]["unknown_facets"] == 3


def test_nonfacet_markdown_is_excluded_from_checks_and_repair_paths(capture):
    metadata = "model/state-management/perspective.md"
    capture.activity = {"activity": "validation-repair", "purpose": "representation-repair", "subject": "layout",
        "reason": "repair", "batch": "layout", "repair_origin": "self-review"}
    (capture.candidate / metadata).write_text("# Perspective\n")
    (capture.candidate / FACET).write_text("# Repaired\n")
    capture.capture("metadata-and-facet")
    publish(capture, result(files=(FACET, OTHER, metadata)))
    detail = analysis(capture)["construction"]["validation"]
    assert {r["path"] for r in detail["first_validation"]} == {FACET, OTHER}
    assert detail["repairs"][0]["affected_facets"] == [FACET]


@pytest.mark.parametrize("lifecycle", ["deleted", "renamed", "recreated", "checked-before-delete"])
def test_deleted_pending_paths_leave_the_denominator_but_checked_results_survive(capture, lifecycle):
    if lifecycle == "checked-before-delete":
        publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    (capture.candidate / FACET).unlink()
    capture.capture("deleted")
    files = [OTHER]
    if lifecycle in ("renamed", "recreated"):
        path = FACET if lifecycle == "recreated" else "model/state-management/state-elements/renamed.md"
        (capture.candidate / path).write_text("# Recreated\n")
        capture.capture(lifecycle)
        files.append(path)
    publish(capture, result(files=files))
    full = analysis(capture)
    detail = full["construction"]["validation"]
    expected = {p: "pass" for p in files}
    if lifecycle == "checked-before-delete":
        expected[FACET] = "fail"
    assert {r["path"]: r["result"] for r in detail["first_validation"]} == expected
    assert "first-validation-unavailable" not in {g["code"] for g in full["construction"]["gaps"]}


def test_reports_from_excluded_turns_only_supply_reuse_evidence(capture):
    capture.turn_id = "earlier"
    old = publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    capture.turn_id = "t"
    capture.capture("reused-from-excluded-turn")
    new = publish(capture, result(files=(FACET, OTHER)))
    capture.turn_id = "later"
    capture.capture("excluded-reread")
    full = analysis(capture)
    detail = full["construction"]["validation"]
    assert [a["report"] for a in detail["attempts"]] == [new.relative_to(capture.candidate).as_posix()]
    assert old != new
    assert detail["summary"]["errors_by_code"] == {}
    assert detail["summary"]["first_validation"]["passed_facets"] == 2
    assert detail["summary"]["rechecks_after_failure"] == 0


@pytest.mark.parametrize("archive", ["canonical", "mutable", "noncanonical"])
def test_older_audits_infer_immutable_identity_only_for_canonical_archives(capture, archive):
    publish(capture, result(files=(FACET, OTHER)))
    observations = [json.loads(line) for line in capture.path.read_text().splitlines()]
    finding = observations[-1]["findings"][0]
    for field in ("immutable", "absolute_path", "reference_path"):
        finding.pop(field)
    if archive == "mutable":
        finding["path"] = "construction/state-and-subsystem/validation.json"
    elif archive == "noncanonical":
        finding["path"] = "validation/not-an-attempt-id/report.json"
    capture.path.write_text("".join(json.dumps(o) + "\n" for o in observations))
    detail = analysis(capture)["construction"]["validation"]
    assert detail["summary"]["observed_attempts"] == (1 if archive == "canonical" else None)
    assert detail["summary"]["first_validation"]["passed_facets"] == (2 if archive == "canonical" else 0)


def test_conflicting_immutable_identity_cannot_establish_an_attempt(capture):
    from tools.construction_measurement.evidence import fingerprint

    publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    capture.capture("conflicting-copy")
    observations = [json.loads(line) for line in capture.path.read_text().splitlines()]
    finding = observations[-1]["findings"][0]
    raw = json.dumps(result(files=(FACET, OTHER))).encode()
    retained = capture.directory / "artifact-versions" / fingerprint(raw)
    retained.write_bytes(raw)
    finding.update(payload=str(retained), sha256=fingerprint(raw))
    capture.path.write_text("".join(json.dumps(o) + "\n" for o in observations))
    full = analysis(capture)
    assert full["construction"]["validation"]["summary"]["observed_attempts"] is None
    assert full["construction"]["validation"]["summary"]["first_validation"]["unknown_facets"] == 2
    assert "validation-report-identity-conflict" in {g["code"] for g in full["construction"]["gaps"]}


@pytest.mark.parametrize("field,value", [("scope", None), ("execution", {"source": {"completed": None}}), ("phases", None)])
def test_unusable_check_metadata_is_unknown_without_stopping_other_measurements(capture, field, value):
    report = result(files=(FACET, OTHER))
    report[field] = value
    publish(capture, report)
    summary = analysis(capture)["construction"]["validation"]["summary"]
    assert summary["observed_attempts"] == 1
    assert summary["first_validation"]["unknown_facets"] == 2


@pytest.mark.parametrize("bad_diagnostic", [
    {"code": "invalid", "severity": "error"},
    {**diagnostic(), "location": "model/invalid.md"},
    {**diagnostic(), "subject": []},
    {**diagnostic(), "location": {"path": []}},
])
def test_retained_reports_require_the_shared_envelope_and_usable_diagnostic_fields(capture, bad_diagnostic):
    from tools.construction_measurement.evidence import fingerprint

    publish(capture, result(diagnostic(), files=(FACET, OTHER)))
    observations = [json.loads(line) for line in capture.path.read_text().splitlines()]
    finding = observations[-1]["findings"][0]
    raw = json.dumps(result(bad_diagnostic)).encode()
    Path(finding["payload"]).write_bytes(raw)
    finding["sha256"] = fingerprint(raw)
    capture.path.write_text("".join(json.dumps(o) + "\n" for o in observations))
    full = analysis(capture)
    assert full["construction"]["validation"]["summary"]["observed_attempts"] is None
    assert "validation-report-unavailable" in {g["code"] for g in full["construction"]["gaps"]}


@pytest.mark.parametrize("with_rollout", [False, True])
@pytest.mark.parametrize("with_batch", [False, True])
def test_repeated_collector_markers_join_each_repair_once(capture, with_rollout, with_batch):
    events = []
    for start, path in ((2, FACET), (5, OTHER)):
        marker = {"activity": "validation-repair", "purpose": "representation-repair", "subject": path,
                  "reason": "repair", "repair_origin": "self-review"}
        if with_batch:
            marker["batch"] = f"fix-{start}"
        events.append(marker_event(start, marker))
        capture.activity = marker
        (capture.candidate / path).write_text(f"# Repaired at {start}\n")
        for n in (start + 1, start + 2):
            capture.capture("repair-command", timestamp=f"2026-10-21T12:00:0{n}Z")
        events.append({"type": "token_usage_record", "timestamp": f"2026-10-21T12:00:0{start + 1}Z",
            "payload": {"thread_id": "s", "turn_id": "t", "response_id": f"r{start}",
                        "usage": {"input_tokens": start * 10, "output_tokens": start}}})
    events.append(marker_event(8, {"activity": "finalization", "purpose": "finalization", "subject": "handoff",
                                   "reason": "continuation"}))
    rollout = capture.directory / "rollout.jsonl"
    rollout.write_text("".join(json.dumps(e) + "\n" for e in events))
    full = analysis(capture, rollout if with_rollout else None)
    detail = full["construction"]["validation"]
    assert detail["summary"]["repairs_by_origin"] == {"self-review": 2}
    assert [r["affected_facets"] for r in detail["repairs"]] == [[FACET], [OTHER]]
    assert [r["usage"]["input_tokens"] for r in detail["repairs"]] == ([20, 50] if with_rollout else [None, None])
    assert [r["self_reported_span_seconds"] for r in detail["repairs"]] == ([3, 3] if with_rollout else [None, None])
    assert sum(g["code"] == "repair-attribution-incomplete" for g in full["construction"]["gaps"]) == (0 if with_batch else 2)


def test_repair_markers_join_provider_usage_and_survive_context_restoration(capture):
    path = publish(capture, result(diagnostic()))
    marker = {"activity": "validation-repair", "purpose": "representation-repair", "subject": "buffer fields",
        "reason": "repair", "batch": "fix-1", "repair_origin": "validation", "validation_report": str(path)}
    usage = {"type": "token_usage_record", "timestamp": "2026-10-21T12:00:03Z", "payload": {
        "thread_id": "s", "turn_id": "t", "response_id": "r", "usage": {"input_tokens": 30, "output_tokens": 5}}}
    done = {"activity": "finalization", "purpose": "finalization", "subject": "handoff", "reason": "continuation"}
    rollout = capture.directory / "rollout.jsonl"
    rollout.write_text("".join(json.dumps(e) + "\n" for e in [marker_event(2, marker), usage,
        marker_event(4, {**marker, "reason": "context-restoration"}), marker_event(6, done)]))
    capture.activity = marker
    capture.capture("repair", timestamp="2026-10-21T12:00:03Z")
    capture.activity = {**marker, "reason": "context-restoration"}
    capture.capture("repair-restored", timestamp="2026-10-21T12:00:05Z")
    repair, = analysis(capture, rollout)["construction"]["validation"]["repairs"]
    assert repair["usage"]["input_tokens"] == 30 and repair["usage"]["output_tokens"] == 5
    assert repair["self_reported_span_seconds"] == 4
    assert len(repair["activity_ids"]) == 2


def test_self_review_and_missing_report_links_are_not_inferred_from_nearby_failures(capture):
    publish(capture, result(diagnostic()))
    marker = {"activity": "validation-repair", "purpose": "representation-repair", "subject": "buffer",
        "reason": "repair", "batch": "self-1", "repair_origin": "self-review"}
    capture.activity = marker
    capture.capture("self-review")
    capture.activity = {**marker, "batch": "missing-1", "repair_origin": "validation",
        "validation_report": "/never/read/this.json"}
    capture.capture("missing-report")
    full = analysis(capture)
    repairs = full["construction"]["validation"]["repairs"]
    assert [r["origin"] for r in repairs] == ["self-review", "validation"]
    assert all(not r["report_available"] and not r["diagnostic_codes"] for r in repairs)
    assert "repair-report-unavailable" in {g["code"] for g in full["construction"]["gaps"]}
