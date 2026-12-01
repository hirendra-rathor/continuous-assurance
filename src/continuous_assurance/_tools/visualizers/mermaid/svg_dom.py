"""Shared XML helpers for Mermaid SVG adapters."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET


_TRANSLATE = re.compile(
    r"translate\(\s*(-?\d+(?:\.\d+)?)"
    r"(?:[\s,]+(-?\d+(?:\.\d+)?))?\s*\)"
)


def translation(value: str, *, single: bool = False) -> dict[str, float] | None:
    """Read the first translation, or require one complete transform when single."""

    match = _TRANSLATE.fullmatch(value.strip()) if single else _TRANSLATE.search(value)
    if not match:
        return None
    return {"x": float(match.group(1)), "y": float(match.group(2) or 0)}


def descendant_with_class(
    element: ET.Element,
    class_name: str,
) -> ET.Element | None:
    """Return the first descendant carrying ``class_name``."""

    return next(
        (
            descendant
            for descendant in element.iter()
            if class_name in class_tokens(descendant)
        ),
        None,
    )


def element_text(element: ET.Element | None) -> str:
    """Flatten rendered SVG text while preserving visible line breaks."""

    if element is None:
        return ""
    parts: list[str] = []

    def visit(current: ET.Element) -> None:
        if current.text:
            parts.append(current.text)
        if local_name(current.tag) == "br":
            parts.append(" · ")
        for child in current:
            visit(child)
            if child.tail:
                parts.append(child.tail)

    visit(element)
    return " ".join("".join(parts).split())


def class_tokens(element: ET.Element) -> set[str]:
    """Return an SVG element's whitespace-delimited CSS classes."""

    return set(element.get("class", "").split())


def local_name(name: str) -> str:
    """Remove an XML namespace from an element or attribute name."""

    return name.rpartition("}")[2]
