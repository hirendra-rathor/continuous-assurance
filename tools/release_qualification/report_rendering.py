"""Render one report as Markdown and JSON, retaining portable diagnostic evidence."""

import hashlib
import json
from pathlib import Path
import tempfile
from urllib.parse import quote

from .contracts import write_document
from .report_evidence import relative


def cell(value):
    """Evidence is text, never Markdown or HTML supplied by a candidate process."""
    value = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    for char in ("\\", "`", "*", "_", "[", "]", "|", "#"):
        value = value.replace(char, "\\" + char)
    return value.replace("\r", " ").replace("\n", " ")


def link(path, label=None):
    return f"[{cell(label or path)}]({quote(relative(path), safe='/')})"


def environment_text(observed):
    parts = [f"{observed['system']} {observed['architecture']}",
             f"{observed['implementation']} {observed['python']}"]
    if observed.get("os_version"):
        parts.append("OS release " + observed["os_version"])
    if observed.get("libc_name") or observed.get("libc_version"):
        parts.append("libc " + observed.get("libc_name", "") + " " + observed.get("libc_version", ""))
    return "; ".join(parts)


def markdown(report, files):
    execution = report["execution"]
    plan, request = execution["plan"], execution["plan"]["request"]
    lines = ["# Distribution qualification", "", f"Outcome: **{report['outcome']}**. "
             f"Selected scope qualified: **{'yes' if report['release_qualified'] else 'no'}**.", "",
             f"Candidate: {cell(request['package'])} {cell(request['version'])} from {cell(request['index'])}.", "",
             f"Driver: {cell(execution['revision'])}; {execution['origin']} run {cell(execution['run_id'])}, attempt {execution['attempt']}.", "",
             f"Plan: {cell(plan['plan_id'])}. Evidence valid: **{'yes' if report['evidence_valid'] else 'no'}**.", "",
             "Qualification is bounded to this plan. Publication remains an operator decision.", "",
             link("report.json", "Machine report") + " · " + link("checksums.json", "Bundle checksums") + " · "
             + link("operator-procedure.md", "Operator procedure"), "", "## Failures and missing coverage", ""]
    for diagnostic in report["diagnostics"]:
        lines.append(f"- {cell(diagnostic['code'])}: {cell(diagnostic['message'])}")
    completion = report.get("completion", {})
    for name in completion.get("job_failures", []):
        lines.append(f"- Unsuccessful execution job: {cell(name)}.")
    for row in report["cases"]:
        if row["outcome"] != "complete":
            lines.append(f"- {cell(row['id'])}: **{row['outcome']}**. {cell(row.get('reason', ''))}")
    if report["release_qualified"]:
        lines.append("All required cases and journeys in the selected plan passed.")
    assigned = {path.removeprefix("evidence/") for row in report["cases"] for path in row["evidence"]}
    unassigned = [key for key in sorted(files) if key.count("/") == 1 and key.endswith("/receipt.json") and key not in assigned]
    if unassigned:
        lines += ["", "Receipt evidence that cannot be assigned to a planned job:", ""]
        lines.extend("- " + link("evidence/" + key) for key in unassigned)
    lines += ["", "## Environment coverage", "", "| Case / operation | Required environment | Observed environment | Outcome | Evidence |",
              "| --- | --- | --- | --- | --- |"]
    for row in report["cases"]:
        expected = row["expected"]
        observed = row.get("result", {}).get("environment")
        observed_text = environment_text(observed) if observed else "See route stages" if row["operation"] == "journey" and "result" in row else "Unavailable"
        environment = expected["environment"]
        if environment == "macos":
            environment = f"macOS {expected['minimum'].split('.')[0]}.x"
        elif "minimum" in expected:
            environment += " " + expected["minimum"]
        required = f"{expected['target']}, Python {expected['python']}, {environment}"
        lines.append(f"| {cell(row['id'])} | {cell(required)} | {cell(observed_text)} | {row['outcome']} | "
                     + ", ".join(link(path, "receipt") for path in row["evidence"]) + " |")
    lines += ["", "## Artifact identity", "", "| Role / wheel | Index | SHA-256 | Publisher comparison | Observations |",
              "| --- | --- | --- | --- | --- |"]
    for item in report["artifacts"]:
        observations = "; ".join(f"{v['case_id']}: {v['outcome']}" for v in item["observations"]) or "Untested declared artifact"
        lines.append(f"| {cell(item['role'] + ': ' + item['filename'])} | {item['index']} | {item['sha256']} | "
                     f"{'Matched supplied hash' if item['publisher_verified'] else 'Not verified'} | {cell(observations)} |")
    lines += ["", "Observed artifact hashes and check outcomes above remain diagnostic when evidence is invalid.", "", "## Checks and journeys", ""]
    for row in report["cases"]:
        result = row.get("result", {})
        lines += ["### " + cell(row["id"]), ""]
        for source in (row, result):
            if "diagnostic" in source:
                lines.append(cell(source["diagnostic"]["code"] + ": " + source["diagnostic"]["message"]) + "\n")
        groups = [("Smoke checks", result["checks"])] if "checks" in result else []
        for route in result.get("routes", []):
            lines += [f"**{cell(route['id'])}: {route['outcome']}**. {cell(route.get('reason', ''))}", ""]
            groups.append((route["id"], route["stages"]))
        for title, nodes in groups:
            lines += [cell(title), "", "| Check or stage | Outcome | Expectation / diagnostic | Commands |", "| --- | --- | --- | --- |"]
            for node in nodes:
                diagnostic = node.get("diagnostic", {})
                description = diagnostic.get("code", "") + " " + diagnostic.get("message", node.get("expected", ""))
                lines.append(f"| {cell(node['id'])} | {node['outcome']} | {cell(description)} | {cell(node['commands'])} |")
            lines.append("")
        if result:
            lines.append("Expected/observed values, runtime paths, dependency versions and profile observations are retained in the linked receipt.\n")
    lines += ["## Commands and logs", ""]
    for key, data in sorted(files.items()):
        if not key.endswith("/commands.json"):
            continue
        lines += [link("evidence/" + key, key), "", "| # / stage | Command | Exit / timeout / seconds | Logs |", "| --- | --- | --- | --- |"]
        try:
            commands = json.loads(data)
            if not isinstance(commands, list):
                raise ValueError("Command inventory must be an array.")
            for i, command in enumerate(commands):
                if not isinstance(command, dict):
                    continue
                logs = []
                for stream in ("stdout", "stderr"):
                    path = key.rsplit("/", 1)[0] + "/" + str(command.get(stream, ""))
                    if path in files:
                        logs.append(link("evidence/" + path, stream))
                arguments = json.dumps(command.get("argv", []), ensure_ascii=False)
                if len(arguments) > 480:
                    arguments = arguments[:480] + " … (full argv in linked inventory)"
                lines.append(f"| {i}: {cell(command.get('stage', '?'))} | {cell(arguments)} | "
                             f"{cell(command.get('returncode'))} / {cell(command.get('timed_out'))} / {cell(command.get('duration_seconds', 'unfinished'))} | {', '.join(logs)} |")
        except (ValueError, UnicodeError):
            lines.append("Invalid command inventory; see evidence diagnostics.")
        lines.append("")
    lines += ["## Scope and exclusions", "", "Upgrade applicability: " + cell(request["journeys"]["upgrade"]) + ".", ""]
    lines.extend(f"- {cell(item['target'])}: {cell(item['reason'])}" for item in plan["exclusions"])
    lines.extend("- " + cell(item) for item in report["limitations"])
    lines += ["", "Use a new dispatch or Re-run all jobs for hosted acceptance. Use a new local attempt for local reruns. "
              "Partial reruns are diagnostic; do not combine attempts. Retain this bundle before hosted artifacts expire.", ""]
    return "\n".join(lines)


def write_bundle(output, report, files, procedure):
    """Publish only a finished bundle; failed writes cannot leave a success record."""
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Report output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".qualification-report-", dir=output.parent) as temporary:
        staging = Path(temporary) / "bundle"
        staging.mkdir()
        populate_bundle(staging, report, files, procedure)
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Report output already exists: {output}")
        staging.rename(output)


def populate_bundle(output, report, files, procedure):
    """Write into a private staging directory before its publication."""
    for key, data in sorted(files.items()):
        destination = output / "evidence" / relative(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    write_document(output / "plan.json", report["execution"]["plan"])
    write_document(output / "execution.json", report["execution"])
    write_document(output / "report.json", report)
    if "completion" in report:
        write_document(output / "completion.json", report["completion"])
    if "job_conclusions" in report:
        write_document(output / "jobs.json", report["job_conclusions"])
    (output / "operator-procedure.md").write_text(procedure, encoding="utf-8")
    (output / "report.md").write_text(markdown(report, files), encoding="utf-8")
    (output / "summary.md").write_text(overview(report), encoding="utf-8")
    checksums = {path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in sorted(output.rglob("*")) if path.is_file()}
    write_document(output / "checksums.json", checksums)


def exit_status(report):
    return 2 if not report["evidence_valid"] else 0 if report["release_qualified"] else 1


def overview(report):
    """Keep the hosted overview concise; raw process arguments stay in the bundle."""
    execution = report["execution"]
    request = execution["plan"]["request"]
    lines = ["## Distribution qualification", "", f"Outcome: **{report['outcome']}**. "
             f"Selected scope qualified: **{'yes' if report['release_qualified'] else 'no'}**.", "",
             f"Candidate: {cell(request['package'])} {cell(request['version'])} from {cell(request['index'])}.", "",
             f"Driver: {cell(execution['revision'])}; {execution['origin']} run {cell(execution['run_id'])}, attempt {execution['attempt']}.", "",
             f"Evidence diagnostics: {len(report['diagnostics'])}. Upgrade applicability: {cell(request['journeys']['upgrade'])}.", "",
             "| Required case / journey | Outcome |", "| --- | --- |"]
    lines.extend(f"| {cell(row['id'])} | {row['outcome']} |" for row in report["cases"])
    excluded = ", ".join(cell(item["target"]) for item in execution["plan"]["exclusions"]) or "none"
    lines += ["", "Excluded targets: " + excluded + ".", "",
              "Open report.md in the report bundle (the qualification-report artifact on GitHub) for the full assessment, "
              "publisher-hash comparisons, limitations and relative links to raw evidence. "
              "Retain the entire bundle before artifact expiry. Publication remains an operator decision.", ""]
    return "\n".join(lines)
