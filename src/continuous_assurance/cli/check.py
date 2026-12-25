"""Translate local author selections and render their authoring-check result."""

from __future__ import annotations

from pathlib import Path
import sys

from ..contract_validation.corpus.authoring import check_corpus
from ..contract_validation.schemas import SchemaConfigurationError
from .selection import add_source_arguments, source_selection
from .terminal import terminal_text
from ..diagnostics import canonical_json
from ..repository_files import ToolingConfigurationError
from ..corpus_sources.git import SourceChangedError


def add_command(commands) -> None:
    parser = commands.add_parser(
        "check",
        allow_abbrev=False,
        help="Check the syntax and declarations in committed system model files.",
        epilog="Operating guide: docs/maintainers/check-system-model-files.md",
        description=(
            "Check committed system model files without changing the corpus. "
            "The corpus checkout must stay clean. Tooling, schemas and Semantic Areas use the current "
            "local resource files, including uncommitted edits. "
            "This command does not establish graph integrity."
        ),
    )
    add_source_arguments(parser)
    parser.set_defaults(run=run)


def render_text(report: dict) -> str:
    errors = report["diagnostics"]
    lines = [
        (
            "Authoring checks found errors."
            if errors
            else "Authoring checks completed without errors."
        ),
        f"Coverage: {report['coverage']}; outcome: {report['outcome']}.",
        "Semantic Area policies, compilation, and graph checks were not run.",
        "Tooling, schemas and Semantic Areas: current local files (no Git revision selected).",
        "Selected corpus commits (clean checkout required):",
    ]
    repositories = [
        item for item in report["inputs"]["repositories"] if "revision" in item
    ]
    for repository in repositories:
        lines.append(f"  {repository['id']} {repository['revision']}")
    if not repositories:
        lines.append("  No repository revision could be selected.")
    lines.append(f"Corpus files selected: {len(report['scope']['files'])}.")
    for error in errors:
        prefix = ""
        if location := error.get("location"):
            start = location["span"]["start"]
            prefix = f"{location['repository']}:{location['path']}:{start['line']}:{start['column']}: "
        pointer = f" ({error['pointer']})" if error.get("pointer") else ""
        lines.append(
            f"{prefix}{error['severity']} [{error['code']}] {error['message']}{pointer}"
        )
    return "\n".join(terminal_text(line) for line in lines) + "\n"


def run(options, *, tooling_root: Path) -> int:
    try:
        result = check_corpus(source_selection(options, tooling_root=tooling_root), tooling_root=tooling_root)
    except SourceChangedError as exc:
        print(terminal_text(f"Cannot accept authoring checks [{exc.code}]: {exc}"), file=sys.stderr)
        return 2
    except (SchemaConfigurationError, ToolingConfigurationError) as exc:
        print(terminal_text(f"Cannot run authoring checks: {exc}"), file=sys.stderr)
        return 2
    report = result.validation_result
    sys.stdout.write(
        canonical_json(report) if options.format == "json" else render_text(report)
    )
    return 1 if report["outcome"] == "fail" else 0
