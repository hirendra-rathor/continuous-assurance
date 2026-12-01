"""Shared parser and execution for the installed modeler commands."""

import argparse
from dataclasses import asdict
from pathlib import Path
import sys

from continuous_assurance.yaml_loader import YamlLoadError

from continuous_assurance.repository_files import InputError
from .errors import ToolError
from .construction.guidance import DEFAULT_MAX_BYTES
from .files import encoded, read_files
from .model_lifecycle import command as lifecycle
from . import inventory_proposals


def paging(parser, *, default=12000):
    parser.add_argument("--max-bytes", type=int, default=default)
    parser.add_argument("--cursor")


def add_commands(commands, *, include_workspace=True):
    """Register the operations retained by the current modeling workflows."""
    if include_workspace:
        from .workspace import add_inspect
        workspace = commands.add_parser("workspace", help="Validate and capture an authorized model.")
        add_inspect(workspace.add_subparsers(dest="operation", required=True))
    files = commands.add_parser("files", help="Read files within a selected root.").add_subparsers(dest="operation", required=True)
    read = files.add_parser("read", help="Return bounded verbatim UTF-8 text")
    read.add_argument("paths", nargs="+")
    read.add_argument("--root", type=Path, default=Path("."))
    paging(read)
    from .git_process import Limits
    git = commands.add_parser("git", help="Inspect committed changes and baseline files.").add_subparsers(dest="operation", required=True)
    for name in ("changes", "before"):
        command = git.add_parser(name, help="Read committed changes" if name == "changes" else "Read selected baseline blobs")
        command.add_argument("--repository-path", type=Path, required=True)
        command.add_argument("--repository", required=True)
        command.add_argument("--baseline", required=True)
        command.add_argument("--target", required=True)
        command.add_argument("--root", default=".")
        command.add_argument("--exclude", action="append", default=[])
        command.add_argument("--limit", type=int, default=25)
        for option, default in asdict(Limits()).items():
            command.add_argument("--" + option.replace("_", "-"), type=int, default=default)
        paging(command)
        if name == "changes":
            command.add_argument("--view", choices=("files", "history"), default="files")
            command.add_argument("--path", action="append", default=[])
            command.add_argument("--reason", help="Specific ambiguity requiring the history view")
        else:
            command.add_argument("paths", nargs="+")
    validation = commands.add_parser("validation", help="Read retained validation diagnostics.").add_subparsers(dest="operation", required=True)
    diagnostics = validation.add_parser("diagnostics", help="Read bounded validation diagnostics")
    diagnostics.add_argument("--report", type=Path, required=True)
    diagnostics.add_argument("--limit", type=int, default=25)
    paging(diagnostics)
    construction = commands.add_parser("construction", help="Select and read guidance for a workflow stage.").add_subparsers(dest="operation", required=True)
    guidance = construction.add_parser("guidance", help="Read a workflow-owned guidance bundle")
    selection = guidance.add_mutually_exclusive_group(required=True)
    selection.add_argument("--input", type=Path)
    selection.add_argument("--modeler-root", type=Path, help="Select a package before preparing an invocation")
    guidance.add_argument("--group", help="Perspective group for --modeler-root")
    guidance.add_argument("--construction-mode", help="Investigation mode for --modeler-root")
    guidance.add_argument("--stage", required=True, help="Phase named by the package's guidance manifest")
    delivery = guidance.add_mutually_exclusive_group()
    delivery.add_argument("--list", action="store_true", help="List required paths without their text")
    delivery.add_argument("--resource", action="append", help="Deliver only this listed absolute path; repeat as needed")
    paging(guidance, default=DEFAULT_MAX_BYTES)
    lifecycle.add_command(commands)
    inventory_proposals.add_command(commands)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_commands(parser.add_subparsers(dest="family", required=True))
    return run(parser.parse_args(argv))


def run(args):
    """Preserve each operation's JSON results and exit status."""
    try:
        if args.family == "workspace":
            from .workspace import inspect
            result = inspect(args, tooling_root=getattr(args, "tooling_root", None))
        elif args.family == "lifecycle":
            result = lifecycle.run(args)
        elif args.family == "inventory":
            result = inventory_proposals.run(args)
        elif args.family == "git":
            result = git_operation(args)
        elif args.family == "validation":
            from .validation_reports import diagnostic_page
            result = diagnostic_page(args.report, max_bytes=args.max_bytes, limit=args.limit, cursor=args.cursor)
        elif args.family == "construction":
            from .construction import guidance
            from .construction.guidance_context import GuidanceContext
            if args.input is not None:
                if args.group is not None or args.construction_mode is not None:
                    raise ToolError("invalid-input", "Group and mode come from --input when supplied")
                selected = GuidanceContext.load(args.input)
            else:
                if args.group is None:
                    raise ToolError("invalid-input", "--group is required with --modeler-root")
                selected = GuidanceContext.from_package(args.modeler_root, group=args.group,
                                                        mode=args.construction_mode)
            operation = guidance.select if args.list else guidance.read
            options = {} if args.list else {"resources": args.resource}
            result = operation(selected, stage=args.stage, max_bytes=args.max_bytes,
                               cursor=args.cursor, **options)
        else:  # files read
            result = read_files(args.paths, root=args.root, max_bytes=args.max_bytes, cursor=args.cursor)
    except InputError as exc:
        print(encoded({"error": {"code": exc.code, "detail": str(exc)}}), file=sys.stderr)
        return 2
    except ToolError as exc:
        print(encoded({"error": exc.payload()}), file=sys.stderr)
        return 2
    except OSError as exc:
        print(encoded({"error": {"code": "io-error", "detail": str(exc)}}), file=sys.stderr)
        return 2
    except YamlLoadError as exc:
        print(encoded({"error": {"code": "invalid-yaml", "detail": str(exc)}}), file=sys.stderr)
        return 2
    # The budget counts the serialized JSON and one LF on every host.
    line = encoded(result) + "\n"
    if (stream := getattr(sys.stdout, "buffer", None)) is None:
        sys.stdout.write(line)
    else:
        stream.write(line.encode("ascii"))
    if args.family == "git":
        return 0 if result.get("analysis_complete", result.get("content_complete")) else 2
    return 2 if result.get("outcome") in ("fail", "failed", "refused", "incomplete", "unavailable") else 0


def git_operation(args):
    """Dispatch committed evidence reads without workflow or filesystem writes."""
    from .git_before import read_before
    from .git_changes import analyze
    from .git_process import Limits
    limits = Limits(**{name: getattr(args, name) for name in asdict(Limits())})
    shared = dict(repository_path=args.repository_path, repository=args.repository,
                  baseline=args.baseline, target=args.target, root=args.root, excludes=args.exclude,
                  limits=limits, max_bytes=args.max_bytes, limit=args.limit, cursor=args.cursor)
    if args.operation == "changes":
        return analyze(**shared, view=args.view, paths=args.path, reason=args.reason)
    return read_before(**shared, paths=args.paths)
