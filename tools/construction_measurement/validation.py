"""Measure retained validation reports and explicitly attributed repair batches.

This offline reader never opens the candidate or follows a marker's report path.
Report identities count observed executions; diagnostic keys describe recurrence,
not inferred root causes. Unknown checks and missing captures stay visible.
"""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path, PurePosixPath
import re

from agent_tools.paths import open_member
from continuous_assurance.repository_files import bounded_file_read
from agent_tools.validation_reports import check_report

from .completion import usage_totals
from .evidence import fingerprint


# Classify named diagnostics, never a validation phase or a code prefix. Area
# policy diagnostics and newly introduced codes remain unknown until reviewed.
DIAGNOSTIC_CATEGORIES = {
    **dict.fromkeys((
        "corpus.markdown-unusable", "corpus.document-structure-invalid",
        "corpus.content-unassigned", "corpus.declaration-duplicate",
        "corpus.facet-path-invalid", "corpus.section-structure-invalid",
        "corpus.facet-file-invalid",
        "corpus.relationship-key-invalid", "corpus.relationship-table-invalid",
        "corpus.structural-field-invalid", "corpus.conditions-unsupported",
    ), "markdown-convention"),
    **dict.fromkeys((
        "corpus.field-duplicate", "corpus.field-required", "corpus.field-unknown",
        "corpus.field-type-unsupported", "corpus.field-value-invalid", "corpus.aspect-required",
    ), "profile-conformance"),
    **dict.fromkeys((
        "corpus.evidence-required", "corpus.evidence-invalid",
        "corpus.reference-unresolved", "corpus.reference-invalid",
        "corpus.reference-kind-invalid", "corpus.reference-dependency-invalid",
        "corpus.kind-unregistered", "corpus.predicate-unregistered",
        "corpus.facet-owner-invalid", "corpus.identity-scope-invalid",
        "corpus.kind-scope-invalid", "corpus.node-identity-duplicate",
        "corpus.node-declaration-duplicate", "corpus.claim-identity-duplicate",
        "corpus.relationship-endpoint-invalid", "corpus.relationship-scope-invalid",
        "corpus.context-invalid", "corpus.graph-kind-unregistered",
        "corpus.graph-identity-conflict", "corpus.graph-reference-unresolved",
        "corpus.relationship-cycle", "corpus.dependency-direction-invalid",
        "corpus.dependency-version-invalid",
    ), "semantic-reference-evidence"),
    **dict.fromkeys((
        "corpus.policy-evaluation-failed", "corpus.policy-result-invalid",
        "corpus.policy-binding-invalid", "corpus.policy-selection-invalid",
        "corpus.source-unavailable", "corpus.source-changed", "corpus.input-limit-exceeded",
        "corpus.source-revision-invalid", "corpus.source-dirty",
        "corpus.source-index-flags", "corpus.source-line-endings", "corpus.source-transformation",
        "corpus.repository-unavailable", "corpus.revision-unavailable",
        "corpus.modeler-unavailable", "corpus.modeler-invalid", "corpus.modeler-mismatch",
        "corpus.model-definition-invalid", "corpus.profile-definition-invalid",
        "corpus.model-structure-invalid", "corpus.profile-structure-invalid",
        "corpus.template-structure-invalid", "corpus.compilation-input-invalid",
        "corpus.source-facts-invalid", "corpus.integrity-input-invalid",
        "corpus.snapshot-input-invalid", "corpus.registry-input-invalid",
        "corpus.registry-definition-invalid", "corpus.input-path-invalid",
        "corpus.input-selection-invalid", "corpus.modeler-selection-invalid",
        "corpus.area-selection-invalid", "corpus.schema-invalid", "corpus.non-json-value",
        "corpus.manifest-unreadable", "corpus.validation-depth-exceeded", "corpus.validation-size-exceeded",
        "corpus.member-duplicate", "corpus.member-outside-package",
        "corpus.member-unreadable", "corpus.member-unlisted", "corpus.dependency-invalid",
        "corpus.value-set-input-invalid", "corpus.value-set-definition-invalid",
        "corpus.graph-location-invalid", "corpus.graph-registry-invalid",
        "corpus.graph-release-invalid", "corpus.area-dependency-cycle",
        "corpus.dependency-prerequisite-invalid",
    ), "tooling-contract"),
}
REPRESENTATION = {"markdown-convention", "profile-conformance"}
REPAIR_PURPOSES = {"representation-repair", "semantic-correction"}


def _read_report(finding, evidence, gaps):
    """Read only a digest-verified payload already retained beside the audit."""
    try:
        stored = Path(finding["payload"])
        with open_member(evidence.parent.resolve(strict=True), stored) as stream:
            raw = bounded_file_read(stream)
        if fingerprint(raw) != finding["sha256"]:
            raise ValueError("Report payload does not match its recorded digest")
        report = json.loads(raw)
        envelope = report
        if (isinstance(report, dict) and report.get("operation") == "construction.records.validate"
                and isinstance(report.get("diagnostics"), list)):
            # Archived record diagnostics predate the current message field.
            # Normalize only the envelope check; retain the original audit bytes.
            envelope = {**report, "diagnostics": [
                {**item, "message": item.get("message", item.get("detail"))}
                if isinstance(item, dict) else item for item in report["diagnostics"]]}
        check_report(envelope, stored)
        for diagnostic in report["diagnostics"]:
            location = diagnostic.get("location", {})
            if not (isinstance(location, dict) or
                    report.get("operation") == "construction.records.validate" and isinstance(location, str)):
                raise ValueError("Invalid diagnostic location")
            for name in ("owner", "subject", "pointer"):
                if diagnostic.get(name) is not None and not isinstance(diagnostic[name], str):
                    raise ValueError(f"Invalid diagnostic {name}")
            for name in ("path", "repository"):
                if isinstance(location, dict) and location.get(name) is not None and not isinstance(location[name], str):
                    raise ValueError(f"Invalid diagnostic location {name}")
        return report
    except (KeyError, OSError, ValueError, TypeError) as error:
        gaps.append({"code": "validation-report-unavailable", "report": finding.get("path"), "detail": str(error)})
        return None


def _facet(path):
    parts = PurePosixPath(path).parts if isinstance(path, str) else ()
    return len(parts) == 4 and parts[0] == "model" and path.endswith(".md") and ".." not in parts


def _unknown_first(changed, first, report):
    for path in sorted(changed - first.keys()):
        first[path] = {"path": path, "report": report, "result": "unknown"}


def _diagnostics(report, seen):
    rows, unique, keys = [], set(), set()
    for diagnostic in report["diagnostics"]:
        encoded = json.dumps(diagnostic, sort_keys=True)
        if encoded in unique:
            continue
        unique.add(encoded)
        location = diagnostic.get("location", {})
        subject, pointer = diagnostic.get("subject"), diagnostic.get("pointer")
        if isinstance(location, str):
            # Record diagnostics encode the locator in one string. Preserve
            # its subject and pointer so recurrence does not merge distinct fields.
            path = location
            if " (" in path and path.endswith(")"):
                path, subject = path.split(" (", 1)
                subject = subject[:-1]
            if "#/" in path:
                path, pointer = path.split("#/", 1)
                pointer = "/" + pointer
            location = {"path": path}
        row = {"code": diagnostic["code"], "severity": diagnostic["severity"],
               "category": DIAGNOSTIC_CATEGORIES.get(diagnostic["code"], "unknown"),
               "repository": location.get("repository"), "path": location.get("path"),
               "owner": diagnostic.get("owner"), "subject": subject,
               "pointer": pointer, "occurrence": "unknown"}
        # Source spans and message wording can change during repair. The key is
        # deliberately a reported diagnostic group, not one logical defect.
        if row["path"] or row["subject"] or row["pointer"]:
            key = tuple(row[k] for k in ("code", "severity", "owner", "repository", "path", "subject", "pointer"))
            row["occurrence"] = "repeated" if key in seen else "first-observed"
            keys.add(key)
        rows.append(row)
    seen.update(keys)
    return rows


def _first_results(report, rows, changed, first, report_path, gaps):
    scope = report.get("scope", {})
    files = scope.get("files") if isinstance(scope, dict) else None
    if not isinstance(files, list) or any(not isinstance(f, dict) or not isinstance(f.get("path"), str) for f in files):
        gaps.append({"code": "validation-scope-unavailable", "report": report_path})
        _unknown_first(changed, first, report_path)
        return
    execution = report.get("execution")
    source = execution.get("source", {}) if isinstance(execution, dict) else {}
    if not isinstance(source, dict):
        source = {}
    phases, completed = report.get("phases"), source.get("completed")
    checked = (isinstance(phases, list) and "source" in phases and isinstance(completed, list) and "source-structure" in completed
               and source.get("blocked") == [])
    errors = [row for row in rows if row["severity"] == "error"]
    for path in sorted({f["path"] for f in files} & changed - first.keys()):
        local = [row for row in errors if row["path"] == path]
        if any(row["category"] in REPRESENTATION for row in local):
            result = "fail"
        elif checked and not any(row["category"] == "tooling-contract" or
                                 row["category"] == "unknown" and (not row["path"] or row["path"] == path) or
                                 row["category"] in REPRESENTATION and not row["path"] for row in errors):
            result = "pass"
        else:
            result = "unknown"
        first[path] = {"path": path, "report": report_path, "result": result}


def _repairs(detail, reports):
    work, history, gaps = detail["completion"], detail["artifacts"], detail["gaps"]
    groups, activity_groups = {}, {}
    activities = {a["activity_id"]: a for a in work["activities"]}
    spans, responses = defaultdict(list), defaultdict(list)

    def group(marker, identity):
        batch = marker.get("batch")
        origin, reference = marker.get("repair_origin", "unknown"), marker.get("validation_report")
        key = (("batch", batch) if batch else identity, marker["purpose"], origin, reference)
        if key not in groups:
            groups[key] = {"batch": batch, "purpose": marker["purpose"], "origin": origin,
                "validation_report": reference, "report_available": reference in reports,
                "diagnostic_codes": sorted({d["code"] for d in reports.get(reference, {}).get("diagnostics", [])}),
                "activity_ids": [], "affected_facets": set()}
        return key

    for activity in work["activities"]:
        if activity["purpose"] in REPAIR_PURPOSES:
            identity = activity["activity_id"]
            key = group(activity, ("activity", identity))
            activity_groups[identity] = key
            groups[key]["activity_ids"].append(identity)
            spans[key].append(activity["self_reported_span_seconds"])
    for observation in history["observations"]:
        marker = observation["activity"] or {}
        if marker.get("purpose") not in REPAIR_PURPOSES:
            continue
        activity = activities.get(observation.get("activity_id"))
        if activity and all(activity.get(k) == v for k, v in marker.items()):
            identity = ("activity", activity["activity_id"])
        else:
            # With no rollout identity, identical retained markers in one turn
            # supply one attribution group, not one repair per receipt snapshot.
            identity = ("marker", observation["turn_id"], fingerprint(json.dumps(marker, sort_keys=True)))
        key = group(marker, identity)
        groups[key]["affected_facets"].update(c["path"] for c in observation["changes"] if _facet(c["path"]))
    for response in work["responses"]:
        key = activity_groups.get(response["activity_id"])
        if key is not None and response["purpose"] != "compaction":
            responses[key].append(response)
    for key, row in groups.items():
        if row["origin"] == "validation" and not row["report_available"]:
            gaps.append({"code": "repair-report-unavailable", "report": row["validation_report"]})
        if row["origin"] == "unknown" or row["batch"] is None:
            gaps.append({"code": "repair-attribution-incomplete", "batch": row["batch"]})
        row["affected_facets"] = sorted(row["affected_facets"])
        row["self_reported_span_seconds"] = sum(spans[key]) if spans[key] and None not in spans[key] else None
        row["usage"] = usage_totals(responses[key])
    return list(groups.values())


def _reference_name(finding):
    path = finding.get("reference_path") or finding.get("path")
    return PurePosixPath(path).name if isinstance(path, str) else None


def validation_history(evidence: Path | None, detail: dict) -> dict:
    """Aggregate observed report executions and first checks of changed Facets."""
    history, gaps = detail["artifacts"], detail["gaps"]
    attempts, first, changed, seen, reports, payloads = [], {}, set(), set(), {}, set()
    previous, rechecks = {}, 0
    hashes, active_gaps = {}, set()
    timeline = sorted([(o, True) for o in history["observations"]] +
                      [(o, False) for o in history.get("excluded_validation", [])], key=lambda pair: pair[0]["evidence_line"])
    for observation, _ in timeline:
        for finding in observation["findings"]:
            if isinstance(finding.get("path"), str) and isinstance(finding.get("sha256"), str):
                hashes.setdefault(finding["path"], set()).add(finding["sha256"])
    conflicts = {path for path, values in hashes.items() if len(values) > 1}
    for observation, selected in timeline:
        for change in observation.get("changes", []):
            if change["operation"] in ("created", "modified", "recreated") and _facet(change["path"]):
                changed.add(change["path"])
            elif change["operation"] == "deleted" and change["path"] not in first:
                changed.discard(change["path"])
        current_gaps = {(g["code"], g.get("reference_path") or g.get("path")) for g in observation["gaps"]
                        if g["code"] == "artifact-scan-unavailable" or
                        g["code"] == "validation-snapshot-unavailable" and _reference_name(g) == "validation.json"}
        if selected and current_gaps - active_gaps:
            # Only a newly observed model failure can hide these Facets' first
            # check. A persistent empty reference predates later-authored files.
            _unknown_first(changed, first, None)
        active_gaps = current_gaps
        report_gaps = gaps if selected else []
        for finding in observation["findings"]:
            path, digest = finding.get("path"), finding.get("sha256")
            uncertain = changed if selected and _reference_name(finding) != "record-validation.json" else set()
            if not isinstance(path, str) or not isinstance(digest, str):
                report_gaps.append({"code": "validation-report-unavailable", "detail": "Missing report identity"})
                _unknown_first(uncertain, first, None)
                continue
            key = (path, digest)
            if key in payloads:
                continue
            payloads.add(key)
            report = _read_report(finding, evidence, report_gaps)
            if report is None:
                _unknown_first(uncertain, first, path)
                continue
            kind = "records" if report.get("operation") == "construction.records.validate" else "model"
            if kind == "records":
                uncertain = set()
            # Earlier captures resolved references but did not record this flag.
            # Infer it only for the producer's UUID archive layout; explicit false wins.
            immutable = finding.get("immutable", bool(re.fullmatch(r"validation/[0-9a-f]{32}/report\.json", path)))
            if not immutable:
                report_gaps.append({"code": "validation-attempt-identity-unavailable", "report": path})
                _unknown_first(uncertain, first, path)
                continue
            if path in conflicts:
                report_gaps.append({"code": "validation-report-identity-conflict", "report": path})
                _unknown_first(uncertain, first, path)
                continue
            reports[path] = report
            if finding.get("absolute_path"):
                reports[finding["absolute_path"]] = report
            if not selected or observation["boundary"] == "initial":
                continue  # Baseline and excluded-turn reports are not selected executions.
            rows = _diagnostics(report, seen)
            prior = previous.get(kind)
            rechecks += bool(prior and prior["outcome"] == "fail")
            attempts.append({"report": path, "sha256": digest, "timestamp": observation["timestamp"],
                "kind": kind, "outcome": report["outcome"], "coverage": report["coverage"], "diagnostics": rows,
                "previous_report": prior["report"] if prior else None})
            previous[kind] = attempts[-1]
            if kind == "model":
                _first_results(report, rows, changed, first, path, gaps)
            if report["coverage"] != "complete":
                gaps.append({"code": "validation-checks-incomplete", "report": path})
            if any(row["category"] == "unknown" for row in rows):
                gaps.append({"code": "validation-diagnostic-unclassified", "report": path})
    _unknown_first(changed, first, None)
    counts = Counter(row["result"] for row in first.values())
    if counts["unknown"]:
        gaps.append({"code": "first-validation-unavailable", "facets": counts["unknown"]})
    if not attempts:
        gaps.append({"code": "validation-attempts-unavailable"})
    errors = [d for a in attempts for d in a["diagnostics"] if d["severity"] == "error"]
    repairs = _repairs(detail, reports)
    denominator = counts["pass"] + counts["fail"]
    summary = {
        "observed_attempts": len(attempts) if attempts else None,
        "failed_attempts": sum(a["outcome"] == "fail" for a in attempts) if attempts else None,
        "model_attempts": sum(a["kind"] == "model" for a in attempts) if attempts else None,
        "record_attempts": sum(a["kind"] == "records" for a in attempts) if attempts else None,
        "rechecks_after_failure": rechecks if attempts else None,
        "errors_by_code": dict(sorted(Counter(d["code"] for d in errors).items())),
        "errors_by_category": dict(sorted(Counter(d["category"] for d in errors).items())),
        "error_occurrences": dict(sorted(Counter(d["occurrence"] for d in errors).items())),
        "first_validation": {"failed_facets": counts["fail"], "passed_facets": counts["pass"],
            "unknown_facets": counts["unknown"], "evaluated_facets": denominator,
            "failure_rate": counts["fail"] / denominator if denominator else None},
        "repair_batches": len({r["batch"] for r in repairs}) if repairs and all(r["batch"] for r in repairs) else None,
        "repairs_by_origin": dict(sorted(Counter(r["origin"] for r in repairs).items())),
    }
    return {"attempts": attempts, "first_validation": list(first.values()), "repairs": repairs, "summary": summary,
        "interpretation": "Counts cover distinct immutable reports observed in selected turns. Reused reports and rereads count once; "
        "pre-run and excluded-turn reports do not count. Receipt snapshots can miss intermediate reports. A first-check failure is conclusive when "
        "a representation diagnostic names the Facet; a pass requires completed source checks. Blocked or uncaptured first checks "
        "remain unknown and are excluded from the rate. Repeated diagnostic keys use code, severity, owner, repository, path, subject "
        "and pointer, not line numbers or inferred root causes. Repair links are self-reported and never read as filesystem paths."}
