"""Read Corpus and Semantic Area directory layouts and Markdown declarations.

Definitions and Markdown grammars are validated before use. Filesystem readers
aggregate structural diagnostics and preserve source locations; semantic checks,
compilation, policy execution, and publication remain separate responsibilities.
"""

from .definitions import LayoutDefinitionError, load_layout, validate_grammar
from .files import inspect_tree, read_members
from .tree import classify_path, inspect_source_tree
from .markdown import read_document, read_markdown
from .selection import LayoutSelectionError, select_layout

__all__ = [
    "LayoutDefinitionError",
    "LayoutSelectionError",
    "inspect_tree",
    "inspect_source_tree",
    "classify_path",
    "load_layout",
    "read_document",
    "read_markdown",
    "read_members",
    "select_layout",
    "validate_grammar",
]
