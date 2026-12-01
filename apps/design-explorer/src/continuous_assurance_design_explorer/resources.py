"""Locate packaged Design Explorer assets separately from corpus and tooling inputs."""

from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parent
RESOURCE_ROOT = PACKAGE_ROOT / "resources"
STATIC_ROOT = PACKAGE_ROOT / "static"
DEFAULT_OPENAPI_CONTRACT = RESOURCE_ROOT / "continuous-assurance-api.openapi.yaml"
DEFINITIONS_OPENAPI_CONTRACT = RESOURCE_ROOT / "semantic-area-definitions.openapi.yaml"
