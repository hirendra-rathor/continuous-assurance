"""Exercise loader discovery boundaries with real temporary Git repositories.

These source-layer tests verify that rejected system selections never broaden
Markdown discovery, retain usable siblings, and explain path, name, and duplicate faults.
Context decoding and policy execution belong to the integration suites.
"""

from dataclasses import replace

import pytest
import yaml
from tests.toolchain_test_support import shipped_modeler_reference

from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import (
    FilesystemRepositorySelection,
    RepositorySelection,
    SourceSelection,
    load_sources,
)


def write_context(directory):
    """Write current metadata while leaving semantic decoding to its owning suites."""
    context = {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/corpus-context",
               "layout_version": "0.9.0", "modeler": shipped_modeler_reference(),
               "documents": []}
    (directory / "corpus-context.yaml").write_text(yaml.safe_dump(context))
    (directory / "source.yaml").write_text(yaml.safe_dump({
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/model-source",
        "repository": [{"id": "repo:corpus", "name": "corpus", "title": "Corpus"}],
        "binding": {"repository": "repo:corpus", "scope": ".", "construction_source": {"kind": "non-git"}}}))
    (directory / "source-references.yaml").write_text(yaml.safe_dump({
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-references",
        "source_reference": []}))


@pytest.mark.parametrize("fault", ["missing", "symlink", "wrong-name", "noncanonical"])
@pytest.mark.parametrize("selection_type", [RepositorySelection, FilesystemRepositorySelection])
def test_uncapturable_system_never_selects_unrelated_markdown(git_repository, tooling_root, fault, selection_type):
    root, git = git_repository
    (root / "valid/example/item").mkdir(parents=True)
    write_context(root / "valid")
    (root / "valid/example/item/selected.md").write_text("# Selected")
    (root / "invalid").mkdir()
    if fault == "symlink":
        (root / "invalid/corpus-context.yaml").symlink_to("../valid/corpus-context.yaml")
    path = f"invalid/{'context.yaml' if fault == 'wrong-name' else 'corpus-context.yaml'}"
    if fault == "noncanonical":
        path = "./valid/corpus-context.yaml"
    git("add", ".")
    git("commit", "-m", "Scoped files")
    selection = SourceSelection(
        (selection_type("repo:corpus", root),),
        systems=(FileSelection("repo:corpus", path),),
    )
    failed = load_sources(selection, tooling_root=tooling_root)
    assert failed.corpus_files == ()
    assert failed.systems == ()
    assert not failed.complete and failed.diagnostics
    if fault in {"wrong-name", "noncanonical"}:
        error, = failed.diagnostics
        if fault == "noncanonical":
            assert error["code"] == "corpus.input-path-invalid"
            assert repr(path) in error["message"]
            assert "location" not in error
        else:
            assert error["code"] == "corpus.context-invalid"
            assert error["message"] == "A selected system context must be named corpus-context.yaml."
            assert error["location"]["path"] == path
    mixed = load_sources(replace(selection, systems=(
        *selection.systems, FileSelection("repo:corpus", "valid/corpus-context.yaml"),
    )), tooling_root=tooling_root)
    assert mixed.corpus_files == ()
    assert mixed.systems == ()
    assert not mixed.complete


@pytest.mark.parametrize("selection_type", [RepositorySelection, FilesystemRepositorySelection])
def test_repeated_context_is_rejected_before_capture(git_repository, tooling_root, selection_type):
    root, git = git_repository
    (root / "valid/example/item").mkdir(parents=True)
    (root / "valid/example/item/selected.md").write_text("# Selected\n")
    write_context(root / "valid")
    git("add", ".")
    git("commit", "-m", "Repeated system selection")
    source = FileSelection("repo:corpus", "valid/corpus-context.yaml")
    loaded = load_sources(SourceSelection(
        (selection_type("repo:corpus", root),), systems=(source, source),
    ), tooling_root=tooling_root)
    error, = loaded.diagnostics
    assert error["code"] == "corpus.input-selection-invalid"
    assert loaded.systems == ()
    assert loaded.corpus_files == ()
    assert not loaded.complete


def test_two_contexts_in_one_repository_are_rejected(git_repository, tooling_root):
    root, git = git_repository
    for name in ("first", "second"):
        directory = root / name
        (directory / "example/item").mkdir(parents=True)
        (directory / "example/item/selected.md").write_text("# Selected\n")
        write_context(directory)
    git("add", ".")
    git("commit", "-m", "Two model contexts")
    loaded = load_sources(SourceSelection(
        (RepositorySelection("repo:corpus", root),),
        systems=tuple(FileSelection("repo:corpus", f"{name}/corpus-context.yaml")
                      for name in ("first", "second")),
    ), tooling_root=tooling_root)
    fault, = loaded.diagnostics
    assert fault["code"] == "corpus.input-selection-invalid"
    assert not loaded.corpus_files
