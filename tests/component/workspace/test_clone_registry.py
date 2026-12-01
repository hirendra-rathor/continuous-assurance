"""Exercise private registry identity, preservation, and process locking at component level.

Real Git worktrees and disposable profiles cover aliases, alternate checkouts,
and the visible staging file. POSIX cases check guard permissions and ownership.
Child processes verify contention and crash recovery.
"""

import json
import os
import stat

import pytest

from continuous_assurance.file_boundary import reading_within
from continuous_assurance.model_workspace.clone import common_git_directory, find_clone, worktree_git_directory
from continuous_assurance.model_workspace.registry import ca_home, registered, registered_binding, registration, selected
from continuous_assurance.repository_files import InputError
from tests.lifecycle_test_support import git


@pytest.fixture
def clone(tmp_path, monkeypatch):
    profile = tmp_path.resolve() / "profile"
    profile.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(profile))
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-qb", "main")
    git(source, "-c", "user.name=Example", "-c", "user.email=test@example.org",
        "commit", "--allow-empty", "-qm", "Fixture")
    return source


def grant(root):
    info = root.stat()
    return root, (info.st_dev, info.st_ino)


@pytest.mark.parametrize("managed_section", ["", r'"cl\u006fnes": {}, '], ids=["settings-only", "existing-clones"])
def test_registration_preserves_other_profile_settings(clone, tmp_path, managed_section):
    ca_home().mkdir(mode=0o700)
    path = ca_home() / "config.json"
    settings = '"preferences": {"clones": [null, "a,b:c"], "threshold": 0.1234567890123456789}'
    original = f'{{{settings}, {managed_section}"enabled": false}}\n'
    path.write_text(original)
    path.chmod(0o600)

    with pytest.raises(InputError) as missing:
        selected(clone)
    assert missing.value.code == "corpus.workspace-unassociated"
    assert path.read_text() == original
    for destination in (None, tmp_path / "shared"):
        with registration(clone, destination, associate=destination is not None) as result:
            result.model.mkdir()
        assert selected(clone) == registered_binding(clone).selection == result
        published = path.read_text()
        assert settings in published
        assert json.loads(published) == {
            **json.loads(original),
            "clones": {str(find_clone(clone).common): {
                "clone_id": result.clone_id, "model_directory": str(result.model),
            }},
        }


@pytest.mark.parametrize("existing", [False, True], ids=["new-file", "existing-file"])
def test_registration_uses_settings_saved_during_preparation(clone, existing):
    ca_home().mkdir(mode=0o700)
    path = ca_home() / "config.json"
    if existing:
        path.write_text('{"threshold": 1}')
        path.chmod(0o600)
    with registration(clone, None) as result:
        result.model.mkdir()
        edit = path.with_suffix(".tmp")
        edit.write_text('{"threshold": 0.1234567890123456789}')
        edit.chmod(0o600)
        edit.replace(path)
    assert '"threshold": 0.1234567890123456789' in path.read_text()
    assert selected(clone) == result


@pytest.mark.parametrize(("edit", "code"), [
    ("remove", "corpus.workspace-registry-busy"),
    ("change-mapping", "corpus.workspace-registry-busy"),
    ("invalid-json", "corpus.workspace-registry-invalid"),
])
def test_registration_preserves_conflicting_editor_changes(clone, edit, code):
    ca_home().mkdir(mode=0o700)
    path = ca_home() / "config.json"
    path.write_text("{}\n")
    path.chmod(0o600)
    with pytest.raises(InputError) as error:
        with registration(clone, None) as result:
            result.model.mkdir()
            if edit == "remove":
                path.unlink()
            elif edit == "change-mapping":
                other = {"clone_id": "other", "model_directory": str(clone.parent / "other-model")}
                path.write_text(json.dumps({"clones": {str(clone / ".git"): other}}))
            else:
                path.write_text("{")
            saved = path.read_bytes() if path.exists() else None
    assert error.value.code == code
    assert (path.read_bytes() if path.exists() else None) == saved
    assert result.model.is_dir()
    assert not (ca_home() / "config.lock").exists()


def test_registration_keeps_utf8_bom_and_crlf_from_an_editor(clone, tmp_path):
    ca_home().mkdir(mode=0o700)
    path = ca_home() / "config.json"
    settings = b'  "preferences": {}\r\n'
    path.write_bytes(b'\xef\xbb\xbf{\r\n' + settings + b'}\r\n')
    path.chmod(0o600)

    for destination in (None, tmp_path / "shared"):
        with registration(clone, destination, associate=destination is not None) as result:
            result.model.mkdir()
        assert selected(clone) == result
        raw = path.read_bytes()
        assert raw.startswith(b'\xef\xbb\xbf{\r\n  "clones": ')
        assert raw.endswith(settings + b'}\r\n')
        assert b'\n' not in raw.replace(b'\r\n', b'')


@pytest.mark.skipif(os.name == "nt", reason="POSIX file permissions")
def test_user_created_config_reports_permission_repair(clone):
    ca_home().mkdir(mode=0o700)
    path = ca_home() / "config.json"
    path.write_text('{"preferences": {}}')
    path.chmod(0o644)
    with pytest.raises(InputError) as error:
        with registration(clone, None):
            pytest.fail("world-readable configuration reached model preparation")
    assert error.value.code == "corpus.workspace-registry-invalid"
    assert str(path) in str(error.value)
    assert "chmod 600 ~/.continuous-assurance/config.json" in str(error.value)
    assert not (ca_home() / "models").exists()
    path.chmod(0o600)
    with registration(clone, None) as selection:
        selection.model.mkdir()
    assert selected(clone) == selection


@pytest.mark.skipif(os.name == "nt", reason="POSIX creation modes and umask")
def test_registration_creates_private_guard_under_permissive_umask(clone):
    previous_umask = os.umask(0)
    try:
        with registration(clone, None) as selection:
            selection.model.mkdir()
    finally:
        os.umask(previous_umask)
    home = ca_home()
    for directory in (home, home / "state"):
        assert stat.S_IMODE(directory.stat().st_mode) == 0o700
        assert directory.stat().st_uid == os.getuid()
    for file in (home / "state/clone-registry.guard", home / "config.json"):
        assert stat.S_IMODE(file.stat().st_mode) == 0o600
        assert file.stat().st_uid == os.getuid()


@pytest.mark.skipif(os.name == "nt", reason="POSIX group-write permission")
def test_registration_rejects_writable_guard_directory_before_recovery(clone):
    with registration(clone, None) as selection:
        selection.model.mkdir()
    home = ca_home()
    before = (home / "config.json").read_bytes()
    stage = home / "config.lock"
    stage.write_text("interrupted write")
    stage.chmod(0o600)
    state = home / "state"
    state.chmod(0o770)
    try:
        with pytest.raises(InputError) as error:
            with registration(clone, None):
                pytest.fail("registration accepted a group-writable guard directory")
        assert error.value.code == "corpus.workspace-registry-invalid"
        assert stage.read_text() == "interrupted write"
        assert (home / "config.json").read_bytes() == before
    finally:
        state.chmod(0o700)


def test_linked_worktree_and_independent_clone(clone, tmp_path):
    work = tmp_path / "feature"
    git(clone, "worktree", "add", "-qb", "feature", str(work))
    other = tmp_path / "independent"
    git(clone, "clone", "-q", str(clone), str(other))
    with pytest.raises(InputError, match="associate-model"):
        selected(work)
    assert not ca_home().exists()
    with registration(work, None) as initial:
        initial.model.mkdir()
    assert selected(clone).model == initial.model
    assert selected(work).source == work
    assert registered_binding(clone).selection == selected(clone)
    linked = registered_binding(work)
    assert linked.selection == selected(work) and linked.current()
    with pytest.raises(InputError) as unrelated:
        registered_binding(other)
    assert unrelated.value.code == "corpus.workspace-unassociated"
    directory = find_clone(work).common
    with pytest.raises(InputError) as wrong_clone:
        registered(other, directory)
    assert wrong_clone.value.code == "corpus.workspace-layout-unsupported"
    with reading_within(dict([grant(work)])):
        admin = worktree_git_directory(work)
        with pytest.raises(InputError, match="authorized directory"):
            common_git_directory(admin)
    with reading_within(dict([grant(admin)])):
        assert common_git_directory(admin) == directory
    git(clone, "worktree", "remove", str(work))
    assert not linked.current()
    assert selected(clone).model == initial.model
    with registration(other, None) as second:
        second.model.mkdir()
    assert selected(other).clone_id != initial.clone_id
    assert set(json.loads((ca_home() / "config.json").read_text())["clones"]) == {
        str(directory), str(find_clone(other).common)}


def test_reader_checks_reciprocal_worktree_membership(clone, tmp_path):
    with registration(clone, None) as initial:
        initial.model.mkdir()
    work = tmp_path / "linked"
    git(clone, "worktree", "add", "--detach", str(work))
    binding = registered_binding(work)
    other = tmp_path / "other"
    other.mkdir()
    (other / ".git").write_bytes((work / ".git").read_bytes())
    with pytest.raises(InputError) as unrelated:
        registered_binding(other)
    assert unrelated.value.code == "corpus.workspace-unassociated"
    # Git also supports relative pointers on both sides of the link.
    (binding.admin / "gitdir").write_text(os.path.relpath(work / ".git", binding.admin) + "\n")
    (work / ".git").write_text("gitdir: " + os.path.relpath(binding.admin, work) + "\n")
    assert registered_binding(work) == binding and binding.current()
    assert registered(work, binding.common) == binding.selection
    with registration(work, None) as repeated:
        assert repeated == binding.selection
    (work / ".git").write_text("gitdir: " + str(binding.common) + "\n")
    assert not binding.current()
    with pytest.raises(InputError) as stale:
        registered_binding(work)
    assert stale.value.code == "corpus.workspace-layout-unsupported"


@pytest.mark.parametrize("failure", [OSError, ValueError, RuntimeError])
def test_failed_worktree_confirmation_reports_layout_and_preserves_storage(clone, tmp_path, monkeypatch, failure):
    with registration(clone, None) as initial:
        initial.model.mkdir()
    work = tmp_path / "linked"
    git(clone, "worktree", "add", "--detach", str(work))
    registry = ca_home() / "config.json"
    before = registry.read_bytes()
    destination = tmp_path / "other-model"

    def unavailable(*args):
        raise failure("worktree administrative record unavailable")

    monkeypatch.setattr("continuous_assurance.model_workspace.registry.confirms_worktree", unavailable)
    with pytest.raises(InputError) as lookup:
        selected(work)
    assert lookup.value.code == "corpus.workspace-layout-unsupported"
    assert isinstance(lookup.value.__cause__, failure)
    for target in (None, destination):
        with pytest.raises(InputError) as write:
            with registration(work, target, associate=target is not None):
                pytest.fail("unverified worktree reached model preparation")
        assert write.value.code == "corpus.workspace-layout-unsupported"
    assert registry.read_bytes() == before and not destination.exists()
    assert not list(initial.model.iterdir())


@pytest.mark.parametrize("layout", ["submodule", "separate-git-dir"])
def test_registered_main_worktrees_use_git_recorded_backlinks(clone, tmp_path, layout):
    if layout == "submodule":
        git(clone, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(clone), "sub")
        source = clone / "sub"
    else:
        source = tmp_path / "separate # source"
        git(clone, "clone", "-q", "--separate-git-dir", str(tmp_path / "metadata"), str(clone), str(source))
        common = find_clone(source).common
        git(clone, "config", "--file", str(common / "config"), "core.worktree", str(source))
    with registration(source, None) as selection:
        selection.model.mkdir()
    binding = registered_binding(source)
    assert binding.selection == selected(source) and binding.current()
    copied = tmp_path / "copied-pointer"
    copied.mkdir()
    (copied / ".git").write_text("gitdir: " + str(binding.common) + "\n")
    with pytest.raises(InputError) as unregistered:
        registered_binding(copied)
    assert unregistered.value.code == "corpus.workspace-layout-unsupported"
    git(clone, "config", "--file", str(binding.common / "config"), "core.worktree", str(copied))
    assert not binding.current()


@pytest.mark.parametrize("config", ["no-backlink", "git-named-directory", "include", "malformed", "oversized"])
def test_unverifiable_registered_layout_reports_recovery_without_reading_model(clone, tmp_path, config):
    source, common = tmp_path / "separate", tmp_path / "metadata"
    if config == "git-named-directory":
        common.mkdir()
        common = common / ".git"
    git(clone, "clone", "-q", "--separate-git-dir", str(common), str(clone), str(source))
    with pytest.raises(InputError, match="core.worktree") as first:
        with registration(source, None):
            pytest.fail("unverified worktree allocated a personal model")
    assert first.value.code == "corpus.workspace-layout-unsupported" and not ca_home().exists()
    git(clone, "config", "--file", str(common / "config"), "core.worktree", str(source))
    with registration(source, None) as selection:
        selection.model.mkdir()
    assert selected(source) == selection
    git(clone, "config", "--file", str(common / "config"), "--unset", "core.worktree")
    if config == "include":
        git(clone, "config", "--file", str(common / "config"), "include.path", str(tmp_path / "unavailable-include"))
    elif config == "malformed":
        (common / "config").write_text("[unterminated")
    elif config == "oversized":
        with (common / "config").open("a") as stream:
            stream.write("#" * 65537)
    selection.model.rmdir()
    with pytest.raises(InputError, match="core.worktree") as lookup:
        registered(source, common)
    assert lookup.value.code == "corpus.workspace-layout-unsupported"
    with pytest.raises(InputError) as unsupported:
        registered_binding(source)
    assert unsupported.value.code == "corpus.workspace-layout-unsupported"
    assert "core.worktree" in str(unsupported.value)


@pytest.mark.parametrize("config", ["defaults", "core-case", "includeif", "inline-comment", "json-escape"])
def test_main_backlink_rejects_config_with_different_git_semantics(clone, config):
    with registration(clone, None) as selection:
        selection.model.mkdir()
    raw = {
        "defaults": f"[DEFAULT]\nworktree = {clone}\n[core]\nbare = false\n",
        "core-case": f"[Core]\nworktree = {clone.parent / 'different'}\n",
        "includeif": f"[includeIf.gitdir:/]\npath = missing\n[core]\nworktree = {clone}\n",
        "inline-comment": f"[core]\nworktree = {clone} # comment\n",
        "json-escape": '[core]\nworktree = "' + str(clone).replace("source", r"s\u006furce") + '"\n',
    }[config]
    (clone / ".git/config").write_text(raw)
    selection.model.rmdir()
    with pytest.raises(InputError) as unsupported:
        registered_binding(clone)
    assert unsupported.value.code == "corpus.workspace-layout-unsupported"


@pytest.mark.parametrize("stale", ["main", "other-clone", "same-clone"])
def test_stale_candidates_do_not_hide_the_current_registered_worktree(clone, tmp_path, stale):
    with registration(clone, None) as old:
        old.model.mkdir()
    source = tmp_path / "reused"
    if stale == "main":
        source = clone
        moved = tmp_path / "moved"
        clone.rename(moved)
        owner = tmp_path / "z-owner"
        git(moved, "clone", "-q", str(moved), str(owner))
    else:
        git(clone, "worktree", "add", "--detach", str(source))
        source.rename(tmp_path / "moved")
        owner = clone
        if stale == "other-clone":
            owner = tmp_path / "z-owner"
            git(clone, "clone", "-q", str(clone), str(owner))
    with registration(owner, None) as active:
        active.model.mkdir(exist_ok=True)
    git(owner, "worktree", "add", "--force", "--detach", str(source))
    binding = registered_binding(source)
    assert binding.selection == selected(source)
    assert binding.selection.model == active.model and binding.current()
    with reading_within(binding.directories):
        assert binding.admin == worktree_git_directory(source)



def test_duplicate_verified_registry_entries_reject_before_model_access(clone):
    with registration(clone, None) as selection:
        selection.model.mkdir()
    path = ca_home() / "config.json"
    entries = json.loads(path.read_text())
    key, = entries["clones"]
    entries["clones"][key + "/"] = {**entries["clones"][key], "clone_id": "duplicate"}
    path.write_text(json.dumps(entries))
    selection.model.rmdir()
    with pytest.raises(InputError) as ambiguous:
        registered_binding(clone)
    assert ambiguous.value.code == "corpus.workspace-ambiguous"

def test_verified_candidate_preserves_model_selection_failure(clone):
    with registration(clone, None) as selection:
        selection.model.mkdir()
    selection.model.rmdir()
    with pytest.raises(FileNotFoundError):
        registered_binding(clone)

def test_conflicts_and_failed_reassociation_preserve_existing_model(clone, tmp_path):
    with registration(clone, None) as first:
        first.model.mkdir()
    path = ca_home() / "config.json"
    before = path.read_bytes()
    shared = tmp_path / "shared"
    with pytest.raises(InputError, match="already selects"):
        with registration(clone, shared):
            pytest.fail("conflicting creation reached preparation")
    with pytest.raises(ValueError, match="invalid fixture"):
        with registration(clone, shared, associate=True):
            raise ValueError("invalid fixture")
    assert path.read_bytes() == before
    shared.mkdir()
    with registration(clone, shared, associate=True) as new:
        assert new.clone_id == first.clone_id
    assert selected(clone).model == shared
    assert first.model.is_dir()
    before_time = path.stat().st_mtime_ns
    with registration(clone, shared, associate=True):
        pass
    assert path.stat().st_mtime_ns == before_time
    shared.rmdir()
    with pytest.raises(InputError, match="unavailable"):
        with registration(clone, None):
            pytest.fail("missing registered selection was recreated")


@pytest.mark.parametrize("location", ["source", "metadata", "sibling", "parent", "state"])
def test_producer_cannot_overlap_other_roots(clone, tmp_path, location):
    sibling = tmp_path / "feature"
    git(clone, "worktree", "add", "-qb", "feature", str(sibling))
    dest = {"source": clone / "model", "metadata": clone / ".git/model", "sibling": sibling / "model",
            "parent": tmp_path, "state": ca_home() / "state/model"}[location]
    with pytest.raises(InputError) as error:
        with registration(clone, dest):
            pytest.fail("overlapping destination accepted")
    assert error.value.code == "corpus.workspace-path-invalid"
    assert not (ca_home() / "config.json").exists()


def test_new_destination_uses_the_identity_of_its_existing_state_parent(clone, tmp_path):
    with registration(clone, None) as initial:
        initial.model.mkdir()
    plain = tmp_path / "plain"
    plain.mkdir()
    alias = ca_home() / "STATE"
    destination = alias / "new-model"
    if not alias.exists():
        alias.mkdir()
        with registration(plain, destination) as selection:
            assert selection.model == destination
        with registration(clone, destination, associate=True) as selection:
            selection.model.mkdir()
        assert selected(clone).model == destination
        return
    assert alias.samefile(ca_home() / "state")
    registry = ca_home() / "config.json"
    before = registry.read_bytes()
    for source in (clone, plain):
        with pytest.raises(InputError) as refused:
            with registration(source, destination, associate=source == clone):
                pytest.fail("writer received a destination beneath private state")
        assert refused.value.code == "corpus.workspace-path-invalid"
    assert registry.read_bytes() == before and not destination.exists()


def test_stored_overlap_is_rejected_on_read_and_can_be_reassociated(clone, tmp_path):
    with registration(clone, None) as initial:
        initial.model.mkdir()
    registry = ca_home() / "config.json"
    data = json.loads(registry.read_text())
    legacy = ca_home() / "state" / "older-model"
    legacy.mkdir()
    entry, = data["clones"].values()
    alias = ca_home() / "STATE" / legacy.name
    entry["model_directory"] = str(alias if alias.exists() else legacy)
    registry.write_text(json.dumps(data))
    before = registry.read_bytes()
    plain = tmp_path / "plain"
    plain.mkdir()
    for read in (lambda: selected(clone), lambda: registered_binding(clone)):
        with pytest.raises(InputError, match="private CA state") as refused:
            read()
        assert refused.value.code == "corpus.workspace-path-invalid"
        assert entry["model_directory"] in str(refused.value) and "ca associate-model" in str(refused.value)
    with pytest.raises(InputError, match="private CA state") as explicit:
        selected(plain, legacy)
    assert "registered" not in str(explicit.value)
    with pytest.raises(InputError, match="private CA state") as writer:
        with registration(clone, None):
            pytest.fail("writer reused a private-state destination")
    assert entry["model_directory"] in str(writer.value) and "ca associate-model" in str(writer.value)
    assert registry.read_bytes() == before and not list(legacy.iterdir())
    with registration(clone, initial.model, associate=True):
        pass
    assert selected(clone) == initial and legacy.is_dir()


def test_explicit_source_cannot_claim_an_absent_private_name(clone, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    home = ca_home()
    for destination in (home, home.with_name(home.name.upper()), home / "state" / "model",
                        home / "models", home / "config.json", home / "CONFIG.LOCK"):
        with pytest.raises(InputError, match="private CA state") as refused:
            with registration(plain, destination):
                pytest.fail("explicit destination claimed a private name")
        assert refused.value.code == "corpus.workspace-path-invalid"
    assert not home.exists()


@pytest.mark.parametrize("data", [
    "not json", "[]", '{"settings": NaN}', '{"settings": {}, "clones": null}',
    '{"clones":{},"clones":{}}', '{"clones":{"/git":{"clone_id":"../bad","model_directory":"/m"}}}',
])
def test_malformed_store_is_preserved(clone, data):
    ca_home().mkdir(mode=0o700)
    path = ca_home() / "config.json"
    path.write_text(data)
    path.chmod(0o600)
    with pytest.raises(InputError) as error:
        registered(clone, find_clone(clone).common)
    assert error.value.code == "corpus.workspace-registry-invalid"
    assert str(path) in str(error.value)
    with pytest.raises(InputError) as write:
        with registration(clone, None):
            pytest.fail("invalid configuration reached model preparation")
    assert write.value.code == "corpus.workspace-registry-invalid"
    assert path.read_text() == data


@pytest.mark.parametrize("name", ["config.lock", "CONFIG.LOCK"])
def test_model_directory_cannot_take_the_absent_staging_name(clone, tmp_path, name):
    home = ca_home()
    home.mkdir(mode=0o700)
    alias = tmp_path / "ca-home-alias"
    alias.symlink_to(home, target_is_directory=True)
    destination = alias / name
    if name.isupper() and not (tmp_path / "CA-HOME-ALIAS").exists():
        # Two distinct names remain valid on a case-sensitive filesystem.
        with registration(clone, destination) as selection:
            selection.model.mkdir()
        assert selected(clone).model == destination.resolve()
    else:
        with pytest.raises(InputError) as error:
            with registration(clone, destination):
                pytest.fail("the model would occupy the registry staging path")
        assert error.value.code == "corpus.workspace-path-invalid"
        assert not destination.exists()


@pytest.mark.parametrize("name", ["config.lock.", "config.lock ", "CONFIG.LOCK. "])
def test_model_directory_respects_platform_staging_name_aliases(clone, name):
    stage = ca_home() / "config.lock"
    destination = ca_home() / name
    if os.name == "nt":
        with pytest.raises(InputError) as error:
            with registration(clone, destination):
                pytest.fail("a Windows alias could occupy the registry staging path")
        assert error.value.code == "corpus.workspace-path-invalid"
        assert not stage.exists() and not destination.exists()
        assert not (ca_home() / "config.json").exists()
    else:
        with registration(clone, destination) as selection:
            selection.model.mkdir()
        assert selected(clone).model == destination
        assert destination.is_dir() and not stage.exists()


def test_registry_stage_exists_only_during_publication(clone, monkeypatch):
    home = ca_home()
    stage = home / "config.lock"
    observed_sizes = []
    sync = os.fsync

    def observe(fd):
        info = os.fstat(fd)
        if stat.S_ISREG(info.st_mode):
            assert stage.name in os.listdir(home)
            assert not (home / "config.json").exists()
            if os.name != "nt":
                assert info.st_mode & 0o077 == 0
            observed_sizes.append(info.st_size)
        sync(fd)

    monkeypatch.setattr(os, "fsync", observe)
    with registration(clone, None) as initial:
        assert not stage.exists()
        initial.model.mkdir()
    assert not stage.exists()
    assert selected(clone) == initial
    with registration(clone, None):
        assert not stage.exists()
    assert observed_sizes == [(home / "config.json").stat().st_size]
    assert not stage.exists()


def test_failed_registry_publication_can_retry_without_losing_other_clones(clone, tmp_path, monkeypatch):
    with registration(clone, None) as initial:
        initial.model.mkdir()
    registry_path = ca_home() / "config.json"
    original = registry_path.read_bytes()
    second = tmp_path / "second"
    git(clone, "clone", "-q", str(clone), str(second))
    shared = tmp_path / "shared"
    shared.mkdir()
    with registration(second, shared, associate=True):
        with pytest.raises(InputError) as concurrent:
            with registration(clone, None):
                pytest.fail("a concurrent registration acquired the active lock")
        assert concurrent.value.code == "corpus.workspace-registry-busy"
    committed = registry_path.read_bytes()
    assert committed != original and selected(second).model == shared

    stage = ca_home() / "config.lock"

    def write_failure(fd):
        assert stage.name in os.listdir(ca_home())
        assert selected(clone) == initial
        with pytest.raises(InputError) as busy:
            with registration(second, shared, associate=True):
                pytest.fail("a contender entered during publication")
        assert busy.value.code == "corpus.workspace-registry-busy"
        assert stage.name in os.listdir(ca_home())
        raise OSError("failed publication")

    with monkeypatch.context() as fault:
        fault.setattr(os, "fsync", write_failure)
        with pytest.raises(InputError, match="failed publication") as failure:
            with registration(clone, shared, associate=True):
                pass
        assert failure.value.code == "corpus.workspace-registry-invalid"
    assert not stage.exists()
    assert registry_path.read_bytes() == committed
    with registration(clone, shared, associate=True):
        pass
    assert selected(clone).model == selected(second).model == shared
    assert selected(clone).clone_id == initial.clone_id


def test_replaced_model_link_requires_an_explicit_association(clone, tmp_path):
    with registration(clone, None) as initial:
        initial.model.mkdir()
    original = initial.model.with_name("preserved-model")
    initial.model.rename(original)
    initial.model.symlink_to(original, target_is_directory=True)
    with pytest.raises(InputError) as stale:
        with registration(clone, None):
            pytest.fail("a producer reused a replaced model")
    assert stale.value.code == "corpus.workspace-access-denied"
    with registration(clone, original, associate=True):
        pass
    assert selected(clone).model == original


def test_host_profile_alias_uses_physical_private_state(clone, tmp_path, monkeypatch):
    profile = ca_home().parent
    alias = tmp_path / "profile-alias"
    alias.symlink_to(profile, target_is_directory=True)
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(alias))
    with registration(clone, None) as initial:
        initial.model.mkdir()
    assert initial.model == profile / ".continuous-assurance/models" / initial.clone_id
    assert initial.model == initial.model.resolve()
    assert selected(clone) == initial
    with registration(clone, None) as repeated:
        assert repeated == initial
    with pytest.raises(InputError) as overlap:
        with registration(clone, alias / ".continuous-assurance/state/model", associate=True):
            pytest.fail("profile spelling bypassed private-state containment")
    assert overlap.value.code == "corpus.workspace-path-invalid"


def test_profile_resolution_does_not_authorize_a_linked_ca_home(clone, tmp_path):
    elsewhere = tmp_path / "other-private-state"
    elsewhere.mkdir()
    ca_home().symlink_to(elsewhere, target_is_directory=True)
    with pytest.raises(InputError) as unsafe:
        with registration(clone, None):
            pytest.fail("private state followed a symlink beneath the user profile")
    assert unsafe.value.code == "corpus.workspace-registry-invalid"
    assert not list(elsewhere.iterdir())


@pytest.mark.parametrize("kind", ["link", "directory"])
def test_registry_recovery_preserves_unsafe_stage(clone, tmp_path, kind):
    ca_home().mkdir(mode=0o700)
    stage = ca_home() / "config.lock"
    if kind == "link":
        target = tmp_path / "operator-file"
        target.write_text("preserve")
        stage.symlink_to(target)
    else:
        stage.mkdir()
        target = stage / "operator-file"
        target.write_text("preserve")
    with pytest.raises(InputError) as error:
        with registration(clone, None):
            pytest.fail("unsafe staging path admitted a writer")
    assert error.value.code == "corpus.workspace-registry-invalid"
    assert stage.exists() and target.read_text() == "preserve"
    assert not (ca_home() / "config.json").exists()


def test_registration_keeps_private_guard_outside_source_worktrees(clone):
    ca_home().mkdir(mode=0o700)
    work = ca_home() / "state"
    git(clone, "worktree", "add", "-qb", "feature", str(work))
    with pytest.raises(InputError) as error:
        with registration(clone, None):
            pytest.fail("registration created its guard inside a source worktree")
    assert error.value.code == "corpus.workspace-path-invalid"
    assert list(work.iterdir()) == [work / ".git"]


def test_registry_lock_excludes_another_process_and_recovers_after_exit(clone, tmp_path):
    import subprocess
    import sys

    other = tmp_path / "second-clone"
    git(clone, "clone", "-q", str(clone), str(other))
    probe = '''
import os, sys
from pathlib import Path
from continuous_assurance.model_workspace.registry import registration
from continuous_assurance.repository_files import InputError
try:
    # Exit after flushing the stage and before publishing it or running cleanup.
    sync = os.fsync
    def interrupt(fd):
        sync(fd)
        os._exit(17)
    os.fsync = interrupt
    with registration(Path(sys.argv[1]), None) as selection:
        selection.model.mkdir()
except InputError as exc:
    print(exc.code)
    raise SystemExit(2)
'''
    with registration(clone, None) as initial:
        initial.model.mkdir()
        blocked = subprocess.run([sys.executable, "-I", "-c", probe, str(other)],
                                 capture_output=True, text=True, timeout=15)
        assert blocked.returncode == 2 and blocked.stdout.strip() == "corpus.workspace-registry-busy"
    registry = ca_home() / "config.json"
    stage = ca_home() / "config.lock"
    before = registry.read_bytes()
    exited = subprocess.run([sys.executable, "-I", "-c", probe, str(other)],
                            capture_output=True, text=True, timeout=15)
    assert exited.returncode == 17, exited.stdout + exited.stderr
    assert registry.read_bytes() == before
    assert str(find_clone(other).common) in json.loads(stage.read_bytes())["clones"]
    assert selected(clone) == initial and stage.exists()
    # Even a matching registration recovers the stage without republishing it.
    with registration(clone, None):
        assert not stage.exists()
    assert registry.read_bytes() == before
    with registration(other, None) as resumed:
        assert resumed.model.is_dir()
    assert selected(clone) == initial
    assert selected(other) == resumed and not stage.exists()
