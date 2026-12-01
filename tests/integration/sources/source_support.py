"""Supply disposable Git repositories and local tooling trees for source-loader checks."""

import subprocess
import shutil

import pytest
from tests.toolchain_test_support import copy_layouts


@pytest.fixture
def git_repository(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()

    def git(*args):
        return (
            subprocess.check_output(
                ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
                stderr=subprocess.PIPE,
            )
            .decode()
            .strip()
        )

    git("init", "-b", "main")
    git("config", "user.name", "Corpus Test")
    git("config", "user.email", "corpus@example.invalid")
    (root / "first.md").write_bytes(b"# First\r\n\r\nCommitted text.\r\n")
    (root / "second.md").write_text("# Second\n")
    git("add", ".")
    git("commit", "-m", "Fixture")
    return root, git


@pytest.fixture
def local_tooling(tmp_path, tooling_root):
    root = tmp_path / "tooling"
    copy_layouts(tooling_root, root)
    directory = "contracts/continuous-assurance/schemas"
    shutil.copytree(tooling_root / directory, root / directory)
    return root


@pytest.fixture
def install_area(tooling_root):
    def install(root, name):
        source = (
            tooling_root
            / "contracts/continuous-assurance/examples/corpus/semantic-areas"
            / name
        )
        shutil.copytree(source, root / "semantic-areas" / name)
        shutil.copyfile(source.parent / "example-fields.profile.md", root / "semantic-areas/example-fields.profile.md")
        return f"area:{name}"

    return install
