"""Plan and run manual installation, smoke and journey qualification of a published release."""

import argparse
import json
from pathlib import Path
import sys

from .contracts import QualificationError, read_document
from .plan import make_plan, installation_coverage
from .install import install_case
from .journeys import run_journeys
from .journey_contracts import journey_coverage


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in {"local-plan", "local-run", "report"}:
        from .report_cli import main as report_main
        try:
            return report_main(argv)
        except (QualificationError, OSError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if argv and argv[0] in {"hosted-plan", "hosted-run", "hosted-finish"}:
        from .hosted_cli import main as hosted_main
        try:
            return hosted_main(argv)
        except (QualificationError, OSError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    operations = parser.add_subparsers(dest="operation", required=True)
    planning = operations.add_parser(
        "plan", help="Resolve inputs and required environments without network access."
    )
    planning.add_argument("--request", type=Path, required=True)
    planning.add_argument("--output", type=Path)
    for name, description in (
        ("journey", "Run the selected documented installation and upgrade journeys."),
        ("install", "Install one planned case in a fresh environment."),
        ("smoke", "Install one case and check package, OPA, assistant setup and MCP."),
    ):
        installation = operations.add_parser(
            name, help=description
        )
        installation.add_argument("--plan", type=Path, required=True)
        installation.add_argument("--case", required=True)
        installation.add_argument(
            "--python",
            required=True,
            help="Matching CPython executable, by path or command name.",
        )
        installation.add_argument(
            "--output",
            type=Path,
            required=True,
            help="Evidence directory outside the checkout.",
        )
        installation.add_argument(
            "--timeout",
            type=int,
            default=300,
            help="Deadline in seconds for each child command.",
        )
        installation.add_argument("--keep-workspace", action="store_true")
    coverage = operations.add_parser(
        "coverage", help="Summarize installation coverage, not release readiness."
    )
    coverage.add_argument("--scope", choices=("installation", "journeys"), default="installation")
    coverage.add_argument("--plan", type=Path, required=True)
    coverage.add_argument("--result", type=Path, action="append", default=[])
    options = parser.parse_args(argv)
    try:
        if options.operation == "plan":
            result = make_plan(read_document(options.request))
            if options.output:
                # A plan is an immutable run input; never overwrite another selection.
                with options.output.open("x", encoding="utf-8") as stream:
                    stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
        elif options.operation == "journey":
            path, result = run_journeys(read_document(options.plan), options.case, interpreter=options.python,
                                        output=options.output, timeout=options.timeout, keep_workspace=options.keep_workspace)
            result = {**result, "result_path": str(path)}
        elif options.operation in {"install", "smoke"}:
            path, result = install_case(
                read_document(options.plan),
                options.case,
                interpreter=options.python,
                output=options.output,
                timeout=options.timeout,
                keep_workspace=options.keep_workspace,
                smoke=options.operation == "smoke",
            )
            result = {**result, "result_path": str(path)}
        else:
            result = (journey_coverage if options.scope == "journeys" else installation_coverage)(
                read_document(options.plan),
                [read_document(path) for path in options.result],
            )
        print(json.dumps(result, indent=2, sort_keys=True))
        return (
            0 if result.get("outcome", "complete") in {"complete", "installed", "passed"} else 1
        )
    except (QualificationError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
