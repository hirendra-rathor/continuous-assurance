"""Setup transaction component tests cover rollback, interruption, and ownership.

Real files and kernel locks are used. Fault injection controls only publication
boundaries; a subprocess exits without cleanup to qualify journal recovery.
"""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from continuous_assurance import setup_transaction as transactions
from continuous_assurance._tools.runtime_checks import InstallationError


def test_file_directory_addition_and_removal_publish_together(tmp_path):
    old = tmp_path / "skills/owned"
    old.mkdir(parents=True)
    (old / "SKILL.md").write_text("old")
    source = tmp_path / "staged"
    source.mkdir()
    (source / "SKILL.md").write_text("new")
    removed = tmp_path / "retired"
    removed.write_text("owned alias")
    config = tmp_path / "config"
    transaction = transactions.Transaction(tmp_path / "transaction", [old, config, removed])
    assert transaction.apply({old: source, config: b"new config", removed: None}) == {old, config, removed}
    assert (old / "SKILL.md").read_text() == "new"
    assert config.read_bytes() == b"new config" and not removed.exists()
    assert not transaction.root.exists()
    assert not list(tmp_path.rglob(".#ca-setup-*"))
    assert transaction.apply({old: source, config: b"new config", removed: None}) == set()


def test_failed_publication_restores_all_prior_bytes(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.write_bytes(b"old first")
    second.write_bytes(b"old second")
    publish = transactions.publish
    failed = False
    def failure(source, target, token, **options):
        nonlocal failed
        if target == second and not failed:
            failed = True
            raise OSError("injected second publication failure")
        return publish(source, target, token, **options)
    monkeypatch.setattr(transactions, "publish", failure)
    transaction = transactions.Transaction(tmp_path / "transaction", [first, second])
    with pytest.raises(OSError, match="injected"):
        transaction.apply({first: b"new first", second: b"new second"})
    assert first.read_bytes() == b"old first" and second.read_bytes() == b"old second"
    assert not transaction.root.exists()


@pytest.mark.parametrize("kind", ["file", "directory"])
def test_process_interruption_recovers_on_next_invocation(tmp_path, kind):
    target, journal = tmp_path / "config", tmp_path / "transaction"
    if kind == "directory":
        target.mkdir()
    content = target / "SKILL.md" if kind == "directory" else target
    content.write_bytes(b"old")
    script = '''
import os, sys
from pathlib import Path
from continuous_assurance import setup_transaction as t
publish = t.publish
def interrupted(*args, **options):
    publish(*args, **options)
    os._exit(78)
t.publish = interrupted
root = Path(sys.argv[1])
value = b"new"
if sys.argv[2] == "directory":
    value = root / "prepared"
    value.mkdir()
    (value / "SKILL.md").write_bytes(b"new")
t.Transaction(root / "transaction", [root / "config"]).apply({root / "config": value})
'''
    result = subprocess.run([sys.executable, "-c", script, str(tmp_path), kind], timeout=30)
    assert result.returncode == 78 and content.read_bytes() == b"new"
    transactions.Transaction(journal, [target]).recover()
    assert content.read_bytes() == b"old" and not journal.exists()


@pytest.mark.parametrize("change", ["edit", "delete"])
def test_concurrent_edit_is_preserved_while_other_entries_recover(tmp_path, monkeypatch, change):
    first, second = tmp_path / "first", tmp_path / "second"
    first.write_bytes(b"old first")
    second.write_bytes(b"old second")
    publish = transactions.publish
    edited = False
    def editing(source, target, token, **options):
        nonlocal edited
        publish(source, target, token, **options)
        if target == first and not edited:
            edited = True
            if change == "delete":
                second.unlink()
            else:
                second.write_bytes(b"concurrent user edit")
    monkeypatch.setattr(transactions, "publish", editing)
    transaction = transactions.Transaction(tmp_path / "transaction", [first, second])
    with pytest.raises(InstallationError, match="setup.concurrent-edit: Preserved external changes"):
        transaction.apply({first: b"new first", second: b"new second"})
    assert (not second.exists()) if change == "delete" else second.read_bytes() == b"concurrent user edit"
    assert first.read_bytes() == b"old first"
    assert not transaction.root.exists()
    monkeypatch.setattr(transactions, "publish", publish)
    transaction.recover()
    transaction.apply({first: b"retry first", second: b"retry second"})
    assert first.read_bytes() == b"retry first" and second.read_bytes() == b"retry second"


def test_recovery_keeps_both_versions_when_a_writer_fills_the_vacated_name(tmp_path, monkeypatch):
    target = tmp_path / "config"
    target.write_bytes(b"old settings")
    transaction = transactions.Transaction(tmp_path / "journal", [target])

    def competing_writer(source, path, token, **options):
        path.rename(path.with_name(f".#ca-setup-{token}-old"))
        path.write_bytes(b"host defaults")
        raise FileExistsError(path)

    monkeypatch.setattr(transactions, "publish", competing_writer)
    with pytest.raises(InstallationError, match="setup.concurrent-edit") as conflict:
        transaction.apply({target: b"requested settings"})
    original, = tmp_path.glob(".#ca-setup-*-old")
    assert str(original) in str(conflict.value)
    assert target.read_bytes() == b"host defaults" and original.read_bytes() == b"old settings"
    assert not transaction.root.exists()


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.skipif(os.name == "nt", reason="Injects interruption at the POSIX directory rename")
def test_interrupted_directory_rollback_can_resume(tmp_path, monkeypatch, existing):
    skill, config = tmp_path / "skill", tmp_path / "config"
    if existing:
        skill.mkdir()
        (skill / "SKILL.md").write_bytes(b"old")
    staged = tmp_path / "staged"
    staged.mkdir()
    (staged / "SKILL.md").write_bytes(b"new")
    config.write_bytes(b"old config")
    transaction = transactions.Transaction(tmp_path / "transaction", [skill, config])
    publish, rename = transactions.publish, Path.rename
    recovering = False

    def fail_config(source, target, token, **options):
        nonlocal recovering
        if target == config:
            recovering = True
            raise OSError("publication failed")
        publish(source, target, token, **options)

    def interrupt_rollback(path, target):
        result = rename(path, target)
        if recovering and path == skill:
            raise KeyboardInterrupt()
        return result

    with monkeypatch.context() as patch:
        patch.setattr(transactions, "publish", fail_config)
        patch.setattr(Path, "rename", interrupt_rollback)
        with pytest.raises(KeyboardInterrupt):
            transaction.apply({skill: staged, config: b"new config"})
    assert not skill.exists() and transaction.root.exists()
    transaction.recover()
    assert (skill / "SKILL.md").read_bytes() == b"old" if existing else not skill.exists()
    assert config.read_bytes() == b"old config"
    assert not transaction.root.exists()
    assert not list(tmp_path.rglob(".#ca-setup-*"))


def test_lock_and_unrecognized_journal_fail_closed(tmp_path):
    lock = tmp_path / "lock"
    with transactions.locked([lock]):
        with pytest.raises(InstallationError, match="setup.busy"):
            with transactions.locked([lock]):
                pytest.fail("Concurrent setup acquired the lock")
    root = tmp_path / "transaction"
    root.mkdir(mode=0o700)
    (root / "keep").write_text("unrelated")
    with pytest.raises(InstallationError, match="setup.ownership"):
        transactions.Transaction(root, []).recover()
    assert (root / "keep").read_text() == "unrelated"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="Requires a POSIX FIFO")
def test_nonregular_setup_input_names_the_offending_path(tmp_path):
    fifo = tmp_path / "incoming"
    os.mkfifo(fifo)
    with pytest.raises(InstallationError, match="setup.path: Refusing a nonregular file") as error:
        transactions.read_file(fifo)
    assert str(fifo) in str(error.value)


@pytest.mark.parametrize("line_ending", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_corrupted_journal_cannot_escape_permitted_destinations(tmp_path, line_ending):
    root = tmp_path / "transaction"
    root.mkdir(mode=0o700)
    (root / "owner").write_bytes(b"continuous-assurance-setup:v1" + line_ending)
    target = tmp_path / "config"
    target.write_text("user config")
    (root / "journal.json").write_text(json.dumps({"version": 1, "phase": "prepared", "entries": [
        {"path": str(target), "token": "../../escape", "before": None, "after": None}]}))
    with pytest.raises(InstallationError, match="incompatible journal"):
        transactions.Transaction(root, [target]).recover()
    assert target.read_text() == "user config"


@pytest.mark.parametrize("unsafe", ["root", "root-access", "ancestor"])
@pytest.mark.skipif(os.name == "nt", reason="Exercises POSIX ownership and mode bits")
def test_recovery_rejects_state_writable_by_other_accounts(tmp_path, unsafe):
    root = tmp_path / "transaction"
    root.mkdir(mode=0o700)
    (root / "before").mkdir(mode=0o700)
    (root / "owner").write_text("continuous-assurance-setup:v1\n")
    target = tmp_path / "config"
    token = "a" * 32
    preimage = root / "before" / token
    preimage.write_bytes(b"forged")
    journal = root / "journal.json"
    journal.write_text(json.dumps({"version": 1, "phase": "prepared", "entries": [
        {"path": str(target), "token": token, "before": transactions.digest(preimage), "after": None}]}))
    path = tmp_path if unsafe == "ancestor" else root
    path.chmod(path.stat().st_mode | (0o050 if unsafe == "root-access" else 0o020))
    with pytest.raises(InstallationError, match="setup.ownership"):
        transactions.Transaction(root, [target]).recover()
    assert not target.exists() and journal.exists()


@pytest.mark.skipif(os.name == "nt", reason="Exercises POSIX ownership and mode bits")
def test_recovery_rejects_state_owned_by_another_account(tmp_path, monkeypatch):
    root = tmp_path / "transaction"
    root.mkdir(mode=0o700)
    monkeypatch.setattr(transactions.os, "getuid", lambda: tmp_path.stat().st_uid + 1)
    with pytest.raises(InstallationError, match="setup.ownership"):
        transactions.Transaction(root, []).recover()


@pytest.mark.skipif(os.name == "nt", reason="Exercises POSIX ownership and mode bits")
def test_publication_and_atomic_write_create_private_files_before_writing(tmp_path, monkeypatch):
    from continuous_assurance.repository_files import atomic_write
    source, target = tmp_path / "source", tmp_path / "config"
    source.write_bytes(b"fake secret")
    source.chmod(0o4755)
    fdopen = os.fdopen
    observed = []

    def inspect(descriptor, mode, *args, **kwargs):
        if mode == "wb":
            info = os.fstat(descriptor)
            observed.append((info.st_mode & 0o7777, info.st_size))
        return fdopen(descriptor, mode, *args, **kwargs)

    monkeypatch.setattr(os, "fdopen", inspect)
    transactions.publish(source, target, "a" * 32)
    assert target.stat().st_mode & 0o7777 == 0o755
    target.chmod(0o4600)
    atomic_write(target, b"replacement secret", replace=True)
    assert target.stat().st_mode & 0o7777 == 0o600
    assert observed == [(0o600, 0), (0o600, 0)]


@pytest.mark.skipif(os.name == "nt", reason="Exercises POSIX ownership and mode bits")
def test_private_recovery_preserves_group_writable_images(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.write_bytes(b"old first")
    first.chmod(0o664)
    second.write_bytes(b"old second")
    publish = transactions.publish
    failed = False

    def fail_second(source, target, token, **options):
        nonlocal failed
        if target == second and not failed:
            failed = True
            raise OSError("injected publication failure")
        return publish(source, target, token, **options)

    monkeypatch.setattr(transactions, "publish", fail_second)
    transaction = transactions.Transaction(tmp_path / "transaction", [first, second])
    with pytest.raises(OSError, match="injected publication failure"):
        transaction.apply({first: b"new first", second: b"new second"})
    assert first.read_bytes() == b"old first" and first.stat().st_mode & 0o777 == 0o664
    assert second.read_bytes() == b"old second" and not transaction.root.exists()


@pytest.mark.skipif(os.name != "nt", reason="Requires handle-relative NTFS renames")
@pytest.mark.parametrize("arrival", ["edit-before-open", "new-after-displacement"])
def test_windows_profile_preserves_edits_during_publication(tmp_path, monkeypatch, arrival):
    from continuous_assurance import windows_files as nt

    target = tmp_path / "config"
    target.write_bytes(b"original")
    other = tmp_path / "registry"
    other.write_bytes(b"registered")
    transaction = transactions.Transaction(tmp_path / "journal", [other, target])
    child, rename = nt.child, nt.rename
    injected = False

    def editing(parent, name, **kwargs):
        nonlocal injected
        if (arrival == "edit-before-open" and name == target.name and not injected
                and kwargs.get("access", 0) & nt.con.DELETE):
            injected = True
            target.write_bytes(b"editor settings")
        return child(parent, name, **kwargs)

    def creating(fd, parent, name, **kwargs):
        nonlocal injected
        if (arrival == "new-after-displacement" and name == target.name and not injected
                and not target.exists()):
            injected = True
            target.write_bytes(b"editor settings")
        return rename(fd, parent, name, **kwargs)

    monkeypatch.setattr(nt, "child", editing)
    monkeypatch.setattr(nt, "rename", creating)
    with pytest.raises(InstallationError, match="setup.concurrent-edit") as conflict:
        transaction.apply({other: b"new registry", target: b"new settings"})
    assert injected and target.read_bytes() == b"editor settings"
    assert other.read_bytes() == b"registered" and not transaction.root.exists()
    if arrival == "new-after-displacement":
        original, = tmp_path.glob(".#ca-setup-*-old")
        assert str(original) in str(conflict.value) and original.read_bytes() == b"original"
        transaction.recover()
        assert original.read_bytes() == b"original"


@pytest.mark.skipif(os.name != "nt", reason="Requires real NTFS handle and process lifetimes")
def test_windows_crash_between_renames_restores_profile_and_releases_lock(tmp_path, monkeypatch):
    target = tmp_path / "config"
    target.write_bytes(b"old settings")
    code = """
import os, sys
from pathlib import Path
from continuous_assurance import setup_transaction as tx, windows_files as nt
root = Path(sys.argv[1])
rename = nt.rename
def interrupted(fd, parent, name, **options):
    rename(fd, parent, name, **options)
    if name.endswith('-old'):
        os._exit(78)
nt.rename = interrupted
with tx.locked([root / 'setup.lock']):
    tx.Transaction(root / 'journal', [root / 'config']).apply({root / 'config': b'new settings'})
"""
    result = subprocess.run([sys.executable, "-c", code, str(tmp_path)], timeout=30)
    assert result.returncode == 78 and not target.exists()
    with transactions.locked([tmp_path / "setup.lock"]):
        recovery = transactions.Transaction(tmp_path / "journal", [target])
        with monkeypatch.context() as patch:
            def interrupted(*args, **options):
                raise KeyboardInterrupt()
            patch.setattr(transactions, "publish", interrupted)
            with pytest.raises(KeyboardInterrupt):
                recovery.recover()
        assert not target.exists()
        recovery.recover()
    assert target.read_bytes() == b"old settings"
    assert not list(tmp_path.glob(".#ca-setup-*")) and not (tmp_path / "journal").exists()


@pytest.mark.skipif(os.name != "nt", reason="Exercises the NTFS read-only attribute")
@pytest.mark.parametrize("kind", ["config", "skill"])
def test_windows_cleanup_of_read_only_profile_preserves_other_links(tmp_path, kind):
    import stat

    target = tmp_path / kind
    if kind == "skill":
        target.mkdir()
        old = target / "SKILL.md"
        replacement = tmp_path / "prepared"
        replacement.mkdir()
        (replacement / old.name).write_bytes(b"updated")
    else:
        old = target
        replacement = b"updated"
    old.write_bytes(b"original")
    other_link = tmp_path / "user-copy"
    os.link(old, other_link)
    old.chmod(stat.S_IREAD)
    transaction = transactions.Transaction(tmp_path / "journal", [target])
    try:
        assert transaction.apply({target: replacement}) == {target}
        assert old.read_bytes() == b"updated"
        assert transaction.apply({target: replacement}) == set()
        assert other_link.read_bytes() == b"original"
        assert other_link.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY
        assert not transaction.root.exists() and not list(tmp_path.glob(".#ca-setup-*"))
    finally:
        other_link.chmod(stat.S_IWRITE)


@pytest.mark.skipif(os.name != "nt", reason="Requires NTFS delete-sharing rules")
@pytest.mark.parametrize("held", ["destination", "displaced", "journal-image"])
def test_windows_busy_setup_can_retry_after_handle_closes(tmp_path, monkeypatch, held):
    from contextlib import ExitStack
    from continuous_assurance import windows_files as nt

    target = tmp_path / "config"
    target.write_bytes(b"original")
    transaction = transactions.Transaction(tmp_path / "journal", [target])
    with ExitStack() as handles, monkeypatch.context() as patch:
        if held == "destination":
            handles.enter_context(nt.owned(nt.open_regular(target)))
        else:
            publish = transactions.publish

            def hold_displaced(source, path, token, **options):
                publish(source, path, token, **options)
                old = (path.with_name(f".#ca-setup-{token}-old") if held == "displaced"
                       else transaction.root / "before" / token)
                handles.enter_context(nt.owned(nt.open_regular(old)))

            patch.setattr(transactions, "publish", hold_displaced)
        with pytest.raises(InstallationError, match="setup.busy:.*retry setup"):
            transaction.apply({target: b"updated"})
        assert target.read_bytes() == (b"original" if held == "destination" else b"updated")
    transaction.apply({target: b"updated"})
    assert target.read_bytes() == b"updated" and not transaction.root.exists()
