"""ToolingFiles captures local assets and enforces path safety at the source layer.

Source-loading integration uses real schemas and committed corpus fixtures.
Sparse package manifests verify the shared file limit before parsing.
"""

from dataclasses import replace
from pathlib import Path
import os

import pytest

from continuous_assurance import repository_git
from continuous_assurance.corpus_sources import (
    RepositorySelection,
    SourceSelection,
    load_sources,
)
from continuous_assurance.repository_files import InputError, ToolingFiles


def select(root):
    return SourceSelection((RepositorySelection("repo:corpus", root),))


def codes(result):
    return {item["code"] for item in result.diagnostics}


def test_local_assets_keep_truthful_bindings_without_git(
    git_repository, tooling_root, local_tooling, install_area, monkeypatch
):
    corpus, _ = git_repository
    install_area(local_tooling, "domain")
    (local_tooling / "unselected.md").write_bytes(b"\xff")
    request = replace(select(corpus), area_root=local_tooling / "semantic-areas")
    git = repository_git.git_executable()
    run = repository_git.run_bounded

    def corpus_git_only(command, **kwargs):
        assert command[0] == git
        if "-C" in command:
            assert Path(command[command.index("-C") + 1]) == corpus
        else:
            assert not Path(kwargs["cwd"]).is_relative_to(local_tooling)
        return run(command, **kwargs)

    monkeypatch.setattr(repository_git, "run_bounded", corpus_git_only)
    first = load_sources(request, tooling_root=local_tooling)
    assert first.complete and not (local_tooling / ".git").exists()

    assert {"id": "repo:tooling", "source": "local-files"} in first.inputs[
        "repositories"
    ]
    assert all(source.repository == "repo:semantic-areas" for source in first.registries)
    assert all(item.source.path != "unselected.md" for item in first.files)


def test_reserved_tooling_identity_cannot_select_corpus_bytes(
    git_repository, tooling_root
):
    root, _ = git_repository
    request = SourceSelection((RepositorySelection("repo:tooling", root),))
    result = load_sources(request, tooling_root=tooling_root)
    assert codes(result) == {"corpus.input-selection-invalid"}
    assert result.repositories == () and result.files == ()


def test_directory_links_capture_target_and_link_evidence(tmp_path):
    directory = tmp_path / "docs"
    directory.mkdir()
    (directory / "My análisis.md").write_bytes(b"# Current\r\n")
    (tmp_path / "alias").symlink_to("docs", target_is_directory=True)
    reader = ToolingFiles(tmp_path)
    assert reader.read("alias/My análisis.md") == (
        "docs/My análisis.md",
        b"# Current\r\n",
        (("alias", b"docs"),),
    )


@pytest.mark.parametrize("actual,alias", [("target", "TARGET"), ("cafe\u0301", "café")], ids=["case", "unicode"])
@pytest.mark.parametrize("selection", ["requested-file", "link-target", "directory-component"])
def test_filesystem_spelling_aliases_cannot_create_member_identities(tmp_path, actual, alias, selection):
    directory = tmp_path / actual
    directory.mkdir()
    (directory / "entry.md").write_text("# Captured\n")
    if not (tmp_path / alias).exists():
        pytest.skip("Requires a filesystem that aliases these directory spellings")
    reader = ToolingFiles(tmp_path)
    assert reader.read(actual + "/entry.md")[0] == actual + "/entry.md"
    if selection == "requested-file":
        (tmp_path / (actual + ".md")).write_text("# Captured\n")
        selected = alias + ".md"
    elif selection == "link-target":
        (tmp_path / "link.md").symlink_to(alias + "/entry.md")
        selected = "link.md"
    else:
        selected = alias + "/entry.md"
    with pytest.raises(InputError) as refused:
        reader.read(selected)
    assert refused.value.code == "corpus.input-path-invalid"
    assert "does not match its directory entry" in str(refused.value)


@pytest.mark.parametrize(
    "fault", ["parent", "absolute", "cycle", "missing", "directory", "fifo"]
)
def test_local_files_reject_escaping_or_unreadable_sources(tmp_path, fault):
    path = tmp_path / "input.md"
    if fault == "directory":
        path.mkdir()
    elif fault == "fifo":
        os.mkfifo(path)
    elif fault != "missing":
        path.symlink_to(
            {"parent": "../outside.md", "absolute": "/outside.md", "cycle": "input.md"}[
                fault
            ]
        )
    expected = (
        "corpus.input-path-invalid"
        if fault in {"parent", "absolute", "cycle"}
        else "corpus.source-unavailable"
    )
    with pytest.raises(InputError) as error:
        ToolingFiles(tmp_path).read("input.md")
    assert error.value.code == expected
    assert "repo:tooling:'input.md'" in str(error.value)


def test_missing_area_member_retains_usable_corpus_and_area_siblings(
    git_repository, tooling_root, local_tooling, install_area
):
    corpus, _ = git_repository
    install_area(local_tooling, "domain")
    (local_tooling / "semantic-areas/domain/semantic-model.md").unlink()
    result = load_sources(
        replace(select(corpus), area_root=local_tooling / "semantic-areas"), tooling_root=local_tooling
    )
    assert codes(result) == {"corpus.source-unavailable", "corpus.area-selection-invalid"}
    missing = next(d for d in result.diagnostics if d["code"] == "corpus.source-unavailable")
    assert missing["location"] == {
        "repository": "repo:semantic-areas",
        "path": "domain/semantic-model.md",
        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}},
    }
    assert len(result.corpus_files) == 2
    assert any("profile" in item.roles for item in result.files)
    assert not result.registries


@pytest.mark.parametrize("operation", ["stat", "scan"])
def test_entry_and_directory_failures_retain_input_diagnostics(tmp_path, monkeypatch, operation):
    reader = ToolingFiles(tmp_path)
    target = tmp_path / "entry.md"
    target.write_text("# Entry\n")
    if operation == "stat":
        original = os.stat
        def denied(path, *args, **kwargs):
            if path == target.name and "dir_fd" in kwargs:
                raise PermissionError("cannot inspect entry")
            return original(path, *args, **kwargs)
        monkeypatch.setattr(os, "stat", denied)
    else:
        monkeypatch.setattr(os, "scandir", lambda path: (_ for _ in ()).throw(PermissionError("cannot list directory")))
    with pytest.raises(InputError) as refused:
        reader.entry_info("entry.md") if operation == "stat" else reader.directory_entries(".")
    assert refused.value.code == "corpus.source-unavailable"
    assert "repo:tooling" in str(refused.value)



@pytest.mark.parametrize('kind', ['modeler', 'area'])
def test_package_manifests_share_the_file_limit(tmp_path, tooling_root, kind):
    from continuous_assurance.repository_files import DEFAULT_CAPTURE_LIMITS
    from continuous_assurance.repository_sources.modelers import resolve_modeler
    from continuous_assurance.repository_sources.areas import load_areas

    manifest = tmp_path / ('modeler.yaml' if kind == 'modeler' else 'sample/manifest.yaml')
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open('wb') as stream:
        stream.truncate(DEFAULT_CAPTURE_LIMITS.file_bytes + 1)
    if kind == 'modeler':
        with pytest.raises(InputError) as fault:
            resolve_modeler(tmp_path, tooling_root=tooling_root)
        assert fault.value.code == 'corpus.input-limit-exceeded'
    else:
        loaded = load_areas(tmp_path, tooling_root=tooling_root)
        assert [d['code'] for d in loaded.diagnostics] == ['corpus.input-limit-exceeded']
        assert not loaded.files and not loaded.areas
