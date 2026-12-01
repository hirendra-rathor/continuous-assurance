"""Project captured corpus identity, governing releases and declared members."""

from __future__ import annotations

from ..source_models import FileSelection


def context_record(context: dict, source: FileSelection) -> dict:
    """Retain every declared member, independently of its query availability."""
    return {
        **({"modeler": dict(context["modeler"])} if "modeler" in context else {}),
        "corpus": context["corpus"],
        "source": source.binding(),
        "perspectives": [
            {key: member.get(key) for key in ("id", "semantic_area", "version")}
            for member in context.get("perspective", [])
        ],
    }
