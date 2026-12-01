"""Repository-source integration checks use local areas and policies without Git.

Real area manifests and schemas exercise capture, dependency diagnostics, and
retention of independent assets; policy execution remains in the integrity suite.
"""

from pathlib import Path
import shutil
import pytest
from tests.toolchain_test_support import copy_layouts

from continuous_assurance import repository_git
from continuous_assurance.repository_sources.areas import load_areas
from continuous_assurance.repository_sources.policies import capture_policy_suite
from continuous_assurance.repository_files import TOOLING_REPOSITORY, AREA_REPOSITORY, ToolingFiles
from continuous_assurance.source_capture import SourceCapture

ROOT = Path(__file__).resolve().parents[3]


def tooling(tmp_path):
    copy_layouts(ROOT, tmp_path)
    for directory in (
        "contracts/continuous-assurance/schemas",
        "contracts/continuous-assurance/validation-policy",
    ):
        shutil.copytree(ROOT / directory, tmp_path / directory)
    shutil.copytree(ROOT / "modelers/compact/semantic-areas", tmp_path / "semantic-areas")
    return tmp_path


def test_area_capture_has_no_corpus_or_git_prerequisite(tmp_path, monkeypatch):
    root = tooling(tmp_path)

    def reject_git():
        pytest.fail("Loading local area definitions must not look up Git")

    monkeypatch.setattr(repository_git, "git_executable", reject_git)
    captured = load_areas(root / "semantic-areas", tooling_root=root)
    assert captured.complete
    assert len(captured.areas) == 6
    assert all(item.source.repository == AREA_REPOSITORY for item in captured.files)
    assert not any("corpus" in item.roles for item in captured.files)


def test_independent_assets_survive_missing_members_and_dependencies(tmp_path):
    root = tooling(tmp_path)
    (root / "semantic-areas/architecture/semantic-model.md").unlink()
    captured = load_areas(root / "semantic-areas", tooling_root=root)
    assert not captured.complete
    assert {d["code"] for d in captured.diagnostics} == {
        "corpus.source-unavailable",
        "corpus.area-selection-invalid",
    }
    assert any(
        "state-management/semantic-model.md" in item.source.path
        for item in captured.documents
    )
    assert any("profile" in item.roles for item in captured.files)


def test_shared_policy_suite_is_a_repository_capture(tmp_path):
    root = tooling(tmp_path)
    capture = SourceCapture({TOOLING_REPOSITORY: ToolingFiles(root)})
    suite, errors = capture_policy_suite(root, capture.capture, capture.captures)
    assert not errors and not capture.diagnostics
    assert suite is not None and suite.members
    assert all(item.source.repository == TOOLING_REPOSITORY for item in capture.files)
    assert not any("corpus" in item.roles for item in capture.files)


@pytest.mark.parametrize("aliased_spelling", [False, True])
def test_duplicate_members_identify_the_area_for_availability(tmp_path, aliased_spelling):
    import yaml

    root = tooling(tmp_path)
    area = root / "semantic-areas/architecture"
    path = area / "manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    first = manifest["templates"][0]
    name = Path(first["path"]).name
    if aliased_spelling:
        name = name.upper()
        if not (area / "representation-profile" / name).exists():
            pytest.skip("Requires a case-insensitive filesystem")
    (area / "representation-profile/alias.template.md").symlink_to(name)
    manifest["templates"].append({**first, "path": "representation-profile/alias.template.md"})
    path.write_text(yaml.safe_dump(manifest, sort_keys=False))
    captured = load_areas(root / "semantic-areas", tooling_root=root)
    if aliased_spelling:
        assert "corpus.input-path-invalid" in {d["code"] for d in captured.diagnostics}
        assert not any(item.source.path.endswith(name) for item in captured.files)
        return
    fault = next(
        d for d in captured.diagnostics if d["code"] == "corpus.member-duplicate"
    )
    assert fault["subject"] == "area:architecture"


def test_external_manifest_aliases_fail_before_schema_expansion(tmp_path, monkeypatch):
    from continuous_assurance.repository_sources import areas

    root = tooling(tmp_path)
    manifest = root / 'semantic-areas/architecture/manifest.yaml'
    manifest.write_text('a: &a [x]\nb: &b [*a, *a]\nc: [*b, *b]\n')
    validate = areas.validate_payload

    def checked(repository, name, payload, **kwargs):
        assert 'a' not in payload, 'Aliased manifest reached schema validation'
        return validate(repository, name, payload, **kwargs)

    monkeypatch.setattr(areas, 'validate_payload', checked)
    captured = load_areas(root / 'semantic-areas', tooling_root=root)
    assert not captured.complete
    assert any(d['code'] == 'corpus.manifest-unreadable' and 'aliases' in d['message']
               for d in captured.diagnostics)
    assert any(a.id == 'area:domain' for a in captured.areas)
