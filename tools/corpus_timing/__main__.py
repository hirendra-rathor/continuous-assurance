"""Read bounded probe commands from stdin while retaining captured intermediates."""

import argparse
import cProfile
from importlib.metadata import version
import json
from pathlib import Path
import platform
import pstats
import shlex
import subprocess
import sys
from time import perf_counter

from continuous_assurance.contract_validation.policy_runtime import opa_execution_scope
from continuous_assurance.contract_validation.policy_executable import opa_executable, PolicyEvaluatorError
from continuous_assurance.contract_validation.schemas import payload_validation_scope

from .measure import BudgetExpired
from .session import DEPENDENCIES, TimingSession


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--tooling-root", type=Path, default=Path.cwd())
    parser.add_argument("--modeler-root", type=Path)
    parser.add_argument("--opa", help="Evaluator override; defaults to the installed or configured OPA.")
    parser.add_argument("--file", action="append", help="Corpus member path relative to the selected model root; repeat for a partial probe.")
    parser.add_argument("--file-list", type=Path, help="File with one corpus member path per line, relative to the selected model root.")
    parser.add_argument("--output", type=Path, required=True, help="New JSONL evidence file outside the corpus.")
    args = parser.parse_args()
    try:
        args.opa = opa_executable(args.opa)
        opa_version = subprocess.run([args.opa, "version"], text=True, capture_output=True,
                                     timeout=5, check=True).stdout
    except (OSError, subprocess.SubprocessError, PolicyEvaluatorError) as exc:
        parser.error(f"Cannot inspect OPA executable {args.opa!r}: {exc}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", buffering=1) as log:
        def emit(record):
            text = json.dumps(record, default=str)
            log.write(text + "\n")
            print(text, flush=True)

        files = args.file
        if args.file_list is not None:
            files = [*(files or []), *(line for line in args.file_list.read_text().splitlines() if line)]
        session = TimingSession(source_root=args.source_root, modeler_root=args.modeler_root,
                                tooling_root=args.tooling_root,
                                files=None if files is None else tuple(files), emit=emit)
        emit(dict(event="environment", python=sys.version, platform=platform.platform(),
                  software_release=version("continuous-assurance"), core_module=__import__("continuous_assurance").__file__,
                  arguments=vars(args), opa_version=opa_version,
                  cache="One process and production payload-validation scope; repeats are warm."))
        emit(dict(event="commands", stages=list(DEPENDENCIES),
                  syntax=["run STAGE [SECONDS]", "batch SECONDS TOTAL_SECONDS STAGE...",
                          "policy ENTRYPOINT [SECONDS] [PERSPECTIVE]",
                          "profile STAGE SECONDS OUTPUT.pstats",
                          "export ENTRYPOINT DIRECTORY [PERSPECTIVE]", "quit"]))
        with payload_validation_scope(), opa_execution_scope(args.opa):
            for line in sys.stdin:
                try:
                    parts = shlex.split(line)
                except ValueError as exc:
                    emit(dict(event="command-error", command=line.rstrip(), error_type=type(exc).__name__, message=str(exc)))
                    continue
                if not parts:
                    continue
                if parts == ["quit"]:
                    break
                started = perf_counter()
                try:
                    if parts[0] == "run" and 2 <= len(parts) <= 3:
                        session.run(parts[1], float(parts[2]) if len(parts) == 3 else 20)
                    elif parts[0] == "batch" and len(parts) >= 4:
                        session.batch(parts[3:], seconds=float(parts[1]), budget=float(parts[2]))
                    elif parts[0] == "policy" and 2 <= len(parts) <= 4:
                        session.policy(parts[1], seconds=float(parts[2]) if len(parts) >= 3 else 35,
                                       perspective=parts[3] if len(parts) == 4 else None)
                    elif parts[0] == "export" and 3 <= len(parts) <= 4:
                        session.export_policy(parts[1], parts[2], parts[3] if len(parts) == 4 else None)
                    elif parts[0] == "profile" and len(parts) == 4:
                        profiler = cProfile.Profile()
                        try:
                            profiler.enable()
                            session.run(parts[1], float(parts[2]))
                        finally:
                            profiler.disable()
                            profiler.dump_stats(parts[3])
                            with open(parts[3] + ".txt", "w") as report:
                                pstats.Stats(profiler, stream=report).sort_stats("cumulative").print_stats(40)
                            emit(dict(event="profile", path=parts[3], comparable_wall_time=False))
                    else:
                        raise ValueError("Unrecognized command; see the commands record.")
                except (BudgetExpired, Exception) as exc:
                    emit(dict(event="command-error", command=parts, error_type=type(exc).__name__, message=str(exc)))
                finally:
                    emit(dict(event="command-finished", command=parts, seconds=perf_counter() - started,
                              retained=list(session.values)))


if __name__ == "__main__":
    main()
