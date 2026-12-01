"""Share the packaged Semantic Area order across Design Explorer browsing surfaces."""

from functools import cache

from continuous_assurance.yaml_loader import load_yaml
from .resources import RESOURCE_ROOT


@cache
def semantic_area_order():
    return tuple(item["id"] for item in load_yaml(RESOURCE_ROOT / "semantic-sources.yaml")["areas"])


def semantic_area_sort_key(identity):
    order = semantic_area_order()
    return (order.index(identity) if identity in order else len(order), identity)
