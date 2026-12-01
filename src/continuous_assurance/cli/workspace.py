"""Expose idempotent model preparation as a structured command-line operation."""

from pathlib import Path
import sys

from ..contract_validation.schemas import SchemaConfigurationError
from ..diagnostics import canonical_json, diagnostic
from ..model_workspace import associate_model, locate_model, prepare_workspace
from ..model_workspace.scope import read_scope_file
from ..repository_files import InputError, ToolingConfigurationError


def add_association(commands):
    parser = commands.add_parser("associate-model", help="Register an existing model for this clone.",
        description="Register an existing model for this Git clone. Any assistant connected to your CA server "
                    "can read the model, including from a chat in another project.")
    parser.add_argument("model_directory", type=Path, help="Existing assurance model directory.")
    parser.set_defaults(run=run_association)


def run_association(options, *, tooling_root):
    return _selection_result("workspace.associate", associate_model, None, options.model_directory, tooling_root)


def _selection_result(operation, select, source, model, tooling):
    try:
        result = select(source if source is not None else Path.cwd(), model, tooling_root=tooling)
    except (OSError, InputError, ToolingConfigurationError, SchemaConfigurationError) as exc:
        environment = isinstance(exc, (ToolingConfigurationError, SchemaConfigurationError))
        code = exc.code if isinstance(exc, InputError) else (
            "corpus.workspace-tooling-invalid" if environment else "corpus.workspace-root-unavailable")
        sys.stdout.write(canonical_json({"operation": operation, "outcome": "error", "diagnostics": [diagnostic(code, str(exc))]}))
        return 2 if environment else 1
    sys.stdout.write(canonical_json(result))
    return 0


def add_command(commands) -> None:
    workspace = commands.add_parser("workspace", allow_abbrev=False, help="Prepare a selected model workspace.")
    operations = workspace.add_subparsers(dest="workspace_operation", required=True)
    locate = operations.add_parser("locate", help="Show the source and model roots without changing storage.")
    locate.add_argument("--source-directory", type=Path, help="Source worktree to inspect. Defaults to the current directory.")
    locate.add_argument("--model-directory", type=Path, help="Model path for an explicit non-Git source.")
    from agent_tools.workspace import add_inspect
    add_inspect(operations)
    parser = operations.add_parser(
        "prepare", allow_abbrev=False,
        help="Prepare the clone’s model and create only missing setup content.",
        description="Prepare the registered model or allocate a personal model in the user's CA home. "
                    "Use --model-directory for an explicit destination. "
                    "Any assistant connected to your CA server can read a registered model. Returns JSON with canonical paths.",
        epilog="Operating guide: docs/model-workspace.md",
    )
    parser.add_argument("--source-directory", type=Path, required=True,
                        help="Source worktree root or directory outside Git to model.")
    parser.add_argument("--model-directory", type=Path, help="Model destination in a prepared parent directory.")
    coverage = parser.add_mutually_exclusive_group(required=True)
    coverage.add_argument("--scope-file", type=Path, help="YAML responsibilities and their repository-relative source paths.")
    coverage.add_argument("--source-scope",
                        help="Explicit source scope relative to that directory; use '.' for the whole directory.")
    parser.add_argument("--branch", help="Check a previously declared named source branch.")
    parser.add_argument("--modeler", choices=("compact", "detailed"), required=True)
    parser.add_argument("--modeler-root", type=Path,
                        help="Explicit installed modeler package; defaults to the selected package beside the tooling.")
    parser.add_argument("--corpus-id", required=True, help="Intended corpus identity, such as corpus:example.")
    parser.add_argument("--namespace", required=True, help="Namespace of the selected model.")
    parser.add_argument("--system-id", required=True, help="Intended Modeled System identity.")
    parser.add_argument("--repository-id", required=True, help="Identity of the bound source Repository.")
    parser.add_argument("--system-title", help="Optional label for initial metadata; existing labels are preserved.")
    parser.add_argument("--repository-title", help="Optional label for initial metadata; existing labels are preserved.")
    parser.add_argument("--repository-url", help="Optional Repository locator; defaults to an available canonical origin URL.")
    parser.add_argument("--accept-dirty", action="store_true", help="The user accepted construction from uncommitted working files.")
    parser.add_argument("--begin-construction", metavar="PRODUCER", help="Prepare and begin the first group with one source observation.")
    parser.add_argument("--exclusive", action="store_true", help="Declare that this run assumes a single writer to the model.")
    parser.set_defaults(run=run)


def run(options, *, tooling_root: Path) -> int:
    if options.workspace_operation == "locate":
        return _selection_result("workspace.locate", locate_model, options.source_directory, options.model_directory, tooling_root)
    if options.workspace_operation == "inspect":
        from agent_tools.cli import run as run_agent_tool
        options.tooling_root = tooling_root
        return run_agent_tool(options)
    status = 0
    try:
        selection = {
            "source_scope": read_scope_file(options.scope_file, tooling_root) if options.scope_file else options.source_scope, "model_directory": options.model_directory, "modeler": options.modeler, "modeler_root": options.modeler_root,
            "tooling_root": tooling_root, "corpus_id": options.corpus_id, "namespace": options.namespace,
            "system_id": options.system_id, "repository_id": options.repository_id,
            "system_title": options.system_title, "repository_title": options.repository_title,
            "repository_url": options.repository_url, "branch": options.branch, "accept_dirty": options.accept_dirty,
        }
        if options.begin_construction:
            from agent_tools.model_lifecycle.construction import begin_construction
            result = begin_construction(
                options.source_directory, producer=options.begin_construction,
                exclusive=options.exclusive, **selection,
            )
        else:
            result = prepare_workspace(options.source_directory, **selection)
    except OSError as exc:
        result = failure("corpus.workspace-root-unavailable", str(exc))
        status = 1
    except InputError as exc:
        result = failure(exc.code, str(exc))
        status = 1
    except (SchemaConfigurationError, ToolingConfigurationError) as exc:
        result = failure("corpus.workspace-tooling-invalid", f"Repair the selected tooling resources before retrying: {exc}")
        status = 2
    sys.stdout.write(canonical_json(result))
    return status


def failure(code: str, message: str) -> dict:
    return {"operation": "workspace.prepare", "outcome": "error", "diagnostics": [diagnostic(code, message)]}
