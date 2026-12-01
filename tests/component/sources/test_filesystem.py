"""Exercise filesystem corpus discovery and capture at the source-loading layer.

Real files and shared schemas verify scope, provenance, containment, shared
capture budgets, and failure aggregation. Integrated compiler and Rego behavior
belongs to test_filesystem_validation.
"""

from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import os

import pytest
import yaml
from tests.toolchain_test_support import shipped_modeler_reference

from continuous_assurance.corpus_sources import (
    FilesystemRepositorySelection, RepositorySelection, SourceSelection, load_sources,
)
from continuous_assurance.corpus_sources.git import GitCheckout, SourceChangedError
from continuous_assurance.source_models import FileSelection


def select(root, **kwargs):
    return SourceSelection((FilesystemRepositorySelection("repo:corpus", root, **kwargs),))


def codes(result):
    return {item["code"] for item in result.diagnostics}


def test_directory_growth_consumes_the_shared_inventory_budget(tmp_path, monkeypatch):
    from continuous_assurance.corpus_sources.filesystem import FilesystemSources
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits, InputError

    (tmp_path / 'first.md').touch()
    budget = CaptureBudget(CaptureLimits(members=2))
    reader = FilesystemSources('repo:corpus', tmp_path, budget=budget)
    inventory = reader._directory_names

    def grow(descriptor):
        names = inventory(descriptor)
        (tmp_path / 'second.md').touch()
        (tmp_path / 'third.md').touch()
        return names

    monkeypatch.setattr(reader, '_directory_names', grow)
    with pytest.raises(InputError) as failure:
        with reader._scan('.') as entries:
            list(entries)
    assert failure.value.code == 'corpus.input-limit-exceeded'
    assert budget.entries == 2


def test_directory_needs_no_git_and_discovery_preserves_order_and_bytes(tmp_path, tooling_root, monkeypatch):
    root = tmp_path / "new corpus"
    root.mkdir()
    (root / "z.md").write_bytes(b"# Last\r\n")
    (root / "My análisis.md").write_bytes(b"# First\n")
    (root / ".gitignore").write_text("*.md\n")
    (root / ".git").mkdir()
    (root / ".git/hidden.md").write_bytes(b"invalid\xff")
    (root / ".#z.md").symlink_to("user@host.1234")
    (root / "._z.md").write_bytes(b"AppleDouble\x00\xff")
    (root / "directory-alias").symlink_to(".", target_is_directory=True)

    def no_git(*args, **kwargs):
        pytest.fail("Filesystem selection must not acquire Git")

    monkeypatch.setattr(GitCheckout, "__init__", no_git)
    result = load_sources(select(root), tooling_root=tooling_root)
    assert result.complete, result.diagnostics
    assert result.repositories == () and result.local_repositories == ("repo:corpus",)
    assert result.inputs["repositories"] == [
        {"id": "repo:corpus", "source": "local-files"},
        {"id": "repo:tooling", "source": "local-files"},
    ]
    assert [(item.source.path, item.content) for item in result.files] == [
        ("My análisis.md", b"# First\n"), ("z.md", b"# Last\r\n"),
    ]


def test_current_files_include_staged_unstaged_and_untracked_edits(git_repository, tooling_root):
    root, git = git_repository
    revision = git("rev-parse", "HEAD")
    (root / "first.md").write_text("# Staged\n")
    git("add", "first.md")
    (root / "first.md").write_text("# Current unstaged bytes\n")
    (root / "second.md").unlink()
    (root / "new.md").write_text("# New\n")
    before = git("status", "--porcelain"), git("diff", "--cached"), git("diff")
    current = load_sources(select(root), tooling_root=tooling_root)
    with pytest.raises(SourceChangedError):
        load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)
    assert current.complete
    assert [item.source.path for item in current.files] == ["first.md", "new.md"]
    assert current.files[0].content == b"# Current unstaged bytes\n"
    assert git("rev-parse", "HEAD") == revision
    assert before == (git("status", "--porcelain"), git("diff", "--cached"), git("diff"))


@pytest.mark.parametrize("git_marker", ["file", "directory"])
def test_system_scope_controls_dependency_and_nested_checkout_selection(tmp_path, tooling_root, git_marker):
    system = tmp_path / "system"
    system.mkdir()
    examples = tooling_root / "contracts/continuous-assurance/examples/model-workspace"
    context = yaml.safe_load((examples / "context.yaml").read_text())
    context["modeler"] = shipped_modeler_reference()
    (system / "corpus-context.yaml").write_text(yaml.safe_dump(context))
    (system / "source.yaml").write_bytes((examples / "source.yaml").read_bytes())
    (system / "example/item").mkdir(parents=True)
    (system / "example/item/facet.md").write_text("# Authored\n")
    nested = system / "example/nested"
    nested.mkdir()
    if git_marker == "file":
        (nested / ".git").write_text("gitdir: elsewhere\n")
    else:
        (nested / ".git").mkdir()
        (nested / ".git/internal.md").write_text("not corpus")
    (nested / "facet.md").write_text("# Nested checkout\n")
    for directory in ("node_modules", ".venv"):
        (tmp_path / directory).mkdir()
        (tmp_path / directory / "README.md").write_text("# Dependency\n")
    whole = load_sources(select(tmp_path), tooling_root=tooling_root)
    assert whole.complete
    assert len(whole.corpus_files) == 4
    scoped = load_sources(replace(select(tmp_path), systems=(
        FileSelection("repo:corpus", "system/corpus-context.yaml"),
    )), tooling_root=tooling_root)
    assert scoped.complete, scoped.diagnostics
    assert [source.path for source in scoped.corpus_files] == ["system/example/item/facet.md", "system/example/nested/facet.md"]


def test_mixed_selection_retains_each_input_origin(git_repository, tooling_root):
    root, git = git_repository
    selection = SourceSelection((
        RepositorySelection("repo:committed", root, files=("first.md",)),
        FilesystemRepositorySelection("repo:current", root, files=("first.md",)),
    ))
    result = load_sources(selection, tooling_root=tooling_root)
    assert result.complete
    assert result.inputs["repositories"] == [
        {"id": "repo:committed", "revision": git("rev-parse", "HEAD")},
        {"id": "repo:current", "source": "local-files"},
        {"id": "repo:tooling", "source": "local-files"},
    ]
    assert [(item.source.repository, item.content) for item in result.files] == [
        ("repo:committed", b"# First\r\n\r\nCommitted text.\r\n"),
        ("repo:current", b"# First\r\n\r\nCommitted text.\r\n"),
    ]


@pytest.mark.parametrize("kind", ["absent", "file"])
def test_unusable_directory_is_a_prerequisite_failure(tmp_path, tooling_root, kind):
    root = tmp_path / "corpus"
    if kind == "file":
        root.write_text("not a directory")
    result = load_sources(select(root), tooling_root=tooling_root)
    assert "corpus.repository-unavailable" in codes(result)
    assert result.files == () and result.local_repositories == ()


@pytest.mark.parametrize("target", ["../outside.md", "/outside.md", "bad.md", "missing.md"])
def test_bad_link_and_missing_file_retain_usable_sibling(tmp_path, tooling_root, target):
    (tmp_path / "good.md").write_text("# Good")
    (tmp_path / "bad.md").symlink_to(target)
    result = load_sources(select(tmp_path, files=("good.md", "bad.md", "absent.md")), tooling_root=tooling_root)
    assert not result.complete
    assert "corpus.source-unavailable" in codes(result)
    expected = "corpus.source-unavailable" if target == "missing.md" else "corpus.input-path-invalid"
    assert any(d["code"] == expected and d["location"]["path"] == "bad.md" for d in result.diagnostics)
    assert result.corpus_files == (FileSelection("repo:corpus", "good.md"),)
    assert len(result.diagnostics) == 2
    assert all("repo:corpus:" in d["message"] for d in result.diagnostics)


def test_in_root_alias_retains_evidence_and_duplicate_explicit_selection_fails(tmp_path, tooling_root):
    (tmp_path / "target.md").write_text("# Target")
    (tmp_path / "alias.md").symlink_to("target.md")
    result = load_sources(select(tmp_path, files=("alias.md",)), tooling_root=tooling_root)
    assert result.complete
    assert result.corpus_files == (FileSelection("repo:corpus", "target.md"),)
    assert result.files[0].content == b"target.md" and result.files[0].roles == {"symlink"}
    duplicate = load_sources(select(tmp_path, files=("alias.md", "target.md")), tooling_root=tooling_root)
    assert codes(duplicate) == {"corpus.input-selection-invalid"}


@pytest.mark.parametrize("actual,alias", [("target.md", "Target.md"), ("cafe\u0301.md", "café.md")], ids=["case", "unicode"])
def test_alias_spelling_does_not_duplicate_a_capture(tmp_path, tooling_root, actual, alias):
    (tmp_path / actual).write_text("# Target\n")
    if not (tmp_path / alias).exists():
        pytest.skip("Requires a filesystem that aliases these file spellings")
    (tmp_path / "alias.md").symlink_to(alias)
    result = load_sources(select(tmp_path, files=("alias.md", actual)), tooling_root=tooling_root)
    assert codes(result) == {"corpus.input-path-invalid"}
    assert [item.source.path for item in result.files] == [actual]


def test_nonregular_markdown_is_diagnosed_without_reading_it(tmp_path, tooling_root):
    os.mkfifo(tmp_path / "pipe.md")
    (tmp_path / "good.md").write_text("# Good")
    result = load_sources(select(tmp_path), tooling_root=tooling_root)
    assert codes(result) == {"corpus.source-unavailable"}
    assert result.corpus_files == (FileSelection("repo:corpus", "good.md"),)


@pytest.mark.parametrize("root_failure", [False, True])
def test_scan_failures_are_reported_without_hiding_usable_siblings(tmp_path, tooling_root, monkeypatch, root_failure):
    (tmp_path / "good.md").write_text("# Good")
    denied = tmp_path if root_failure else tmp_path / "unreadable"
    if not root_failure:
        denied.mkdir()
    original = os.scandir

    def scan(path):
        if (os.path.samestat(os.fstat(path), denied.stat()) if isinstance(path, int) else Path(path) == denied):
            raise PermissionError("unreadable directory")
        return original(path)

    monkeypatch.setattr(os, "scandir", scan)
    result = load_sources(select(tmp_path), tooling_root=tooling_root)
    assert "corpus.source-unavailable" in codes(result)
    assert len(result.corpus_files) == (0 if root_failure else 1)
    assert all("location" not in d for d in result.diagnostics)
    assert any("repo:corpus:" in d["message"] for d in result.diagnostics)


def test_entry_inspection_failure_is_reported_without_hiding_usable_sibling(tmp_path, tooling_root, monkeypatch):
    (tmp_path / "good.md").write_text("# Good")
    original = os.scandir

    def unreadable(**kwargs):
        raise PermissionError("cannot inspect entry")

    @contextmanager
    def scan(path):
        with original(path) as entries:
            members = list(entries)
        yield iter([*members, SimpleNamespace(name="unknown", is_dir=unreadable)])

    monkeypatch.setattr(os, "scandir", scan)
    result = load_sources(select(tmp_path), tooling_root=tooling_root)
    assert codes(result) == {"corpus.source-unavailable"}
    assert result.corpus_files == (FileSelection("repo:corpus", "good.md"),)
    assert "repo:corpus:'unknown'" in result.diagnostics[0]["message"]
    assert "location" not in result.diagnostics[0]


def test_selection_rejects_reserved_and_duplicate_identities(tmp_path, tooling_root):
    (tmp_path / "good.md").write_text("# Good")
    request = select(tmp_path)
    for repositories in (
        (FilesystemRepositorySelection("repo:tooling", tmp_path),),
        (*request.repositories, RepositorySelection("repo:corpus", tmp_path)),
    ):
        result = load_sources(replace(request, repositories=repositories), tooling_root=tooling_root)
        assert codes(result) == {"corpus.input-selection-invalid"}
        assert not result.files


@pytest.mark.parametrize("kind", ["directory", "markdown", "unrelated"])
def test_discovery_path_grammar_applies_to_markdown_and_traversed_directories(tmp_path, tooling_root, kind):
    (tmp_path / "good.md").write_text("# Good")
    path = tmp_path / ("invalid\\name.md" if kind == "markdown" else "invalid\\name.txt")
    if kind == "directory":
        path.mkdir()
        (path / "inside.md").write_text("# Unrepresentable path")
    else:
        path.write_text("unused")
    result = load_sources(select(tmp_path), tooling_root=tooling_root)
    assert codes(result) == (set() if kind == "unrelated" else {"corpus.input-path-invalid"})
    assert result.corpus_files == (FileSelection("repo:corpus", "good.md"),)
    # The diagnostic cannot put an unrepresentable path into a source location.
    assert all("location" not in error for error in result.diagnostics)


@pytest.mark.parametrize('total,complete', [(6, True), (5, False)])
def test_combined_source_capture_shares_one_byte_budget(tmp_path, tooling_root, monkeypatch, total, complete):
    from continuous_assurance.corpus_sources import loading
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits
    from continuous_assurance.source_capture import SourceCapture

    repositories = []
    for name in ('one', 'two'):
        root = tmp_path / name
        root.mkdir()
        (root / 'a.md').write_bytes(b'# a')
        repositories.append(FilesystemRepositorySelection('repo:' + name, root))
    budget = CaptureBudget(CaptureLimits(file_bytes=3, total_bytes=total, members=20))
    monkeypatch.setattr(loading, 'SourceCapture', lambda readers: SourceCapture(readers, budget=budget))
    result = load_sources(SourceSelection(tuple(repositories)), tooling_root=tooling_root)
    assert result.complete == complete
    assert len(result.documents) == (2 if complete else 1)
    assert codes(result) == (set() if complete else {'corpus.input-limit-exceeded'})
    assert budget.bytes == (6 if complete else 3)



def test_supporting_text_cannot_bypass_the_capture_bound(tmp_path, tooling_root):
    from continuous_assurance.repository_files import DEFAULT_CAPTURE_LIMITS

    (tmp_path / 'safe.md').write_bytes(b'# Safe')
    with (tmp_path / 'supplement.txt').open('wb') as stream:
        stream.truncate(DEFAULT_CAPTURE_LIMITS.file_bytes + 1)
    selection = replace(select(tmp_path), supporting=(FileSelection('repo:corpus', 'supplement.txt'),))
    result = load_sources(selection, tooling_root=tooling_root)
    assert codes(result) == {'corpus.input-limit-exceeded'}
    assert not result.complete and [c.source.path for c in result.documents] == ['safe.md']



def test_excessive_explicit_selection_stops_before_acquiring_readers(tmp_path, tooling_root, monkeypatch):
    from continuous_assurance.corpus_sources import loading
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits
    from continuous_assurance.source_capture import SourceCapture

    budget = CaptureBudget(CaptureLimits(members=2))
    monkeypatch.setattr(loading, 'SourceCapture', lambda readers: SourceCapture(readers, budget=budget))
    monkeypatch.setattr(loading, 'FilesystemSources', lambda *a, **k: pytest.fail('Selection exceeded its prerequisite bound'))
    result = load_sources(select(tmp_path, files=('a.md', 'b.md', 'c.md')), tooling_root=tooling_root)
    assert codes(result) == {'corpus.input-limit-exceeded'} and not result.files


def test_repeated_discovery_charges_cached_inventory(tmp_path):
    from continuous_assurance.corpus_sources.filesystem import FilesystemSources
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits

    (tmp_path / "one.md").touch()
    budget = CaptureBudget(CaptureLimits(members=3))
    reader = FilesystemSources("r", tmp_path, budget=budget)
    for _ in range(2):
        paths, diagnostics = reader.markdown_paths((Path("."),))
        assert paths == ("one.md",) and not diagnostics
    paths, diagnostics = reader.markdown_paths((Path("."),))
    assert not paths and {d["code"] for d in diagnostics} == {"corpus.input-limit-exceeded"}
    assert budget.entries == 3
