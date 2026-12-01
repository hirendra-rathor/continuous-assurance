"""Expose the shared, bounded workspace validator and immutable capture."""

from pathlib import Path

from continuous_assurance.corpus_runtime.selected import capture_selected
from continuous_assurance.runtime_resources import runtime_root


def add_inspect(operations):
    parser = operations.add_parser("inspect", help="Validate and capture a selected model without modifying it.")
    parser.add_argument("--source-directory", type=Path, required=True,
                        help="Git worktree root, or an explicitly selected source outside Git.")
    parser.add_argument("--model-directory", type=Path,
                        help="Declares the source is outside Git and selects its model. Use the worktree root for Git sources.")
    parser.add_argument("--allowed-root", type=Path, action="append", required=True,
                        help="Operator-authorized readable directory; repeat for additional directories.")


def inspect(options, *, tooling_root=None):
    from continuous_assurance.contract_validation.schemas import schema_validator_uri
    from continuous_assurance.contract_validation.schema_uris import schema_id
    tooling = tooling_root or runtime_root()
    result = capture_selected(options.source_directory, options.model_directory,
                              authorized_roots=options.allowed_root, tooling_root=tooling).describe()
    schema_validator_uri(tooling, schema_id("workspace-inspection", package="agent-tools")).validate(result)
    return result
