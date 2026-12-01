"""Source-layout integration with real committed and local directory readers.

These tests qualify acquisition boundaries and located tree diagnostics; the
standalone layout suite owns the individual grammar and directory operations.
"""

import subprocess

import pytest

from continuous_assurance.corpus_sources.git import GitCheckout
from continuous_assurance.repository_files import LocalFiles
from continuous_assurance.source_layouts import inspect_source_tree, load_layout


@pytest.fixture
def source_tree(tmp_path, repository):
    root = tmp_path / "corpus"
    facet = root / "model/architecture/service/queue.md"
    facet.parent.mkdir(parents=True)
    facet.write_text("# Queue\n")
    (root / "model/corpus-context.yaml").write_text("schema: context\n")
    (root / "model/source.yaml").write_text("schema: source\n")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)
    git("init", "-b", "main")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "Fixture")
    layout = load_layout(repository, repository / "contracts/continuous-assurance/corpus-layout-release-resources.yaml")
    return root, git, layout


def test_committed_inspection_ignores_worktree_members(source_tree):
    root, _, layout = source_tree
    committed = GitCheckout("repo:test", root, "HEAD")
    (root / "model/architecture/service/queue.md").unlink()
    (root / "model/architecture/invalid.txt").write_text("uncommitted")
    result = inspect_source_tree(layout, committed, "model")
    assert result["diagnostics"] == []
    assert next(e for e in result["entries"] if e["role"] == "facet")["captures"]["subject"] == "queue"
    current = inspect_source_tree(layout, LocalFiles("repo:test", root), "model")
    assert {d["code"] for d in current["diagnostics"]} == {"layout.unexpected-entry", "layout.count-invalid"}


@pytest.mark.parametrize("committed", [False, True])
def test_directory_symlinks_use_selected_tree_boundary(source_tree, committed):
    root, git, layout = source_tree
    (root / "model/architecture/alias").symlink_to("service", target_is_directory=True)
    (root / "model/architecture/escape").symlink_to("../../..", target_is_directory=True)
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "Links")
    reader = GitCheckout("repo:test", root, "HEAD") if committed else LocalFiles("repo:test", root)
    result = inspect_source_tree(layout, reader, "model")
    assert [(d["code"], d["path"]) for d in result["diagnostics"]] == [
        ("layout.path-invalid", "model/architecture/escape")]
    assert any(e["path"].endswith("alias/queue.md") for e in result["entries"])


def test_independent_faults_and_unreadable_subtree(source_tree):
    root, _, layout = source_tree
    class Unreadable(LocalFiles):
        def directory_entries(self, path):
            if path == "model/architecture":
                raise OSError("unreadable")
            return super().directory_entries(path)
    (root / "model/extra.txt").write_text("unexpected")
    result = inspect_source_tree(layout, Unreadable("repo:test", root), "model")
    assert {d["code"] for d in result["diagnostics"]} == {"layout.directory-unreadable", "layout.unexpected-entry"}
    assert inspect_source_tree(layout, LocalFiles("repo:test", root), "absent")["diagnostics"][0]["code"] == "layout.root-invalid"


def test_ignored_names_are_pruned_before_links_or_entries_are_inspected(source_tree):
    root, _, layout = source_tree
    layout["tree"]["ignore_basenames"].append("editor-*")
    ignored = root / "model/architecture/editor-drafts"
    ignored.mkdir()
    (ignored / "invalid.txt").write_bytes(b"\xff")
    (root / "model/architecture/service/editor-lock.md").symlink_to("missing-target")

    class Guarded(LocalFiles):
        def entry_info(self, path):
            assert "editor-" not in path, "Ignored entries must not be inspected"
            return super().entry_info(path)

        def directory_entries(self, path):
            assert "editor-" not in path, "Ignored directories must not be traversed"
            return super().directory_entries(path)

    result = inspect_source_tree(layout, Guarded("repo:test", root), "model")
    assert result["diagnostics"] == []
    assert not any("editor-" in entry["path"] for entry in result["entries"])


def test_committed_link_metadata_is_independent_of_worktree_replacement(source_tree, tmp_path):
    from continuous_assurance.repository_files import InputError

    root, git, _ = source_tree
    link = root / "alias"
    link.symlink_to("model/architecture/service", target_is_directory=True)
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "Link")
    reader = GitCheckout("repo:test", root, "HEAD")
    link.unlink()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "queue.md").write_text("Outside content")
    link.symlink_to(outside, target_is_directory=True)
    assert reader.entry_info("alias/queue.md") == ("model/architecture/service/queue.md", "file", True)
    with pytest.raises(InputError):
        reader.read("alias/queue.md")
