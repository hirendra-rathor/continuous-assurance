"""Deterministic corpus graph compilation over captured, declared sources."""

from .compiler import (
    CompilationResult,
    compilation_selection,
    compile_corpus,
    compile_sources,
)
from .scopes import PerspectiveCompilation

__all__ = [
    "CompilationResult",
    "PerspectiveCompilation",
    "compilation_selection",
    "compile_corpus",
    "compile_sources",
]
