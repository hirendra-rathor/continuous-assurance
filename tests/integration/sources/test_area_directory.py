"""Exercise whole-directory area acquisition with real schemas and local files.

These integration checks isolate discovery, release supply, and package safety.
The corpus integration suites own interpretation and policy evaluation.
"""

from pathlib import Path
import shutil

import pytest
import yaml

from continuous_assurance.repository_files import AREA_REPOSITORY, LocalFiles
from continuous_assurance.repository_sources import load_areas
from tests.toolchain_test_support import copy_layouts

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def area_set(tmp_path):
    source = ROOT / "contracts/continuous-assurance/examples/corpus/semantic-areas"
    target = tmp_path / "selected"
    shutil.copytree(source, target)
    return target


def test_selected_set_is_independent_of_bundled_area_releases(area_set, tmp_path):
    first = load_areas(area_set, tooling_root=ROOT)
    software = tmp_path / "software"
    copy_layouts(ROOT, software)
    schemas = "contracts/continuous-assurance/schemas"
    shutil.copytree(ROOT / schemas, software / schemas)
    # This installation has a different bundled set. An explicit selection
    # still supplies its own manifests, dependencies, and every member role.
    shutil.copytree(ROOT / "modelers/compact/semantic-areas", software / "semantic-areas")
    second = load_areas(area_set, tooling_root=software)
    assert first.complete and first == second
    assert {a.version for a in first.areas} == {"0.2.1"}
    assert {f.source.repository for f in first.files} == {AREA_REPOSITORY}
    assert {"manifest", "model", "profile", "templates", "policies", "policy_tests"} <= {
        role for f in first.files for role in f.roles
    }
    assert all(a.binding()["layout_version"] == "0.5.0" for a in first.areas)
    assert all(f.content == (area_set / f.source.path).read_bytes() for f in first.files)


@pytest.mark.parametrize("fault", ["missing", "file", "empty"])
def test_unusable_set_has_a_directory_diagnostic(tmp_path, fault):
    root = tmp_path / "areas"
    if fault == "file":
        root.write_text("not a directory")
    elif fault == "empty":
        root.mkdir()
    result = load_areas(root, tooling_root=ROOT)
    assert not result.complete and not result.files and not result.areas
    assert result.diagnostics[0]["code"] == (
        "corpus.area-selection-invalid" if fault == "empty" else "corpus.source-unavailable"
    )


def test_listing_failure_stops_before_member_reads(area_set, monkeypatch):
    def unavailable(*args):
        raise PermissionError("directory unavailable")

    monkeypatch.setattr(LocalFiles, "directory_entries", unavailable)
    result = load_areas(area_set, tooling_root=ROOT)
    assert not result.files and not result.areas
    assert result.diagnostics[0]["code"] == "corpus.source-unavailable"


@pytest.mark.parametrize("fault", ["unsupported-layout", "missing-manifest", "alias", "escape"])
def test_independent_packages_survive_discovery_faults(area_set, fault):
    package = area_set / "architecture"
    manifest = package / "manifest.yaml"
    if fault == "unsupported-layout":
        value = yaml.safe_load(manifest.read_text())
        value["layout_version"] = "9.0.0"
        manifest.write_text(yaml.safe_dump(value))
    elif fault == "missing-manifest":
        manifest.unlink()
    elif fault == "alias":
        (area_set / "alias").symlink_to("architecture", target_is_directory=True)
    else:
        manifest.unlink()
        manifest.symlink_to("../domain/manifest.yaml")
    result = load_areas(area_set, tooling_root=ROOT)
    assert not result.complete
    assert any(a.id == "area:domain" for a in result.areas)
    assert any(d.get("location", {}).get("repository") == AREA_REPOSITORY for d in result.diagnostics)
    if fault != "alias":
        assert not any("architecture/representation-profile/" in f.source.path for f in result.files)
    expected = {"missing-manifest": "corpus.source-unavailable", "escape": "corpus.member-outside-package"}
    assert expected.get(fault, "corpus.area-selection-invalid") in {d["code"] for d in result.diagnostics}


def test_area_origin_cannot_claim_a_checkout_commit():
    from continuous_assurance.contract_validation.schemas import validate_payload

    value = {"repositories": [{"id": AREA_REPOSITORY, "source": "local-files"}],
             "files": [], "areas": [], "registries": []}
    assert validate_payload(ROOT, "corpus-common", value, definition="inputs") == []
    value["repositories"] = [{"id": AREA_REPOSITORY, "revision": "a" * 40}]
    assert validate_payload(ROOT, "corpus-common", value, definition="inputs")
