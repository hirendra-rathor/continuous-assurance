"""Definition navigation retained independently of model instance discovery."""

from .features.semantic_areas.catalog import build_definition_catalog

SEMANTIC_ROUTE = "/semantic-model/"
SEMANTIC_AREAS_ROUTE = "/semantic-areas/"
SEMANTIC_AREA_EXPLORER_ROUTE = "/semantic-areas/explorer/"


def build_semantic_area_catalog(config):
    return build_definition_catalog(config)
