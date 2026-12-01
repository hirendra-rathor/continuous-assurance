"""Analyze and account for retained construction evidence without launching sessions."""

import argparse
from pathlib import Path
import sys

from .analysis import analyze
from .accounting import account
from .records import MeasurementError, yaml_text
from .investigation import render_report
from continuous_assurance.yaml_loader import load_yaml


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    offline = sub.add_parser("analyze", help="Analyze retained logs without invoking a model")
    offline.add_argument("--cli", type=Path)
    offline.add_argument("--rollout", type=Path)
    offline.add_argument("--thread-id")
    offline.add_argument("--receipts", type=Path)
    offline.add_argument("--end-at", help="Observed UTC stop for the final selected turn when its recorded end is missing")
    offline.add_argument("--turn-id", action="append", default=[])
    offline.add_argument("--resources", type=Path, help="YAML root bindings for resource identity and pinned revisions")
    offline.add_argument("--lifecycle", type=Path, help="Retained operator stop.yaml")
    offline.add_argument("--artifacts", type=Path, help="Retained artifact observations or normalized historical audit JSONL")
    offline.add_argument("--report", type=Path, help="Write a new Markdown report outside the repository")
    accounting = sub.add_parser("account", help="Attribute retained analysis reports across sessions without invoking a model")
    accounting.add_argument("evidence", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "account":
            result = account(load_yaml(args.evidence))
        else:
            result = analyze(args.cli, args.rollout, thread_id=args.thread_id, turn_ids=set(args.turn_id),
                             receipts_path=args.receipts, end_at=args.end_at,
                             resource_roots=load_yaml(args.resources) if args.resources else None,
                             lifecycle=load_yaml(args.lifecycle) if args.lifecycle else None, artifacts_path=args.artifacts)
            if args.report:
                with args.report.open("x", encoding="utf-8") as stream:
                    stream.write(render_report(result))
    except (MeasurementError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print(yaml_text(result), end="")
    return 1 if result.get("status") == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
