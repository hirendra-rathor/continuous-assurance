"""Check version-guide rendering against real layout and package readers.

These component cases use small supplied area packages and the production
schemas to verify drift checks and failure-safe regeneration. Repository
integration separately checks the committed generated guide.
"""

from pathlib import Path
from contextlib import contextmanager
import os
import shutil

import pytest

from continuous_assurance.repository_files import atomic_write
from tools.version_inventory import InventoryError, inventory, main, render


@pytest.fixture
def version_root(repository, tmp_path):
    root = tmp_path / "repository"
    contracts = "contracts/continuous-assurance"
    shutil.copytree(repository / contracts, root / contracts)
    package = root / "modelers/compact"
    shutil.copytree(root / contracts / "examples/corpus/semantic-areas", package / "semantic-areas")
    package.joinpath("modeler.yaml").write_text(
        "schema: https://hirendra-rathor.github.io/continuous-assurance/schema/modeler\nid: compact\nrevision: 37\n")
    (root / "tools").mkdir()
    shutil.copyfile(repository / "tools/version_inventory.template.md", root / "tools/version_inventory.template.md")
    return root


def replace(path: Path, before: str, after: str):
    text = path.read_text()
    assert before in text
    path.write_text(text.replace(before, after))


def test_renders_all_supplied_modelers_and_namespaces_areas(version_root):
    root = version_root
    # Both packages intentionally supply the same local area identities.
    shutil.copytree(root / "modelers/compact", root / "modelers/detailed")
    replace(root / "modelers/detailed/modeler.yaml", "id: compact", "id: detailed")
    reserved = root / "modelers/future"
    reserved.mkdir()
    (reserved / "README.md").write_text("Future package, with no released manifest.\n")
    rendered = render(root)
    assert "| `compact` | `37` |" in rendered
    assert "| `detailed` | `37` |" in rendered
    assert "| `compact` | `area:domain` | `0.2.1` |" in rendered
    assert "| `detailed` | `area:domain` | `0.2.1` |" in rendered
    assert "future" not in rendered
    assert rendered == render(root)
    assert "modelers/compact/semantic-areas/domain/manifest.yaml" in rendered


def test_check_is_read_only_and_template_and_declaration_changes_make_it_stale(version_root, capsys):
    root = version_root
    args = ["--root", str(root)]
    assert main([*args, "--check"]) == 1
    assert not (root / "VERSIONS.md").exists()
    assert main([*args, "--write"]) == 0
    original = (root / "VERSIONS.md").read_bytes()
    modified = (root / "VERSIONS.md").stat().st_mtime_ns
    assert main([*args, "--check"]) == 0
    assert (root / "VERSIONS.md").stat().st_mtime_ns == modified
    replace(root / "tools/version_inventory.template.md", "# Supported versions", "# Available versions")
    assert main([*args, "--check"]) == 1
    assert (root / "VERSIONS.md").read_bytes() == original
    assert main([*args, "--write"]) == 0
    replace(root / "modelers/compact/modeler.yaml", "revision: 37", "revision: 38")
    assert main([*args, "--check"]) == 1
    assert main([*args, "--write"]) == 0
    assert "| `compact` | `38` |" in (root / "VERSIONS.md").read_text()
    assert "stale or missing" in capsys.readouterr().err


@pytest.mark.parametrize("fault", ["missing-package", "linked-package", "duplicate-package", "malformed-package", "missing-area-version", "unsupported-area-layout", "dependency", "receipt-layout", "constants", "template"])
def test_invalid_inputs_preserve_existing_guide(version_root, fault, capsys, monkeypatch):
    root = version_root
    package = root / "modelers/compact"
    area = package / "semantic-areas/architecture/manifest.yaml"
    if fault == "missing-package":
        (package / "modeler.yaml").unlink()
    elif fault == "linked-package":
        package.rename(root / "actual-package")
        package.symlink_to(root / "actual-package", target_is_directory=True)
    elif fault == "duplicate-package":
        shutil.copytree(package, root / "modelers/copy")
    elif fault == "malformed-package":
        (package / "modeler.yaml").write_text("id: [\n")
    elif fault == "missing-area-version":
        replace(area, "version: 0.2.1\n", "")
    elif fault == "unsupported-area-layout":
        replace(area, "layout_version: 0.5.0", "layout_version: 9.0.0")
    elif fault == "dependency":
        replace(area, "target: area:domain", "target: area:missing")
    elif fault == "receipt-layout":
        replace(root / "contracts/continuous-assurance/schemas/model-lifecycle-common.schema.yaml", "corpus_layout: {const: 0.9.0}", "corpus_layout: {const: 9.0.0}")
    elif fault == "constants":
        monkeypatch.setattr("tools.version_inventory.CURRENT_LIFECYCLE_LAYOUT", "9.0.0")
    else:
        replace(root / "tools/version_inventory.template.md", "${area_rows}", "${missing_rows}")
    output = root / "VERSIONS.md"
    output.write_text("Retain the last valid guide.\n")
    for action in ("--check", "--write"):
        assert main(["--root", str(root), action]) == 2
        assert output.read_text() == "Retain the last valid guide.\n"
    assert "Version inventory invalid:" in capsys.readouterr().err


def test_independent_faults_are_reported_together(version_root):
    root = version_root
    package = root / "modelers/compact"
    shutil.copytree(package, root / "modelers/detailed")
    replace(root / "modelers/detailed/modeler.yaml", "id: compact", "id: detailed")
    (package / "modeler.yaml").write_text("id: [\n")
    replace(root / "modelers/detailed/semantic-areas/architecture/manifest.yaml", "target: area:domain", "target: area:missing")
    with pytest.raises(InventoryError) as failure:
        inventory(root)
    assert "compact/modeler.yaml" in str(failure.value)
    assert "area:missing" in str(failure.value)


def test_missing_package_root_is_fatal(version_root):
    shutil.rmtree(version_root / "modelers")
    with pytest.raises(InventoryError, match="Cannot discover supplied modelers"):
        inventory(version_root)


def test_schema_annotations_do_not_change_supported_versions(version_root):
    expected = render(version_root)
    replace(version_root / "contracts/continuous-assurance/schemas/model-lifecycle-common.schema.yaml",
            "corpus_layout: {const: 0.9.0}",
            "corpus_layout: {const: 0.9.0, description: Supported Corpus Layout}")
    assert render(version_root) == expected


def test_failed_staging_write_preserves_existing_guide(version_root, monkeypatch, capsys):
    output = version_root / "VERSIONS.md"
    output.write_bytes(b"Retain this guide.\n")
    fdopen = os.fdopen

    @contextmanager
    def interrupted_write(descriptor, mode):
        with fdopen(descriptor, mode) as stream:
            assert mode == "wb"
            class PartialWrite:
                def write(self, content):
                    stream.write(content[:10])
                    stream.flush()
                    raise OSError("injected partial write")
            yield PartialWrite()

    def fail_staging_write(path, content, **options):
        # Rendering must finish with real source readers before injecting the write fault.
        with monkeypatch.context() as staging:
            staging.setattr(os, "fdopen", interrupted_write)
            atomic_write(path, content, **options)

    monkeypatch.setattr("tools.version_inventory.atomic_write", fail_staging_write)
    assert main(["--root", str(version_root), "--write"]) == 2
    assert output.read_bytes() == b"Retain this guide.\n"
    assert not list(version_root.glob(".#write-*"))
    assert "injected partial write" in capsys.readouterr().err


def test_write_replaces_output_symlink_without_changing_its_target(version_root, tmp_path):
    target = tmp_path / "external.md"
    target.write_bytes(b"External content.\n")
    output = version_root / "VERSIONS.md"
    output.symlink_to(target)
    assert main(["--root", str(version_root), "--write"]) == 0
    assert target.read_bytes() == b"External content.\n"
    assert not output.is_symlink()
    assert output.read_text() == render(version_root)


@pytest.mark.parametrize("damaged", ["template", "guide"])
def test_invalid_utf8_is_reported_without_a_traceback(version_root, damaged, capsys):
    output = version_root / "VERSIONS.md"
    output.write_bytes(b"Retain this guide.\n")
    path = version_root / "tools/version_inventory.template.md" if damaged == "template" else output
    path.write_bytes(b"\xff")
    original = output.read_bytes()
    args = ["--root", str(version_root)]
    assert main([*args, "--check"]) == 2
    assert output.read_bytes() == original
    message = capsys.readouterr().err
    assert "Version inventory invalid:" in message
    assert ("template" if damaged == "template" else "VERSIONS.md") in message
    assert "Traceback" not in message
    if damaged == "template":
        assert main([*args, "--write"]) == 2
        assert output.read_bytes() == original
    else:
        assert main([*args, "--write"]) == 0
        assert main([*args, "--check"]) == 0
