"""Locate shipped modeler revisions and copy runtime resources for shared and application tests.

These fixtures supply their own schemas and area assets. Copying the runtime
and binding its resource package keeps subprocesses independent of the editable
installation in the live checkout.
"""

from pathlib import Path
import shutil

import pytest

from continuous_assurance.yaml_loader import load_yaml


@pytest.fixture
def repository():
    return Path(__file__).resolve().parents[1]


def shipped_modeler_reference(modeler="compact"):
    """Return the expected reference for a shipped package or an unmodified test copy."""
    package = Path(__file__).resolve().parents[1] / "modelers" / modeler
    manifest = load_yaml(package / "modeler.yaml")
    return {"id": modeler, "revision": manifest["revision"]}


def copy_layouts(repository, destination):
    """Supply the software's distributed layout definitions beside test schemas."""
    root = destination / "contracts/continuous-assurance"
    root.mkdir(parents=True, exist_ok=True)
    for name in ("corpus-layout-release-resources.yaml", "semantic-area-layout-labels.yaml"):
        shutil.copyfile(repository / "contracts/continuous-assurance" / name, root / name)


def copy_toolchain(repository, destination):
    copy_layouts(repository, destination)
    shutil.copytree(
        repository / "src/continuous_assurance",
        destination / "src/continuous_assurance",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    # The fixture's contracts stay at destination/contracts. Give its copied
    # code a concrete package pointing there, ahead of editable import hooks.
    resources = destination / "src/continuous_assurance_resources"
    resources.mkdir()
    (resources / "__init__.py").write_text(
        "from pathlib import Path\n"
        "__path__ = [str(Path(__file__).resolve().parents[2])]\n"
    )
    (destination / "tools").mkdir()
    for name in ("__init__.py", "schema_uris.py", "validate_schemas.py", "yaml_loader.py", "skill_packages.py"):
        shutil.copyfile(repository / "tools" / name, destination / "tools" / name)
