"""Semantic kind identities and profile template conventions."""

import re

SLUG = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
VARIABLE_TITLE = "{{source_account_title}}"


def endpoint_node_kind(kind: str) -> str:
    """Classify a qualified predicate endpoint, rejecting other identity shapes."""
    if re.fullmatch(rf"{SLUG}:{SLUG}", kind):
        return "facet"
    if re.fullmatch(rf"{SLUG}:{SLUG}:{SLUG}", kind):
        return "aspect"
    raise ValueError(f"{kind!r} must name a qualified Facet or Aspect kind.")
