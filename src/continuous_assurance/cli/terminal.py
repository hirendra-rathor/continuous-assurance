"""Escape untrusted text for line-oriented command output."""

import re


_TERMINAL_CONTROLS = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]"
)


def terminal_text(value: str) -> str:
    """Escape controls in one report line, preserving ordinary Unicode text.

    The formatter adds its own line breaks after escaping. Bidirectional
    controls and Unicode line separators cannot disguise diagnostic ordering.
    Canonical report values remain untouched for structured consumers.
    """
    return _TERMINAL_CONTROLS.sub(
        lambda match: match[0].encode("unicode_escape").decode("ascii"), value,
    )
