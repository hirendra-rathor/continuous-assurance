"""Validate current authored corpus files through the shared full validation path."""

from pathlib import Path
import sys

from ..corpus_runtime.workspace import validation_binding
from ..repository_files import InputError
from continuous_assurance.yaml_loader import YamlLoadError

from .selection import add_source_arguments, source_selection
from .validate import run_selection
from .terminal import terminal_text


def run(options, *, tooling_root: Path) -> int:
    return run_selection(
        source_selection(options, tooling_root=tooling_root, filesystem=True), tooling_root=tooling_root,
        output_format=options.format,
    )


def add_model_command(commands) -> None:
    parser = commands.add_parser(
        "validate-model", allow_abbrev=False,
        help="Check the current system model and report conformance and coverage.",
        description="Validate current files in the selected system model without writing workflow records. "
                    "Use --corpus-root for explicit filesystem selections.",
        epilog="Operating guide: docs/user/validate-a-system-model.md",
    )
    add_source_arguments(parser, allow_files=False, filesystem=True, selected_model=True)
    parser.set_defaults(run=run_model)


def run_model(options, *, tooling_root: Path) -> int:
    if options.corpus_root is None:
        if options.context or options.repository_id is not None or options.area_root:
            print("Use --corpus-root with explicit --context, --repository-id or --area-root selections.", file=sys.stderr)
            return 2
        try:
            options.corpus_root, options.repository_id = validation_binding(options.source_root or Path.cwd(), model_directory=options.model_directory)
        except InputError as exc:
            print(terminal_text(f"{exc.code}: {exc}"), file=sys.stderr)
            return 2
        except (ValueError, OSError, YamlLoadError) as exc:
            print(terminal_text(f"Cannot select model: {exc} For explicit selection use --corpus-root and --repository-id."), file=sys.stderr)
            return 2
    else:
        if options.model_directory is not None:
            print("Use --model-directory with --source-root, not --corpus-root.", file=sys.stderr)
            return 2
        if options.repository_id is None:
            options.repository_id = "repo:corpus"
    return run(options, tooling_root=tooling_root)
