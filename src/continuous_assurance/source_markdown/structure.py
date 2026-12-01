"""Normalize authored heading and table labels using the shared convention."""

import re
from .parser import markdown_parser


def structural_name(value: str) -> str:
    """Apply the convention's ASCII-only name matching, preserving punctuation."""
    return re.sub(
        r"[ \t]+",
        "-",
        value.strip().translate(
            str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
        ),
    )


def scalar_cell(value: str) -> str:
    """Read a table label or structural scalar, optionally in one code span."""
    value = value.strip()
    if value.startswith("`"):
        children = markdown_parser().parseInline(value)[0].children or []
        if len(children) == 1 and children[0].type == "code_inline":
            return children[0].content.strip()
    return value


def column_name(value: str) -> str:
    return structural_name(scalar_cell(value))
