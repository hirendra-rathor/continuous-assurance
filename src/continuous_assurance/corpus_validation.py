"""Expose integrated validation evidence for the CLI and CI consumers."""

from pathlib import Path

from .corpus_snapshots import build_corpus
from .corpus_sources import SourceSelection


def validate_corpus(selection: SourceSelection, *, tooling_root: Path) -> dict:
    """Return evidence from the shared captured build without publishing it."""
    return build_corpus(selection, tooling_root=tooling_root).validation_result
