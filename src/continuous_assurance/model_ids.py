"""Graph addresses within the single model selected for a source repository."""

MODELED_SYSTEM_ID = "model:system"


def perspective_id(area: str) -> str:
    """Address the instance of a Semantic Area within the selected model."""
    return "perspective:" + area.removeprefix("area:")
