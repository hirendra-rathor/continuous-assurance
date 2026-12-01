"""Verify committed corpus capture and local area acquisition with real Git.

Synthetic area manifests isolate selection, dependencies, and source boundaries;
Fresh-process imports check that capture, layout, and validation entry points
remain independent of import order. Compilation and policy execution have
separate integration suites.
"""

from dataclasses import replace
import sys

import pytest
import yaml

from continuous_assurance.corpus_sources.git import SourceChangedError

from continuous_assurance.source_models import FileSelection
from continuous_assurance.corpus_sources import (
    RepositorySelection,
    SourceSelection,
    load_sources,
)
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import (
    canonical_json,
    diagnostic,
    ordered_diagnostics,
)


def select(root, **kwargs):
    return SourceSelection((RepositorySelection("repo:corpus", root, **kwargs),))


def codes(result):
    return {value["code"] for value in result.diagnostics}


def test_reads_the_selected_commit_and_preserves_input_identity(
    git_repository, tooling_root
):
    root, git = git_repository
    revision = git("rev-parse", "HEAD")
    before = git("status", "--porcelain")
    first = load_sources(select(root), tooling_root=tooling_root)
    assert before == git("status", "--porcelain") == ""
    assert first.complete
    assert first.repositories == (("repo:corpus", revision),)
    assert first.files[0].content == b"# First\r\n\r\nCommitted text.\r\n"
    assert (
        validate_payload(
            tooling_root, "corpus-common", first.inputs, definition="inputs"
        )
        == []
    )
    (root / "first.md").write_text("# Uncommitted change\n")
    (root / "untracked.md").write_text("# Not selected\n")
    with pytest.raises(SourceChangedError):
        load_sources(select(root, revision=revision), tooling_root=tooling_root)
    git("add", ".")
    git("commit", "-m", "Later input")
    assert "corpus.revision-unavailable" in codes(
        load_sources(select(root, revision=revision), tooling_root=tooling_root)
    )
    assert load_sources(select(root), tooling_root=tooling_root).files != first.files


def test_explicit_selection_and_ordering(git_repository, tooling_root):
    root, _ = git_repository
    selected = load_sources(
        select(root, files=("second.md", "first.md")), tooling_root=tooling_root
    )
    assert selected == load_sources(
        select(root, files=("first.md", "second.md")), tooling_root=tooling_root
    )
    only = load_sources(select(root, files=("second.md",)), tooling_root=tooling_root)
    assert [item.source.path for item in only.documents] == ["second.md"]


@pytest.mark.skipif(sys.platform != "darwin", reason="Requires Git's macOS Unicode precomposition")
@pytest.mark.parametrize("actual,tracked", [("cafe\u0301.md", "café.md"), ("cafe\u0301/entry.md", "café/entry.md")],
                         ids=["file", "directory"])
def test_precomposed_git_names_remain_authoritative(git_repository, tooling_root, actual, tracked):
    root, git = git_repository
    member = root / actual
    member.parent.mkdir(parents=True, exist_ok=True)
    member.write_text("# Unicode source\n")
    if not (root / tracked).exists():
        pytest.skip("Requires normalization-insensitive filesystem lookup")
    git("config", "core.precomposeunicode", "true")
    git("add", ".")
    git("commit", "-m", "Track decomposed working-tree names")
    assert tracked in git("ls-files", "-z").split("\0")
    assert git("status", "--porcelain") == ""
    result = load_sources(select(root, files=(tracked,)), tooling_root=tooling_root)
    assert result.complete, result.diagnostics
    assert [item.source.path for item in result.documents] == [tracked]
    # The index still rejects alternate spellings as additional member identities.
    aliased = load_sources(select(root, files=(actual, tracked)), tooling_root=tooling_root)
    assert codes(aliased) == {"corpus.source-unavailable"}
    assert [item.source.path for item in aliased.documents] == [tracked]


@pytest.mark.parametrize(
    "path",
    ["../escape.md", "/absolute.md", "a/../first.md", "a//first.md", "a\\first.md"],
)
def test_unsafe_paths_do_not_hide_usable_files(git_repository, tooling_root, path):
    root, _ = git_repository
    result = load_sources(
        select(root, files=(path, "first.md")), tooling_root=tooling_root
    )
    assert codes(result) == {"corpus.input-path-invalid"}
    assert [item.source.path for item in result.documents] == ["first.md"]
    assert not result.complete


def test_missing_and_duplicate_selection_aggregate(git_repository, tooling_root):
    root, _ = git_repository
    result = load_sources(
        select(root, files=("first.md", "missing.md", "first.md")),
        tooling_root=tooling_root,
    )
    assert codes(result) == {
        "corpus.source-unavailable",
        "corpus.input-selection-invalid",
    }


@pytest.mark.parametrize("revision", ["missing", "--help"])
def test_unavailable_revision_is_a_prerequisite_failure(
    git_repository, tooling_root, revision
):
    root, _ = git_repository
    result = load_sources(select(root, revision=revision), tooling_root=tooling_root)
    assert "corpus.revision-unavailable" in codes(result)
    assert not result.files


def test_duplicate_repository_identity_is_not_interpreted(git_repository, tooling_root):
    root, _ = git_repository
    selection = select(root)
    result = load_sources(
        replace(selection, repositories=selection.repositories * 2),
        tooling_root=tooling_root,
    )
    assert codes(result) == {"corpus.input-selection-invalid"}
    assert not result.repositories


def test_empty_scope_and_unknown_repository_are_rejected(git_repository, tooling_root):
    root, _ = git_repository
    result = load_sources(select(root, files=()), tooling_root=tooling_root)
    assert codes(result) == {"corpus.input-selection-invalid"}
    assert codes(
        load_sources(select(root, files=("first.txt",)), tooling_root=tooling_root)
    ) == {"corpus.input-selection-invalid"}
    request = replace(
        select(root), registries=(FileSelection("repo:missing", "model.md"),)
    )
    assert codes(load_sources(request, tooling_root=tooling_root)) == {
        "corpus.input-selection-invalid"
    }
    assert codes(load_sources(SourceSelection(()), tooling_root=tooling_root)) == {
        "corpus.input-selection-invalid"
    }


def test_repository_must_be_an_existing_worktree_root(
    git_repository, tooling_root, tmp_path
):
    root, _ = git_repository
    for path in (root / "missing", tmp_path):
        assert "corpus.repository-unavailable" in codes(
            load_sources(select(path), tooling_root=tooling_root)
        )
    nested = root / "nested"
    nested.mkdir()
    assert "corpus.repository-unavailable" in codes(
        load_sources(select(nested), tooling_root=tooling_root)
    )


def test_tracked_symlinks_use_contained_filesystem_reads(
    git_repository, tooling_root
):
    root, git = git_repository
    (root / "alias.md").symlink_to("first.md")
    (root / "outside.md").symlink_to("../secret.md")
    (root / "cycle.md").symlink_to("cycle.md")
    git("add", ".")
    git("commit", "-m", "Links")
    result = load_sources(select(root, files=("alias.md",)), tooling_root=tooling_root)
    assert result.complete
    assert [item.source.path for item in result.documents] == ["first.md"]
    assert {item.source.path for item in result.files} == {"alias.md", "first.md"}
    bad = load_sources(
        select(root, files=("outside.md", "cycle.md", "first.md")),
        tooling_root=tooling_root,
    )
    assert codes(bad) == {"corpus.input-path-invalid"}
    assert len(bad.diagnostics) == 2


@pytest.mark.parametrize("alias", ["a-alias.md", "z-alias.md"])
def test_explicit_duplicate_reports_requested_and_resolved_paths(
    git_repository, tooling_root, alias
):
    root, git = git_repository
    (root / alias).symlink_to("first.md")
    git("add", ".")
    git("commit", "-m", "Alias")
    result = load_sources(
        select(root, files=(alias, "first.md")), tooling_root=tooling_root
    )
    assert codes(result) == {"corpus.input-selection-invalid"}
    assert len(result.diagnostics) == 1
    message = result.diagnostics[0]["message"]
    assert f"repo:corpus:{alias}" in message
    assert "repo:corpus:first.md" in message
    assert "resolves to" in message
    assert result.corpus_files == (FileSelection("repo:corpus", "first.md"),)


def test_resolves_bound_area_inputs_and_dependency_versions(
    git_repository, tooling_root, local_tooling, install_area
):
    root, git = git_repository
    domain = install_area(local_tooling, "domain")
    architecture = install_area(local_tooling, "architecture")
    request = replace(select(root, files=("first.md",)), area_root=local_tooling / "semantic-areas")
    result = load_sources(request, tooling_root=local_tooling)
    assert result.complete
    assert [(area.id, area.version, area.manifest) for area in result.areas] == [
        ("area:architecture", "0.2.1", FileSelection("repo:semantic-areas", "architecture/manifest.yaml")),
        (
            "area:domain",
            "0.2.1",
            FileSelection("repo:semantic-areas", "domain/manifest.yaml"),
        ),
    ]
    for area in result.areas:
        assert area.definition["id"] == area.id
        assert area.definition["version"] == area.version
        assert area.model == FileSelection(
            "repo:semantic-areas",
            f"{area.id.removeprefix('area:')}/semantic-model.md",
        )
    assert len(result.registries) == 2
    assert all(
        source in [item.source for item in result.files] for source in result.registries
    )
    assert all(item.content for item in result.files)
    # The whole supplied set is consumed, including packages unrelated to
    # corpus requests. Duplicate identities cannot be resolved by list order.
    import shutil
    shutil.copytree(local_tooling / "semantic-areas/domain",
                    local_tooling / "semantic-areas/duplicate")
    assert codes(load_sources(request, tooling_root=local_tooling)) == {"corpus.area-selection-invalid"}


@pytest.mark.parametrize("fault", [None, "missing", "incompatible", "cycle", "malformed"])
def test_dependency_discovery_preserves_capture_and_rejection_rules(
    git_repository, local_tooling, install_area, fault,
):
    root, _ = git_repository
    architecture = install_area(local_tooling, "architecture")
    install_area(local_tooling, "domain")
    path = local_tooling / "semantic-areas/domain/manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    if fault == "missing":
        path.unlink()
    elif fault == "malformed":
        path.write_text("broken: [\n")
    elif fault:
        if fault == "incompatible":
            manifest["version"] = "9.0.0"
        else:
            manifest["dependencies"] = [{"target": architecture, "accepts": "0.2.1"}]
        path.write_text(yaml.safe_dump(manifest))
    else:
        import shutil
        folder = path.parent.parent / "foundation"
        shutil.copytree(path.parent, folder)
        upstream = {**manifest, "id": "area:foundation"}
        (folder / "manifest.yaml").write_text(yaml.safe_dump(upstream))
        manifest["dependencies"] = [{"target": "area:foundation", "accepts": "0.2.1"}]
        path.write_text(yaml.safe_dump(manifest))
    request = replace(select(root), area_root=local_tooling / "semantic-areas")
    result = load_sources(request, tooling_root=local_tooling)
    if fault:
        assert not result.complete
        assert "corpus.area-selection-invalid" in codes(result)
        if fault == "cycle":
            assert any("cycle" in d["message"] for d in result.diagnostics)
        if fault == "malformed":
            assert "corpus.manifest-unreadable" in codes(result)
    else:
        assert result.complete
        assert {area.id for area in result.areas} == {architecture, "area:domain", "area:foundation"}
        assert len(result.files) == len({file.source for file in result.files})


def test_manifest_supplies_the_version_used_by_dependency_checks(
    git_repository, local_tooling, install_area
):
    corpus, _ = git_repository
    domain = install_area(local_tooling, "domain")
    path = local_tooling / "semantic-areas/domain/manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    manifest["version"] = "0.3.0"
    path.write_text(yaml.safe_dump(manifest))
    request = replace(select(corpus), area_root=local_tooling / "semantic-areas")
    result = load_sources(request, tooling_root=local_tooling)
    assert result.complete
    assert result.areas[0].version == result.inputs["areas"][0]["version"] == "0.3.0"
    # Adding Architecture to the set adds its dependency check automatically.
    architecture = install_area(local_tooling, "architecture")
    result = load_sources(
        replace(request, area_root=local_tooling / "semantic-areas"), tooling_root=local_tooling
    )
    assert codes(result) == {"corpus.area-selection-invalid"}
    assert result.diagnostics[0]["subject"] == architecture


@pytest.mark.parametrize(
    "identity", ["architecture", "area:../outside", "area:architecture/other"]
)
def test_invalid_manifest_id_stops_before_member_reads(
    git_repository, local_tooling, identity, install_area, monkeypatch
):
    from continuous_assurance.repository_files import LocalFiles, AREA_REPOSITORY

    corpus, _ = git_repository
    install_area(local_tooling, "domain")
    path = local_tooling / "semantic-areas/domain/manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    manifest["id"] = identity
    path.write_text(yaml.safe_dump(manifest))
    original = LocalFiles.read

    def manifests_only(reader, path, **kwargs):
        if reader.identity == AREA_REPOSITORY:
            assert path.endswith("/manifest.yaml")
        return original(reader, path, **kwargs)

    monkeypatch.setattr(LocalFiles, "read", manifests_only)
    result = load_sources(replace(select(corpus), area_root=local_tooling / "semantic-areas"),
                          tooling_root=local_tooling)
    assert codes(result) == {"corpus.schema-invalid"}
    assert not result.areas and len(result.corpus_files) == 2


def test_manifest_identity_does_not_derive_from_directory_name(
    git_repository, local_tooling, install_area
):
    corpus, _ = git_repository
    area = install_area(local_tooling, "domain")
    path = local_tooling / "semantic-areas/domain/manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    manifest["id"] = "area:another-area"
    path.write_text(yaml.safe_dump(manifest))
    result = load_sources(
        replace(select(corpus), area_root=local_tooling / "semantic-areas"), tooling_root=local_tooling
    )
    assert result.complete
    assert result.areas[0].id == "area:another-area"
    assert result.areas[0].manifest == FileSelection("repo:semantic-areas", "domain/manifest.yaml")
    assert len(result.corpus_files) == 2


def test_missing_standard_manifest_does_not_fall_back_to_examples(
    git_repository, local_tooling, install_area
):
    corpus, _ = git_repository
    area = install_area(local_tooling, "domain")
    example = (
        local_tooling
        / "contracts/continuous-assurance/examples/corpus/semantic-areas/domain"
    )
    example.parent.mkdir(parents=True)
    (local_tooling / "semantic-areas/domain").rename(example)
    result = load_sources(
        replace(select(corpus), area_root=local_tooling / "semantic-areas"), tooling_root=local_tooling
    )
    assert codes(result) == {"corpus.area-selection-invalid"}
    assert "no Semantic Area packages" in result.diagnostics[0]["message"]
    assert not result.areas and len(result.corpus_files) == 2


def test_dependency_version_range_rejects_selected_release(
    git_repository, tooling_root, local_tooling, install_area
):
    root, _ = git_repository
    domain = install_area(local_tooling, "domain")
    architecture = install_area(local_tooling, "architecture")
    path = local_tooling / "semantic-areas/domain/manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    manifest["dependencies"] = [
        {"target": architecture, "accepts": ">=0.1.0 <0.2.0"}
    ]
    path.write_text(yaml.safe_dump(manifest))
    request = replace(select(root, files=("first.md",)), area_root=local_tooling / "semantic-areas")
    assert codes(load_sources(request, tooling_root=local_tooling)) == {
        "corpus.area-selection-invalid"
    }


def test_unreadable_area_manifest(
    git_repository, tooling_root, local_tooling, install_area
):
    root, _ = git_repository
    domain = install_area(local_tooling, "domain")
    path = local_tooling / "semantic-areas/domain/manifest.yaml"
    path.write_text("broken: [\n")
    request = replace(select(root, files=("first.md",)), area_root=local_tooling / "semantic-areas")
    assert "corpus.manifest-unreadable" in codes(
        load_sources(request, tooling_root=local_tooling)
    )


def test_diagnostic_order_and_deduplication_include_tie_breakers():
    location = {
        "repository": "repo:example",
        "path": "file.md",
        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 2}},
    }
    first = diagnostic("corpus.schema-invalid", "Problem", location=location)
    second = {
        **first,
        "location": {
            **location,
            "span": {**location["span"], "end": {"line": 1, "column": 3}},
        },
    }
    assert ordered_diagnostics([second, first, first]) == [first, second]
    assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}\n'


def test_directory_symlinks_and_submodules_use_selected_boundaries(
    git_repository, tooling_root
):
    root, git = git_repository
    (root / "docs").mkdir()
    (root / "docs/item.md").write_text("# Item\n")
    (root / "alias").symlink_to("docs", target_is_directory=True)
    revision = git("rev-parse", "HEAD")
    git("add", ".")
    git("update-index", "--add", "--cacheinfo", f"160000,{revision},submodule")
    git("commit", "-m", "Directory link and submodule")
    (root / "submodule").mkdir()  # An uninitialized submodule is present, not deleted.
    good = load_sources(
        select(root, files=("alias/item.md",)), tooling_root=tooling_root
    )
    assert good.complete
    assert [item.source.path for item in good.documents] == ["docs/item.md"]
    bad = load_sources(
        select(root, files=("first.md", "submodule/item.md")), tooling_root=tooling_root
    )
    assert codes(bad) == {"corpus.input-path-invalid"}


@pytest.mark.parametrize(
    "fault,expected",
    [
        ("outside", "corpus.member-outside-package"),
        ("duplicate", "corpus.member-duplicate"),
        ("shape", "corpus.schema-invalid"),
    ],
)
def test_manifest_bindings_preserve_package_scope(
    git_repository, tooling_root, local_tooling, install_area, fault, expected
):
    root, git = git_repository
    area = install_area(local_tooling, "domain")
    (local_tooling / "semantic-areas/first.md").write_text("# Outside area\n")
    path = (
        local_tooling / f"semantic-areas/{area.removeprefix('area:')}/manifest.yaml"
    )
    manifest = yaml.safe_load(path.read_text())
    if fault == "shape":
        del manifest["model"]
    else:
        link = path.parent / "representation-profile/copy.template.md"
        link.symlink_to(
            "../../first.md" if fault == "outside" else "../semantic-model.md"
        )
        manifest["templates"].append(
            {"path": "representation-profile/copy.template.md"}
        )
    path.write_text(yaml.safe_dump(manifest))
    request = replace(select(root, files=("first.md",)), area_root=local_tooling / "semantic-areas")
    result = load_sources(request, tooling_root=local_tooling)
    assert codes(result) == ({expected, "corpus.area-selection-invalid"} if fault == "outside" else {expected})


def test_git_environment_cannot_redirect_the_selected_repository(
    git_repository, tooling_root, monkeypatch
):
    root, _ = git_repository
    monkeypatch.setenv("GIT_DIR", "/missing/git")
    monkeypatch.setenv("GIT_WORK_TREE", "/missing/worktree")
    assert load_sources(select(root), tooling_root=tooling_root).complete


def test_same_manifest_fault_in_two_files_retains_both_locations(
    git_repository, tooling_root, local_tooling, install_area
):
    root, git = git_repository
    areas = tuple(
        install_area(local_tooling, name)
        for name in ("architecture", "domain")
    )
    for area in areas:
        path = (
            local_tooling
            / f"semantic-areas/{area.removeprefix('area:')}/manifest.yaml"
        )
        manifest = yaml.safe_load(path.read_text())
        del manifest["model"]
        path.write_text(yaml.safe_dump(manifest))
    result = load_sources(
        replace(select(root, files=("first.md",)), area_root=local_tooling / "semantic-areas"),
        tooling_root=local_tooling,
    )
    assert codes(result) == {"corpus.schema-invalid"}
    assert len(result.diagnostics) == 2
    assert {item["location"]["path"] for item in result.diagnostics} == {
        f"{area.removeprefix('area:')}/manifest.yaml"
        for area in areas
    }
    for item in result.diagnostics:
        assert (
            validate_payload(
                tooling_root, "validation-result", item, definition="diagnostic"
            )
            == []
        )


def test_capture_reuses_reads_but_checks_each_package_boundary():
    from types import SimpleNamespace
    from continuous_assurance.source_capture import SourceCapture
    from continuous_assurance.source_models import FileSelection

    calls = []

    def read(path, **kwargs):
        calls.append(path)
        return "area/model.md", b"# Model", (("alias.md", b"area/model.md"),)

    capture = SourceCapture({"repo:tooling": SimpleNamespace(read=read)})
    source = FileSelection("repo:tooling", "alias.md")
    assert capture.capture(source, "model", package="area")
    assert capture.capture(source, "registry", package="area")
    assert capture.capture(source, "template", package="other") is None
    assert calls == ["alias.md"]
    assert {item.source.path: item.roles for item in capture.files} == {
        "area/model.md": {"model", "registry"}, "alias.md": {"symlink"},
    }
    assert capture.diagnostics[0]["code"] == "corpus.member-outside-package"

@pytest.mark.parametrize("module", [
    "continuous_assurance.source_layouts",
    "continuous_assurance.contract_validation.corpus.context",
    "continuous_assurance.corpus_sources",
])
def test_context_consumers_import_in_fresh_processes(module):
    import subprocess
    import sys

    subprocess.run([sys.executable, "-c", f"import {module}"], check=True)



def test_committed_large_input_is_rejected_by_the_shared_reader(git_repository, tooling_root):
    from continuous_assurance.repository_files import DEFAULT_CAPTURE_LIMITS

    root, git = git_repository
    with (root / 'large.md').open('wb') as stream:
        stream.truncate(DEFAULT_CAPTURE_LIMITS.file_bytes + 1)
    git('add', 'large.md')
    git('commit', '-m', 'Large compressed source')
    result = load_sources(select(root, files=('large.md', 'first.md')), tooling_root=tooling_root)
    assert codes(result) == {'corpus.input-limit-exceeded'}
    assert [item.source.path for item in result.documents] == ['first.md']
    assert not result.complete



def test_git_inventory_counts_directories_before_retaining_them(git_repository):
    from continuous_assurance.corpus_sources.git import GitCheckout
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits, InputError

    root, git = git_repository
    (root / 'nested/deep').mkdir(parents=True)
    (root / 'nested/deep/third.md').write_text('# Third')
    git('add', '.')
    git('commit', '-m', 'Nested member')
    budget = CaptureBudget(CaptureLimits(members=3))
    with pytest.raises(InputError) as fault:
        GitCheckout('repo:corpus', root, 'HEAD', budget=budget)
    assert fault.value.code == 'corpus.input-limit-exceeded' and budget.entries == 3
