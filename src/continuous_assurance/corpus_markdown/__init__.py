"""Assemble corpus source facts and decode populated Facet documents."""

from .normalization import parse_sources
from .structural_declarations import LocatedDeclaration, decode_structural_declarations

__all__ = ["LocatedDeclaration", "decode_structural_declarations", "parse_sources"]
