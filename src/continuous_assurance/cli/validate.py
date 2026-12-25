"""Render integrated validation evidence and require a complete pass for CI."""

import sys
from pathlib import Path

from ..contract_validation.policy_runtime import PolicyEvaluatorError
from ..contract_validation.schemas import SchemaConfigurationError
from ..corpus_snapshots import SnapshotQualificationError
from ..corpus_validation import validate_corpus
from ..corpus_sources import FilesystemRepositorySelection, SourceSelection
from ..corpus_sources.git import SourceChangedError
from ..diagnostics import canonical_json
from ..repository_files import ToolingConfigurationError, TOOLING_REPOSITORY, AREA_REPOSITORY
from ..repository_sources.modelers import MODELER_REPOSITORY
from .selection import add_source_arguments, source_selection
from .terminal import terminal_text


def add_command(commands) -> None:
    parser = commands.add_parser(
        "validate",
        allow_abbrev=False,
        help="Compile a committed system model and check graph integrity.",
        description=(
            "Validate all Markdown in the selected system model at one corpus commit. "
            "Tooling, schemas, and Semantic Areas use current local resources. "
            "A pass establishes conformance for this scope. Review acceptance and production provenance "
            "require separate evidence. The command leaves corpus content unchanged."
        ),
        epilog="Operating guide: docs/api/validate-a-committed-system-model.md",
    )
    add_source_arguments(parser, allow_files=False)
    parser.set_defaults(run=run)


def render_text(report: dict, *, filesystem: bool = False) -> str:
    execution = report.get("execution")
    lines = [
        f"Corpus validation: {report['outcome']}; coverage: {report['coverage']}.",
        "Tooling, schemas, modeler and Semantic Areas: current local files (no immutable production provenance).",
    ]
    repositories = [r for r in report["inputs"]["repositories"] if "revision" in r]
    local = [r for r in report["inputs"]["repositories"]
             if r.get("source") == "local-files"
             and r["id"] not in {TOOLING_REPOSITORY, AREA_REPOSITORY, MODELER_REPOSITORY}]
    if repositories or (not local and not filesystem):
        lines.append("Selected corpus commits (clean checkout required):")
        for repository in repositories:
            lines.append(f"  {repository['id']} {repository['revision']}")
        if not repositories:
            lines.append("  No repository revision could be selected.")
    if local or filesystem:
        lines.append("Selected corpus filesystem inputs (captured local files; no immutable revision):")
        lines.extend(f"  {repository['id']}" for repository in local)
        if not local:
            lines.append("  No corpus directory could be selected.")
    lines.append("Selected Semantic Area releases:")
    for area in report["inputs"]["areas"]:
        lines.append(f"  {area['id']} {area['version']}")
    if not report["inputs"]["areas"]:
        lines.append("  No Semantic Area release could be selected.")
    lines.append(f"Corpus files selected: {len(report['scope']['files'])}.")
    lines.append("Perspectives: " + (", ".join(report["scope"]["perspectives"]) or "none resolved") + ".")
    lines.extend(_execution_lines(execution))
    for error in report["diagnostics"]:
        prefix = ""
        if location := error.get("location"):
            start = location["span"]["start"]
            prefix = f"{location['repository']}:{location['path']}:{start['line']}:{start['column']}: "
        subject = f" {error['subject']}" if error.get("subject") else ""
        pointer = f" ({error['pointer']})" if error.get("pointer") else ""
        lines.append(f"{prefix}{error['severity']} [{error['code']}]{subject} {error['message']}{pointer}")
    return "\n".join(terminal_text(line) for line in lines) + "\n"


def _execution_lines(execution):
    if execution is None:
        return ["Execution evidence unavailable."]
    lines = [f"Software release: {execution['software_release']}.",
             f"Compiler: {execution['compiler']}."]
    projection = execution["projection"]
    if projection is None:
        lines.append("Projection: unavailable.")
    else:
        lines.append(
            f"Projection: {'complete' if projection['complete'] else 'partial'}; "
            f"{projection['nodes']} nodes, {projection['claims']} Claims, "
            f"{projection['structural_edges']} structural edges."
        )
    for phase in ("source", "graph"):
        lines.append(f"{phase.capitalize()} checks completed:")
        lines.extend(f"  {name}" for name in execution[phase]["completed"])
        if not execution[phase]["completed"]:
            lines.append("  No checks completed.")
        if execution[phase]["blocked"]:
            lines.append(f"{phase.capitalize()} checks or prerequisites blocked:")
            lines.extend(f"  {name}" for name in execution[phase]["blocked"])
    return lines


def run(options, *, tooling_root: Path) -> int:
    return run_selection(source_selection(options, tooling_root=tooling_root), tooling_root=tooling_root, output_format=options.format)


def run_selection(
    selection: SourceSelection, *, tooling_root: Path, output_format: str,
) -> int:
    """Share full validation and result handling between source-selection commands."""
    try:
        report = validate_corpus(selection, tooling_root=tooling_root)
    except SourceChangedError as exc:
        print(terminal_text(f"Cannot accept corpus validation [{exc.code}]: {exc}"), file=sys.stderr)
        return 2
    except (
        SchemaConfigurationError, PolicyEvaluatorError, ToolingConfigurationError,
        SnapshotQualificationError,
    ) as exc:
        print(terminal_text(f"Cannot run corpus validation: {exc}"), file=sys.stderr)
        return 2
    filesystem = any(isinstance(repo, FilesystemRepositorySelection) for repo in selection.repositories)
    sys.stdout.write(canonical_json(report) if output_format == "json" else render_text(report, filesystem=filesystem))
    return 0 if report["outcome"] == "pass" else 1
