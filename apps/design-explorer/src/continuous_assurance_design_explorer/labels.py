"""Display structural slugs without changing authored labels or graph identities."""

import re


def structural_label(value: str) -> str:
    """Use sentence case for lowercase names; preserve other authored spelling."""
    if re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", value):
        return value.replace("-", " ").capitalize()
    return value
