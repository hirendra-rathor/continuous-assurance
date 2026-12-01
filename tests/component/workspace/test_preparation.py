"""Qualify new-layout preparation, identity preservation and failure recovery.

Real schemas and disposable roots exercise safe setup and reject aliased lifecycle records.
Earlier layout readers
are tested by runtime suites; this producer never initializes older layouts.
"""
from contextlib import contextmanager, nullcontext
from pathlib import Path
import errno
import os
import subprocess
import pytest
import yaml
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.model_workspace import prepare_workspace, paths
from continuous_assurance.repository_files import InputError
from tools.yaml_loader import load_yaml

TOOLING = Path(__file__).resolve().parents[3]


@pytest.fixture
def inputs(tmp_path):
    source = tmp_path / "source with spaces"
    source.mkdir()
    model = tmp_path / "personal-model"
    model.mkdir()
    return dict(source_directory=source, model_directory=model, source_scope=".", modeler="compact", branch="main",
                corpus_id="corpus:example", namespace="example", system_id="example:system",
                repository_id="repo:example", tooling_root=TOOLING,
                system_title="Example system", repository_title="Example source",
                repository_url="urn:example:source")

def context_path(inputs):
    return inputs["model_directory"] / "model/corpus-context.yaml"

def save_context(inputs, context):
    context_path(inputs).write_text(yaml.safe_dump(context, sort_keys=False))

def snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file()}

def rejected(inputs, code):
    before = snapshot(inputs["source_directory"])
    with pytest.raises(InputError) as failure:
        prepare_workspace(**inputs)
    assert failure.value.code == code
    assert str(failure.value)
    assert snapshot(inputs["source_directory"]) == before
    return failure.value

@pytest.mark.parametrize("modeler", ["regular", "deep", "unknown"])
def test_retired_or_unknown_modeler_names_are_rejected_before_writes(inputs, modeler):
    rejected({**inputs, "modeler": modeler}, "corpus.workspace-input-invalid")

def test_root_and_scope_aliases_resolve_once_and_retain_a_relative_scope(inputs, tmp_path):
    source = inputs["source_directory"]
    (source / "src").mkdir()
    (source / "selected").symlink_to("src", target_is_directory=True)
    alias = tmp_path / "source alias"
    alias.symlink_to(source, target_is_directory=True)
    result = prepare_workspace(**{**inputs, "source_directory": alias, "source_scope": "selected"})
    assert result["source"] == {"repository": "repo:example", "repository_path": str(source), "root": "src"}
    assert result["model_root"] == str(inputs["model_directory"])


@pytest.mark.parametrize("original", [".", "src", {"areas": [{"responsibility": "Run jobs", "paths": ["src"]}]}])
def test_preparation_reuses_original_selection_after_scope_expansion(inputs, original):
    from continuous_assurance.model_workspace.scope import extend

    source = inputs["source_directory"]
    (source / "src").mkdir()
    selected = {**inputs, "source_scope": original}
    prepare_workspace(**selected)
    path = inputs["model_directory"] / "model/source.yaml"
    binding = load_yaml(path)
    expanded, _ = extend(original, {"areas": [{"responsibility": "Store jobs", "paths": ["src"]}]})
    binding["binding"]["scope"] = expanded
    path.write_text(yaml.safe_dump(binding))
    before = snapshot(source), snapshot(inputs["model_directory"])
    result = prepare_workspace(**selected)
    assert result["source"]["root"] == expanded
    assert result["created"] == []
    assert (snapshot(source), snapshot(inputs["model_directory"])) == before
    rejected({**inputs, "source_scope": {"areas": [{"responsibility": "New work", "paths": ["src"]}]}},
             "corpus.workspace-identity-mismatch")


@pytest.mark.parametrize("selection", ["src", "src/[slug]", "Src", "ignored", "empty"])
def test_named_preparation_checks_clean_committed_paths_before_writes(inputs, selection):
    from tests.lifecycle_test_support import git

    source = inputs["source_directory"]
    (source / "src/[slug]").mkdir(parents=True)
    (source / "src/[slug]/run.py").write_text("def run(): pass\n")
    (source / "ignored").mkdir()
    (source / "ignored/cache.py").write_text("cache = True\n")
    (source / "empty").mkdir()
    git(source, "init", "-qb", "main")
    (source / ".git/info/exclude").write_text("ignored/\n")
    git(source, "add", "src")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source")
    inputs["source_scope"] = {"areas": [{"responsibility": "Run jobs", "paths": [selection]}]}
    if selection in {"src", "src/[slug]"}:
        assert prepare_workspace(**inputs)["source"]["root"] == inputs["source_scope"]
    else:
        with pytest.raises(InputError) as failure:
            prepare_workspace(**inputs)
        assert failure.value.code == "corpus.modeling-scope-invalid"
        assert not list(inputs["model_directory"].iterdir())


@pytest.mark.parametrize("scope", [".", "src"])
def test_git_subdirectory_source_cannot_rebind_the_requested_scope(inputs, scope):
    from tests.lifecycle_test_support import git
    from continuous_assurance.model_workspace.registry import ca_home

    source = inputs["source_directory"]
    git(source, "init", "-qb", "main")
    nested = source / "services/api"
    (nested / "src").mkdir(parents=True)
    (source / "src").mkdir()
    before = snapshot(source)
    registry = ca_home() / "config.json"
    prior_registry = registry.read_bytes() if registry.exists() else None
    error = rejected({**inputs, "source_directory": nested, "source_scope": scope},
                     "corpus.workspace-input-invalid")
    assert "worktree root" in str(error) and "scope" in str(error)
    assert snapshot(source) == before
    assert not list(inputs["model_directory"].iterdir())
    assert (registry.read_bytes() if registry.exists() else None) == prior_registry

@pytest.mark.parametrize("kind", ["file", "broken-link", "loop"])
def test_unusable_binding_is_not_created_or_replaced(inputs, kind):
    binding = inputs["model_directory"]
    binding.rmdir()
    if kind == "file":
        binding.write_text("operator data")
    elif kind == "broken-link":
        binding.symlink_to("missing")
    elif kind == "loop":
        binding.symlink_to(binding.name)
    rejected(inputs, "corpus.workspace-root-unavailable")
    if kind in {"broken-link", "loop"}:
        assert binding.is_symlink()

@pytest.mark.parametrize("scope", ["../outside", "/absolute", "src/../src", "", "src\\child"])
def test_invalid_scope_syntax_is_rejected(inputs, scope):
    rejected({**inputs, "source_scope": scope}, "corpus.workspace-input-invalid")

@pytest.mark.skipif(os.name == "nt", reason="Requires a literal backslash in a directory name")
def test_resolved_scope_requires_a_portable_relative_path(inputs):
    source = inputs["source_directory"]
    (source / "nonportable\\name").mkdir()
    (source / "selected").symlink_to("nonportable\\name", target_is_directory=True)
    rejected({**inputs, "source_scope": "selected"}, "corpus.workspace-path-invalid")

@pytest.mark.parametrize("field", ["source_directory", "source_scope"])
def test_unavailable_source_input_is_rejected(inputs, field):
    inputs[field] = inputs["source_directory"] / "missing" if field == "source_directory" else "missing"
    rejected(inputs, "corpus.workspace-root-unavailable")

@pytest.mark.parametrize("entry,code", [("model", "corpus.workspace-root-unavailable"),
                                      ("model/corpus-context.yaml", "corpus.workspace-context-invalid")])
def test_conflicting_entry_types_are_preserved(inputs, entry, code):
    path = inputs["model_directory"] / entry
    path.parent.mkdir(parents=True, exist_ok=True)
    if entry == "model":
        path.write_text("operator data")
    else:
        path.mkdir()
    rejected(inputs, code)

@pytest.mark.parametrize("kind", ["scope-escape", "git-scope", "model-scope", "source-in-model"])
def test_invalid_source_boundaries_are_rejected(inputs, tmp_path, kind):
    source = inputs["source_directory"]
    if kind == "scope-escape":
        (source / "selected").symlink_to(tmp_path, target_is_directory=True)
        inputs["source_scope"] = "selected"
    elif kind == "git-scope":
        (source / ".git").mkdir()
        inputs["source_scope"] = ".git"
    elif kind == "model-scope":
        (source / "alias").symlink_to(inputs["model_directory"], target_is_directory=True)
        inputs["source_scope"] = "alias"
    else:
        inputs["model_directory"] = tmp_path
    rejected(inputs, "corpus.workspace-path-invalid")


@pytest.mark.parametrize("scope", [".Git", ".GIT/objects", "alias"])
@pytest.mark.parametrize("git_name", [".git", ".GIT"])
def test_case_insensitive_scope_cannot_select_model_or_git_metadata(inputs, scope, git_name):
    source = inputs["source_directory"]
    if not source.with_name(source.name.upper()).exists():
        pytest.skip("Requires a case-insensitive filesystem")
    (source / git_name / "objects").mkdir(parents=True)
    (source / "alias").symlink_to(Path(".GIT") / "objects", target_is_directory=True)
    assert (source / "alias").resolve(strict=True).samefile(source / git_name / "objects")
    rejected({**inputs, "source_scope": scope}, "corpus.workspace-path-invalid")


def test_case_insensitive_source_root_and_scope_return_directory_spellings(inputs):
    source = inputs["source_directory"]
    (source / "src").mkdir()
    alias = source.with_name(source.name.upper())
    if not alias.exists():
        pytest.skip("Requires a case-insensitive filesystem")
    result = prepare_workspace(**{**inputs, "source_directory": alias, "source_scope": "SRC"})
    assert result["source"]["repository_path"] == str(source)
    assert result["source"]["root"] == "src"


@pytest.mark.parametrize("sibling", ["alias", "loop"])
def test_canonical_roots_ignore_sibling_symlinks(inputs, monkeypatch, sibling):
    from contextlib import contextmanager
    import os

    parent = inputs["source_directory"].parent.resolve()
    source = parent / "GitHub/corpus"
    source.mkdir(parents=True)
    selected = parent / "github/corpus"
    if not selected.exists():
        pytest.skip("Requires case-insensitive directory lookup")
    (parent / "code").symlink_to("GitHub" if sibling == "alias" else "code", target_is_directory=True)
    scan = os.scandir
    @contextmanager
    def links_first(path):
        with scan(path) as entries:
            values = list(entries)
        if not isinstance(path, int) and Path(path) == parent:
            values.sort(key=lambda entry: (not entry.is_symlink(), entry.name))
        yield iter(values)
    monkeypatch.setattr(os, "scandir", links_first)
    result = prepare_workspace(**{**inputs, "source_directory": selected})
    assert result["source"]["repository_path"] == str(source)
    assert result["source"]["root"] == "."
    assert (parent / "code").is_symlink()


def test_canonical_roots_allow_traversable_unlistable_ancestors(inputs, monkeypatch):
    import os

    source = inputs["source_directory"].resolve()
    scan = os.scandir
    def unlistable_parent(path):
        if not isinstance(path, int) and Path(path) == source.parent:
            raise PermissionError("Ancestor can be traversed but not listed")
        return scan(path)
    monkeypatch.setattr(os, "scandir", unlistable_parent)
    result = prepare_workspace(**inputs)
    assert result["source"]["repository_path"] == str(source)


@contextmanager
def traversal_without_listing(parent):
    """Deny enumeration on this temporary directory while retaining traversal to its children."""
    if os.name == "nt":
        import win32security

        info = win32security.DACL_SECURITY_INFORMATION
        original = win32security.GetFileSecurity(str(parent), info)
        icacls = Path(os.environ["SystemRoot"]) / "System32/icacls.exe"
        try:
            # RD is list-directory. The deny applies to this directory only.
            subprocess.run([icacls, parent, "/deny", "*S-1-1-0:(RD)"], check=True)
            with pytest.raises(PermissionError), os.scandir(parent):
                pass
            yield
        finally:
            win32security.SetFileSecurity(str(parent), info, original)
    else:
        original_mode = parent.stat().st_mode & 0o7777
        try:
            parent.chmod(0o111)
            try:
                with os.scandir(parent):
                    pass
            except PermissionError:
                pass
            else:
                pytest.skip("Requires traversal without directory-listing permission")
            yield
        finally:
            parent.chmod(original_mode)


@pytest.mark.parametrize("listable,scope", [
    (True, "selected-scope"),
    (False, "."),
    (False, "selected-scope"),
], ids=["listable-linked-scope", "unlistable-default-scope", "unlistable-linked-scope"])
def test_scope_aliases_with_ancestor_listing_permissions(inputs, listable, scope):
    parent = inputs["source_directory"].parent.resolve()
    source = parent / "GitHub/corpus"
    source.mkdir(parents=True)
    (source / "src").mkdir()
    (source / "selected-scope").symlink_to(source / "src", target_is_directory=True)
    selected = parent / "github/corpus"
    if not selected.exists():
        pytest.skip("Requires case-insensitive directory lookup")
    with nullcontext() if listable else traversal_without_listing(parent):
        assert (selected / "src").is_dir()
        configured = {**inputs, "source_directory": selected, "source_scope": scope}
        # Without listing, the supplied spelling and the resolved link target
        # may still form a portable relative path (as they do on Windows).
        target = (selected / scope).resolve(strict=True)
        if not listable and not target.is_relative_to(selected.resolve(strict=True)):
            failure = rejected(configured, "corpus.workspace-path-invalid")
            assert "portable relative path" in str(failure)
        else:
            result = prepare_workspace(**configured)
            reported = Path(result["source"]["repository_path"])
            assert reported.samefile(source)
            assert result["source"]["root"] == ("." if scope == "." else "src")
            assert (reported / result["source"]["root"]).samefile(target)


@pytest.mark.parametrize("field,value", [("corpus", "corpus:other"), ("namespace", "other"),
                                        ("system", "example:other")])
def test_existing_identity_conflicts_preserve_context(inputs, field, value):
    prepare_workspace(**inputs)
    context = load_yaml(context_path(inputs))
    context[field] = value
    save_context(inputs, context)
    rejected(inputs, "corpus.workspace-identity-mismatch")

@pytest.mark.parametrize("reference", [{"id": "detailed", "revision": 1}, {"id": "compact", "revision": 999}])
def test_existing_package_selection_is_preserved(inputs, reference):
    prepare_workspace(**inputs)
    context = load_yaml(context_path(inputs))
    context["modeler"] = reference
    save_context(inputs, context)
    rejected(inputs, "corpus.workspace-identity-mismatch")

@pytest.mark.parametrize("content", ["bad: [", "schema: x\nschema: y\n", "[]\n", "unknown: value\n"])
def test_malformed_context_is_never_replaced(inputs, content):
    context_path(inputs).parent.mkdir()
    context_path(inputs).write_text(content)
    rejected(inputs, "corpus.workspace-context-invalid")

def test_populated_model_without_context_requires_operator_correction(inputs):
    context_path(inputs).parent.mkdir()
    (context_path(inputs).parent / ".DS_Store").write_text("Ignored OS metadata")
    (context_path(inputs).parent / "existing.md").write_text("Authored knowledge")
    rejected(inputs, "corpus.workspace-context-invalid")

@pytest.mark.parametrize("modeler", ["compact", "detailed", "regular", "deep"])
def test_container_root_cannot_hide_nested_models(inputs, modeler):
    nested = inputs["model_directory"] / modeler / "model"
    nested.mkdir(parents=True)
    (nested / "corpus-context.yaml").write_text("existing payload")
    rejected(inputs, "corpus.workspace-shape-invalid")

def test_selected_package_must_exist_and_match_requested_modeler(inputs, tmp_path):
    rejected({**inputs, "modeler_root": tmp_path / "missing"}, "corpus.modeler-unavailable")
    package = tmp_path / "other-package"
    package.mkdir()
    (package / "semantic-areas").mkdir()
    manifest = load_yaml(TOOLING / "modelers/compact/modeler.yaml")
    manifest["id"] = "detailed"
    (package / "modeler.yaml").write_text(yaml.safe_dump(manifest))
    rejected({**inputs, "modeler_root": package}, "corpus.modeler-mismatch")

def test_unreadable_root_reports_actionable_error(inputs, monkeypatch):
    original = os.scandir
    root = inputs["model_directory"]
    def denied(path):
        if not isinstance(path, int) and Path(path) == root:
            raise PermissionError("denied")
        return original(path)
    monkeypatch.setattr(paths.os, "scandir", denied)
    with pytest.raises(InputError, match="Prepare an accessible directory") as failure:
        prepare_workspace(**inputs)
    assert failure.value.code == "corpus.workspace-root-unavailable"

def test_detailed_reservation_is_unavailable_without_compact_substitution(inputs):
    rejected({**inputs, "modeler": "detailed"}, "corpus.modeler-unavailable")
    assert list((inputs["model_directory"]).iterdir()) == []
    assert sorted(p.name for p in (TOOLING / "modelers/detailed").iterdir()) == ["README.md"]

def test_preparation_reuses_an_older_binding_advanced_to_a_detached_target(inputs):
    inputs["branch"] = None
    prepare_workspace(**inputs)
    path = context_path(inputs).with_name("source.yaml")
    source = load_yaml(path)
    source["binding"] = {"repository": inputs["repository_id"], "scope": ".", "target_commit": "a" * 40}
    path.write_text(yaml.safe_dump(source))
    assert prepare_workspace(**inputs)["created"] == []
    assert load_yaml(path) == source


def test_default_lifecycle_preparation_separates_metadata_and_is_idempotent(inputs):
    inputs.update(branch="main")
    for key in ("system_title", "repository_title", "repository_url"):
        inputs.pop(key)
    result = prepare_workspace(**inputs)
    root = Path(result["model_root"])
    assert result["created"] == ["model", "model/source.yaml", "model/corpus-context.yaml"]
    assert validate_payload(TOOLING, "workspace-preparation", result) == []
    context = load_yaml(root / "model/corpus-context.yaml")
    source = load_yaml(root / "model/source.yaml")
    assert context["layout_version"] == "0.8.0"
    assert not {"repository", "source_reference", "description"} & context.keys()
    assert source["binding"] == {"repository": "repo:example", "scope": ".", "construction_source": {"kind": "non-git"}}
    assert source["repository"][0]["name"] == inputs["source_directory"].name
    before = snapshot(root)
    assert prepare_workspace(**inputs)["created"] == []
    assert snapshot(root) == before
    assert not any((root / name).exists() for name in ("construction", "review", "validation"))

@pytest.mark.parametrize("name", ["corpus-context.yaml", "source.yaml", "source-references.yaml"])
def test_new_preparation_rejects_linked_metadata_without_replacing_it(inputs, name):
    inputs.update(branch="main")
    prepare_workspace(**inputs)
    member = context_path(inputs).with_name(name)
    if member.exists():
        member.unlink()
    member.symlink_to("other.yaml")
    member.with_name("other.yaml").write_text("operator: content\n")
    rejected(inputs, "lifecycle.metadata-symlink")
    assert member.is_symlink()

@pytest.mark.parametrize("name,content", [
    ("corpus-context.yaml", "[]\n"), ("corpus-context.yaml", "{}\n"), ("source.yaml", "binding: {}\n"),
    ("source.yaml", "null\n"),
])
def test_new_preparation_reports_malformed_existing_metadata_before_accessing_fields(inputs, name, content):
    inputs.update(branch="main")
    prepare_workspace(**inputs)
    context_path(inputs).with_name(name).write_text(content)
    rejected(inputs, "corpus.workspace-context-invalid")


def test_external_binding_prepares_only_metadata_and_reuses_authored_content(inputs, tmp_path):
    source = inputs["source_directory"]
    external = tmp_path / "external model"
    external.mkdir()
    inputs["model_directory"] = external
    assert not (source / ".assurance").exists()
    result = prepare_workspace(**inputs)
    assert result["model_root"] == str(external)
    assert sorted(p.name for p in external.iterdir()) == ["model"]
    (external / "model/retained.md").write_text("Authored content\n")
    before = snapshot(external)
    assert prepare_workspace(**inputs)["created"] == []
    assert snapshot(external) == before


@pytest.mark.parametrize("destination", ["source.yaml", "corpus-context.yaml"])
def test_partial_metadata_installation_is_preserved_and_retryable(inputs, monkeypatch, destination):
    publish = paths.atomic_write_at

    def interrupted(parent, name, content, **options):
        if name != destination:
            return publish(parent, name, content, **options)

        def fail_sync(_descriptor):
            raise OSError(errno.EIO, "injected installation failure")

        with monkeypatch.context() as fault:
            fault.setattr(os, "fsync", fail_sync)
            return publish(parent, name, content, **options)

    with monkeypatch.context() as patch:
        patch.setattr(paths, "atomic_write_at", interrupted)
        with pytest.raises(InputError, match="Completed additions:") as caught:
            prepare_workspace(**inputs)
    assert caught.value.code == "corpus.workspace-write-failed"
    root = context_path(inputs).parent.parent
    before = snapshot(root)
    assert "model/source.yaml" in before if destination == "corpus-context.yaml" else not before
    assert not list(root.rglob(".#workspace-*"))
    result = prepare_workspace(**inputs)
    assert result["outcome"] == "ready"
    after = snapshot(root)
    assert all(after[name] == value for name, value in before.items())
    assert sorted(after) == ["model/corpus-context.yaml", "model/source.yaml"]
    assert not any((root / name).exists() for name in ("construction", "review", "validation"))


@pytest.mark.parametrize("version", ["0.4.0", "0.5.0", "0.7.0"])
def test_older_layout_requires_explicit_rebuild_without_rewriting_metadata(inputs, version):
    context_path(inputs).parent.mkdir()
    context_path(inputs).write_text(f"layout_version: {version}\n")
    rejected(inputs, "lifecycle.update-required")



@pytest.mark.parametrize("remote,expected", [
    ("git@github-work:org/repo.git", None),
    ("ssh://git@github-work/org/repo.git", None),
    ("git@github.com:org/repo.git", "https://github.com/org/repo"),
    ("git@github.com:/org/repo.git", "https://github.com/org/repo"),
    ("ssh://git@git.example.org/org/repo.git", "https://git.example.org/org/repo"),
    ("https://token@github.com/org/repo.git", "https://github.com/org/repo"),
    ("https://github.com/org/repo.git/", "https://github.com/org/repo"),
])
def test_preparation_derives_only_available_canonical_remote_identity(inputs, monkeypatch, remote, expected):
    from continuous_assurance.model_workspace import lifecycle
    checkout = {"kind": "git", "branch": "main", "commit": None, "dirty": False}
    monkeypatch.setattr(lifecycle, "observe_checkout", lambda source: checkout)
    monkeypatch.setattr(lifecycle, "_git", lambda *args: remote.encode())
    prepare_workspace(**{**inputs, "repository_url": None})
    source = load_yaml(context_path(inputs).with_name("source.yaml"))
    assert source["repository"][0].get("url") == expected


@pytest.mark.parametrize("supplied,expected", [
    ("https://github.com/Org/Repo.git/", "https://github.com/Org/Repo"),
    ("git@github.com:/Org/Repo.git", "https://github.com/Org/Repo"),
    ("ssh://git@github.com//Org/Repo.git/", "https://github.com/Org/Repo"),
    ("urn:example:source", "urn:example:source"),
])
def test_preparation_normalizes_supplied_urls_and_reuses_equivalent_declarations(inputs, supplied, expected):
    prepare_workspace(**{**inputs, "repository_url": supplied})
    path = context_path(inputs).with_name("source.yaml")
    source = load_yaml(path)
    assert source["repository"][0]["url"] == expected
    # Existing equivalent declarations keep their bytes when preparation is repeated.
    source["repository"][0]["url"] = supplied
    path.write_text(yaml.safe_dump(source))
    before = snapshot(path.parent)
    assert prepare_workspace(**{**inputs, "repository_url": expected})["created"] == []
    assert snapshot(path.parent) == before
    rejected({**inputs, "repository_url": "https://github.com/other/repository"}, "corpus.workspace-identity-mismatch")


def test_repository_link_cannot_authorize_external_preparation(inputs, tmp_path, monkeypatch):
    source = inputs["source_directory"]
    external = tmp_path / "external-model"
    external.mkdir()
    (external / "private.txt").write_text("must remain unread and unchanged")
    (source / ".assurance").symlink_to(external, target_is_directory=True)
    original = paths._directory
    def checked(path, label):
        assert path != external, "External content must not be inspected before explicit selection"
        return original(path, label)
    monkeypatch.setattr(paths, "_directory", checked)
    before = snapshot(external)
    rejected({**inputs, "model_directory": None}, "corpus.workspace-unassociated")
    assert snapshot(external) == before


def test_source_directory_alone_does_not_select_a_model_outside_git(inputs):
    rejected({**inputs, "model_directory": None}, "corpus.workspace-unassociated")


@pytest.mark.parametrize('record', ['state', 'validation'])
def test_lifecycle_aliases_are_rejected_before_schema_validation(tmp_path, monkeypatch, record):
    from types import SimpleNamespace
    from continuous_assurance.model_lifecycle import authority
    from continuous_assurance.repository_files import InputError

    (tmp_path / f'{record}.yaml').write_text('a: &a [x]\nb: &b [*a, *a]\nc: [*b, *b]\n')
    workspace = SimpleNamespace(root=tmp_path, binding={'repository': 'repo:fixture'}, tooling=tmp_path)
    monkeypatch.setattr(authority, 'validate_payload',
                        lambda *a, **k: pytest.fail('Aliased record reached schema validation'))
    with pytest.raises(InputError, match='aliases') as failure:
        authority.read_record(workspace, f'{record}.yaml', f'model-lifecycle-{record}')
    assert failure.value.code == 'lifecycle.invalid-record'


@pytest.mark.skipif(os.name != "nt", reason="Requires a real NTFS model junction")
def test_external_junction_requires_explicit_selection(tmp_path):
    import _winapi
    from continuous_assurance.model_workspace.paths import resolve_roots

    source, external = tmp_path / "source", tmp_path / "external"
    source.mkdir()
    external.mkdir()
    _winapi.CreateJunction(str(external), str(source / ".assurance"))
    with pytest.raises(InputError) as denied:
        resolve_roots(source, ".")
    assert denied.value.code == "corpus.workspace-unassociated"
    assert resolve_roots(source, ".", model_directory=external)[-1] == external
