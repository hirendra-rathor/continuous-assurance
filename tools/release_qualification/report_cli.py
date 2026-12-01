"""Run local attempts and render retained qualification evidence without network access."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from .contracts import ROOT, QualificationError, read_document, write_document
from .hosted import make_execution
from .hosted_cli import job_exit_status, run_job
from .plan import make_plan
from .report_rendering import exit_status, write_bundle
from .reporting import assemble_report


def generate_report(plan, execution, evidence, output, *, revision, run_id, attempt, jobs=None):
    if output.resolve().is_relative_to(evidence.resolve()):
        raise QualificationError("report-output", "Write the report outside its input evidence directory.")
    report, files = assemble_report(plan, execution, evidence, revision=revision, run_id=run_id, attempt=attempt, jobs=jobs)
    write_bundle(output, report, files, (ROOT / "tools/release_qualification/operations.md").read_text(encoding="utf-8"))
    return report


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operations = parser.add_subparsers(dest="operation", required=True)
    planning = operations.add_parser("local-plan", help="Bind a plan to a new local attempt.")
    planning.add_argument("--request", type=Path, required=True)
    planning.add_argument("--revision", required=True)
    planning.add_argument("--output", type=Path, required=True)
    for operation in ("local-run", "report"):
        command = operations.add_parser(operation)
        command.add_argument("--execution", type=Path, required=True)
        command.add_argument("--revision", required=True)
        command.add_argument("--run-id", required=True)
        command.add_argument("--attempt", type=int, required=True)
        command.add_argument("--output", type=Path, required=True)
        if operation == "local-run":
            command.add_argument("--job", required=True)
            command.add_argument("--python", required=True)
        else:
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--evidence", type=Path, required=True)
            command.add_argument("--jobs", type=Path)
    args = parser.parse_args(argv)
    if args.operation == "local-plan":
        execution = make_execution(make_plan(read_document(args.request)), origin="local", revision=args.revision,
                                   run_id="local-" + uuid4().hex, attempt=1)
        args.output.mkdir(parents=True, exist_ok=False)
        write_document(args.output / "execution.json", execution)
        write_document(args.output / "plan.json", execution["plan"])
        print(json.dumps(execution, indent=2, sort_keys=True))
        return 0
    execution = read_document(args.execution)
    identity = {"revision": args.revision, "run_id": args.run_id, "attempt": args.attempt}
    if args.operation == "local-run":
        if not isinstance(execution, dict) or execution.get("origin") != "local":
            raise QualificationError("local-execution", "Use a manifest produced by local-plan.")
        receipt = run_job(execution, args.job, interpreter=args.python, output=args.output, **identity)
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return job_exit_status(receipt)
    report = generate_report(read_document(args.plan), execution, args.evidence, args.output,
                             jobs=read_document(args.jobs) if args.jobs else None, **identity)
    print(json.dumps({"outcome": report["outcome"], "release_qualified": report["release_qualified"],
                      "report_path": str(args.output / "report.md")}, indent=2))
    return exit_status(report)
