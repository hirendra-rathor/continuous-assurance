"""Integration checks for the public marketplace and skills-only plugin ZIP.

The builder reads a disposable Git checkout. These tests compare the files a
Git installer receives with the ZIP and the local marketplace used for trials.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

import pytest

from tests.contract_test_support import initialize_git_repository, run_git


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = Path("plugins/continuous-assurance")
CATALOG = Path(".claude-plugin/marketplace.json")


@pytest.fixture
def checkout(tmp_path):
    inputs = run_git(ROOT, "ls-files", "-z", "--", ".gitattributes", "LICENSE", "Makefile",
                     "scripts/build_plugin.py", str(CATALOG), str(PACKAGE))
    for name in filter(None, inputs.split("\0")):
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    initialize_git_repository(tmp_path)
    return tmp_path


def build(checkout):
    return subprocess.run([sys.executable, "scripts/build_plugin.py"], cwd=checkout,
                          capture_output=True, text=True, timeout=30)


def test_zip_and_local_trial_match_the_git_marketplace(checkout):
    result = build(checkout)
    assert result.returncode == 0, result.stderr
    catalog = json.loads((checkout / CATALOG).read_bytes())
    assert catalog["name"] == "continuous-assurance-plugins"
    entry, = catalog["plugins"]
    assert (entry["name"], entry["source"]) == ("continuous-assurance", "./plugins/continuous-assurance")
    plugin = checkout / entry["source"]
    version = json.loads((plugin / ".claude-plugin/plugin.json").read_bytes())["version"]
    expected = {p.relative_to(plugin).as_posix(): p.read_bytes() for p in plugin.rglob("*") if p.is_file()}
    assert {p.name for p in (plugin / "skills").iterdir()} == {"design-proposal", "explore-design"}

    trial = checkout / "dist/marketplace"
    assert (trial / CATALOG).read_bytes() == (checkout / CATALOG).read_bytes()
    with ZipFile(checkout / f"dist/continuous-assurance-plugin-{version}.zip") as archive:
        assert archive.namelist() == sorted(expected)
        for path, content in expected.items():
            assert archive.read(path) == (trial / entry["source"] / path).read_bytes() == content


@pytest.mark.parametrize(("path", "content", "diagnostic"), [
    (CATALOG, {"name": "continuous-assurance-plugins", "plugins": [
        {"name": "continuous-assurance", "source": "./distribution"},
    ]}, "must list only continuous-assurance from ./plugins/continuous-assurance"),
    (PACKAGE / "plugin.json", {"name": "other"}, "must match the portable metadata"),
    (PACKAGE / ".mcp.json", {"mcpServers": {}}, "Unexpected file in the skills-only plugin: .mcp.json"),
    (PACKAGE / "README.md", None, "Missing plugin files: README.md"),
])
def test_inconsistent_publication_fails_before_writing_outputs(checkout, path, content, diagnostic):
    if content is None:
        (checkout / path).unlink()
    else:
        (checkout / path).write_text(json.dumps(content))
    run_git(checkout, "add", "--", str(path))
    run_git(checkout, "commit", "-m", "Change a publication input")
    result = build(checkout)
    assert result.returncode != 0
    assert diagnostic in result.stderr
    assert not (checkout / "dist").exists()
