"""Translate command arguments and service results to JSON and exit status."""

import argparse
import json
from pathlib import Path

from . import JobError
from .service import run, show, submit


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise JobError("invalid-command", message)


def main():
    parser = Parser(description="Run one local job synchronously.")
    parser.add_argument("--store", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    admission = commands.add_parser("submit")
    admission.add_argument("id")
    admission.add_argument("operation")
    admission.add_argument("input")
    for name in ("run", "show"):
        commands.add_parser(name).add_argument("id")
    try:
        args = parser.parse_args()
        if args.command == "submit":
            job = submit(args.store, args.id, args.operation, args.input)
        elif args.command == "run":
            job = run(args.store, args.id)
        else:
            job = show(args.store, args.id)
        print(json.dumps({"job": job}, sort_keys=True))
        return int(args.command == "run" and job["status"] == "failed")
    except JobError as error:
        print(json.dumps({"error": error.as_dict()}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
