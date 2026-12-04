"""Shared corpus and Semantic Area selection for command adapters."""

import argparse
from pathlib import Path

from ..repository_files import InputError, checked_path
from ..source_models import FileSelection
from ..corpus_sources import FilesystemRepositorySelection, RepositorySelection, SourceSelection


def _context_path(value: str) -> str:
    try:
        return checked_path(value)
    except InputError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def add_source_arguments(parser, *, allow_files: bool = True, filesystem: bool = False,
                         selected_model: bool = False) -> None:
    roots = parser
    if selected_model:
        parser.add_argument("--model-directory", type=Path, help="Model directory for a source outside Git, or the registered directory of a clone.")
        roots = parser.add_mutually_exclusive_group()
        roots.add_argument("--source-root", type=Path, help="Source worktree whose registered model to use (default: current directory).")
    roots.add_argument(
        "--corpus-root",
        required=not selected_model,
        type=Path,
        help=("Root of the existing corpus directory (Git is not required)." if filesystem
              else "Root of the existing local corpus Git repository."),
    )
    parser.add_argument(
        "--repository-id",
        default=None if selected_model else "repo:corpus",
        help=("Repository identity for an explicit --corpus-root (default: repo:corpus)." if selected_model
              else "Repository identity in the report (default: repo:corpus)."),
    )
    if not filesystem:
        parser.add_argument(
            "--revision",
            default="HEAD",
            help="Corpus commit or local ref, which must match checked-out HEAD (default: HEAD).",
        )
    parser.add_argument(
        "--context",
        action="append",
        type=_context_path,
        metavar="PATH",
        help=("Select a corpus-context.yaml by canonical path relative to the selected root; "
              "select one model per invocation. Default: "
              + ("model/corpus-context.yaml." if filesystem else "corpus-context.yaml.")),
    )
    if allow_files and not filesystem:
        parser.add_argument(
            "--file",
            action="append",
            metavar="PATH",
            help=("Select a repository-relative Markdown file; repeat as needed. "
                  "Default: all tracked .md files in the selected model."),
        )
    else:
        parser.set_defaults(file=None)
    parser.add_argument(
        "--area-root",
        type=Path,
        metavar="DIRECTORY",
        help="Area directory for standalone area selection. Corpus contexts use their declared modeler.",
    )
    parser.add_argument("--modeler-root", type=Path, metavar="DIRECTORY",
                        help="Installed modeler package; otherwise resolve modelers/<id>/ from the corpus context.")
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Result format (default: text).",
    )


def source_selection(options, *, tooling_root: Path, filesystem: bool = False) -> SourceSelection:
    files = None if options.file is None else tuple(options.file)
    repository = (
        FilesystemRepositorySelection(options.repository_id, options.corpus_root, files)
        if filesystem else
        RepositorySelection(options.repository_id, options.corpus_root, options.revision, files)
    )
    return SourceSelection(
        (repository,),
        modeler_root=getattr(options, "modeler_root", None),
        area_root=options.area_root,
        systems=tuple(
            FileSelection(options.repository_id, path)
            for path in (options.context or ["model/corpus-context.yaml" if filesystem else "corpus-context.yaml"])
        ),
    )
