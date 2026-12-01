"""Repository checks of software provenance and source/exchange boundaries.

Package metadata owns the software release. Source selectors, internal exchange
schemas, and the typed Design Explorer review transport carry their purpose and shape
without a software release gate or an independent exchange version.
Public installation commands and documentation must use the canonical
source URL; this checks configuration without contacting the public repository.
"""

from dataclasses import fields
import re
import tomllib

import pytest
from packaging.version import Version

from continuous_assurance.contract_validation.policy_runtime import PolicyBundle
from continuous_assurance.corpus_sources import LoadedSources, SourceSelection
from continuous_assurance.graph_access import GraphQuery
from continuous_assurance.repository_files import software_release
from tools.yaml_loader import load_yaml
from continuous_assurance._tools.visualizers.core import ReviewDocument, ReviewGraph, validate_review_document


pytestmark = [pytest.mark.contract, pytest.mark.checkpoint_baseline]


COMPATIBILITY_COUNTER_FIELDS = {"tooling_version", "contract_version", "schema_version", "version"}


def test_installed_software_release_matches_package_and_lock(repository):
    project = tomllib.loads((repository / "pyproject.toml").read_text())["project"]
    lock = tomllib.loads((repository / "uv.lock").read_text())
    package = next(p for p in lock["package"] if p["name"] == project["name"])
    assert software_release() == package["version"] == str(Version(project["version"]))


def test_public_installation_routes_match_package_source(repository):
    project = tomllib.loads((repository / "pyproject.toml").read_text())["project"]
    source = project["urls"]["Source"]
    assert source == "https://github.com/hirendra-rathor/continuous-assurance"
    installer = source.replace("https://github.com/", "https://raw.githubusercontent.com/") + "/main/install.sh"
    shell = (repository / "install.sh").read_text()
    assert re.findall(r"^    ca_repository=(\S+)$", shell, re.MULTILINE) == [source + ".git"]
    guide = (repository / "docs/install-skills.md").read_text()
    assert set(re.findall(r"https://raw\.githubusercontent\.com/[^\s`]+", guide)) == {installer}
    assert set(re.findall(r"git\+https://github\.com/[^\s'`]+", guide)) == {f"git+{source}.git@main"}


def test_source_selectors_and_policy_bundles_have_no_software_selector():
    for model in (SourceSelection, LoadedSources, PolicyBundle):
        assert "tooling_version" not in {field.name for field in fields(model)}
    assert "tooling_version" not in GraphQuery("snapshot", "select").to_payload()


def test_internal_schemas_have_no_independent_compatibility_counter(repository):
    names = (
        "source-facts", "graph-facts", "validation-result", "corpus-build-result",
        "corpus-snapshot", "graph-query", "graph-result", "lens-query", "lens-result",
        "lens-policy", "policy-suite", "semantic-area-definitions", "snapshot-description",
        "design-explorer-map", "design-explorer-reading", "workspace-service-status",
    )
    for name in names:
        schema = load_yaml(repository / "contracts/continuous-assurance/schemas" / f"{name}.schema.yaml")
        assert not COMPATIBILITY_COUNTER_FIELDS & schema["properties"].keys(), name


def test_typed_review_transport_has_no_independent_compatibility_counter():
    payload = ReviewDocument(id="review", label="Review", graph=ReviewGraph(id="graph")).to_dict()
    validate_review_document(payload)
    assert not COMPATIBILITY_COUNTER_FIELDS & payload.keys()
