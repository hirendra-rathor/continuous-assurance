"""LocalFiles acquisition rejects escapes and replacement races in every reader mode.

Size, growth, inventory, and aggregate limits apply to the same acquired files.
These filesystem units use real descriptors for bounded capture and atomic
publication, including staging collisions and invalid sibling names.
"""

import os
from contextlib import nullcontext

import pytest

from continuous_assurance.file_boundary import descend, open_directory, reading_within, require_unbounded_git
from continuous_assurance.repository_files import InputError, LocalFiles


def test_internal_links_read_and_external_roots_are_denied(tmp_path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    (allowed / "file").write_bytes(b"captured")
    (allowed / "link").symlink_to("file")
    with reading_within([allowed]):
        assert LocalFiles("r", allowed).read("link") == ("file", b"captured", (("link", b"file"),))
        with pytest.raises(InputError) as error:
            LocalFiles("r", tmp_path).read("secret")
        assert error.value.code == "corpus.workspace-access-denied"



@pytest.mark.parametrize("bounded_capture", [False, True])
@pytest.mark.parametrize("operation,replacement", [("read", "leaf"), ("read", "directory"),
    ("entry_info", "leaf"), ("entry_info", "directory"), ("directory_entries", "directory")])
@pytest.mark.skipif(os.name == "nt", reason="Injects a race at the POSIX openat boundary")
def test_replacement_after_inspection_cannot_read_external_bytes(tmp_path, monkeypatch, operation, replacement, bounded_capture):
    root = tmp_path / "allowed"
    child = root / "child"
    child.mkdir(parents=True)
    (child / "file").write_bytes(b"safe")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "file").write_bytes(b"secret")
    real_open = os.open
    armed = False

    def raced(path, flags, *args, **kwargs):
        nonlocal armed
        target = "file" if replacement == "leaf" else "child"
        if armed and path == target and "dir_fd" in kwargs:
            armed = False
            if replacement == "leaf":
                (child / "file").unlink()
                (child / "file").symlink_to(outside / "file")
            else:
                child.rename(root / "original")
                child.symlink_to(outside)
        return real_open(path, flags, *args, **kwargs)

    with reading_within([root]) if bounded_capture else nullcontext():
        monkeypatch.setattr(os, "open", raced)
        monkeypatch.setattr(os, "supports_dir_fd", os.supports_dir_fd | {raced})
        armed = True
        with pytest.raises(InputError):
            path = "child" if operation == "directory_entries" else "child/file"
            getattr(LocalFiles("r", root), operation)(path)
        assert not armed  # The rejection follows the hostile replacement, not a test/platform prerequisite.


def test_replaced_authorized_root_and_git_subprocess_fail_closed(tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    info = root.stat()
    root.rename(tmp_path / "previous")
    root.mkdir()
    with pytest.raises(InputError, match="replaced"):
        with reading_within({root: (info.st_dev, info.st_ino)}):
            pytest.fail("A replaced root must not be acquired")
    with reading_within([root]), pytest.raises(InputError, match="Git subprocesses"):
        require_unbounded_git()


def test_directory_boundary_rejects_lexical_parent_escape(tmp_path):
    root, outside = tmp_path / "allowed", tmp_path / "secret"
    root.mkdir()
    outside.mkdir()
    with reading_within([root]):
        with pytest.raises(InputError) as error:
            descriptor = open_directory(root / ".." / "secret")
            os.close(descriptor)
        assert error.value.code == "corpus.workspace-access-denied"


@pytest.mark.parametrize("part", ["..", ".", "", "/", "../secret"])
def test_descriptor_traversal_requires_individual_directory_names(tmp_path, part):
    descriptor = open_directory(tmp_path)
    try:
        with pytest.raises(InputError) as error:
            opened = descend(descriptor, [part])
            os.close(opened)
        assert error.value.code == "corpus.workspace-access-denied"
        assert os.fstat(descriptor)  # A rejection must not close the caller's handle.
    finally:
        os.close(descriptor)


def test_file_read_error_has_one_operation_context(tmp_path):
    (tmp_path / "dir").mkdir()
    with reading_within([tmp_path]), pytest.raises(InputError) as error:
        LocalFiles("repo:x", tmp_path).read("dir")
    assert error.value.code == "corpus.source-unavailable"
    assert str(error.value) == "Cannot read repo:x:'dir': input is not a readable regular file."


def test_reader_can_traverse_an_unlistable_root_ancestor(tmp_path):
    parent = tmp_path / "traversable"
    root = parent / "selected"
    root.mkdir(parents=True)
    (root / "member").write_bytes(b"selected bytes")
    parent.chmod(0o111)
    try:
        try:
            os.listdir(parent)
        except PermissionError:
            pass
        else:
            pytest.skip("Requires an account subject to directory permissions")
        assert LocalFiles("selected", root).read("member")[1] == b"selected bytes"
    finally:
        parent.chmod(0o700)


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW_ANY"), reason="Requires the macOS kernel's no-symlinks lookup flag")
def test_macos_without_search_flag_keeps_traversal_and_symlink_protection(tmp_path, monkeypatch):
    from continuous_assurance import file_boundary

    monkeypatch.delattr(os, "O_SEARCH", raising=False)
    monkeypatch.delattr(os, "O_PATH", raising=False)
    parent = tmp_path / "traversable"
    root = parent / "selected"
    root.mkdir(parents=True)
    parent.chmod(0o111)
    try:
        descriptor = file_boundary.open_absolute(root)
        assert os.path.samestat(os.fstat(descriptor), root.stat())
        os.close(descriptor)
    finally:
        parent.chmod(0o700)
    outside = tmp_path / "outside"
    (outside / "selected").mkdir(parents=True)
    real_open = os.open
    changed = False

    def replace_before_open(path, flags, *args, **kwargs):
        nonlocal changed
        if "dir_fd" in kwargs and path.endswith("traversable/selected") and not changed:
            changed = True
            parent.rename(tmp_path / "previous")
            parent.symlink_to(outside, target_is_directory=True)
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", replace_before_open)
    monkeypatch.setattr(os, "supports_dir_fd", os.supports_dir_fd | {replace_before_open})
    with pytest.raises(OSError):
        descriptor = file_boundary.open_absolute(root)
        os.close(descriptor)
    assert changed


@pytest.mark.parametrize("authorized", [False, True])
def test_sparse_input_is_rejected_before_any_read(tmp_path, monkeypatch, authorized):
    from continuous_assurance import repository_files as files

    with (tmp_path / 'large.md').open('wb') as stream:
        stream.truncate(512 * 1024 * 1024)
    original = files.bounded_file_read

    def checked(stream, **kwargs):
        class NoRead:
            def fileno(self):
                return stream.fileno()

            def read(self, *args):
                pytest.fail('Oversized sparse input reached read')
        return original(NoRead(), **kwargs)

    monkeypatch.setattr(files, 'bounded_file_read', checked)
    with reading_within([tmp_path]) if authorized else nullcontext():
        with pytest.raises(InputError) as fault:
            LocalFiles('r', tmp_path).read('large.md')
    assert fault.value.code == 'corpus.input-limit-exceeded'


def test_growth_after_size_check_is_bounded(tmp_path, monkeypatch):
    from continuous_assurance import repository_files as files

    path = tmp_path / 'member'
    path.write_bytes(b'1234')
    real_fstat = os.fstat
    sizes = []
    budget = files.CaptureBudget(files.CaptureLimits(file_bytes=4, total_bytes=4))

    def grow(descriptor):
        result = real_fstat(descriptor)
        path.write_bytes(b'123456789')
        return result

    with path.open('rb') as stream:
        class CountRead:
            def fileno(self):
                return stream.fileno()

            def read(self, size):
                sizes.append(size)
                return stream.read(size)
        monkeypatch.setattr(os, 'fstat', grow)
        with pytest.raises(InputError) as fault:
            files.bounded_file_read(CountRead(), limit=4, charge=budget.charge)
    assert sizes == [5] and fault.value.code == 'corpus.input-limit-exceeded'
    assert budget.bytes == 5
    with pytest.raises(InputError) as exhausted:
        budget.allowance()
    assert exhausted.value.code == 'corpus.input-limit-exceeded'


def test_capture_budget_counts_bytes_members_and_symlink_evidence(tmp_path):
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits

    (tmp_path / 'file').write_bytes(b'1234')
    (tmp_path / 'link').symlink_to('file')
    limits = CaptureLimits(file_bytes=4, total_bytes=100, members=2)
    budget = CaptureBudget(limits)
    reader = LocalFiles('r', tmp_path, budget=budget)
    assert reader.read('link')[1] == b'1234'
    assert (budget.bytes, budget.members) == (8, 2)
    with pytest.raises(InputError) as fault:
        reader.read('file')
    assert fault.value.code == 'corpus.input-limit-exceeded'


@pytest.mark.parametrize('count', [100, 200])
def test_spelling_inventory_is_reused_without_skipping_authorization(tmp_path, monkeypatch, count):
    for index in range(count):
        (tmp_path / str(index)).write_bytes(b'x')
    from continuous_assurance import repository_files
    real_scandir = repository_files.scan_directory
    visits = 0

    from contextlib import contextmanager

    @contextmanager
    def counted(path):
        nonlocal visits
        with real_scandir(path) as entries:
            def values():
                nonlocal visits
                for entry in entries:
                    visits += 1
                    yield entry
            yield values()

    monkeypatch.setattr(repository_files, 'scan_directory', counted)
    reader = LocalFiles('r', tmp_path)
    with reading_within([tmp_path]):
        for index in range(count):
            assert reader.read(str(index))[1] == b'x'
    assert visits == count
    with reading_within([]):
        with pytest.raises(InputError) as fault:
            reader.read('0')
    assert fault.value.code == 'corpus.workspace-access-denied'


def test_changed_directory_invalidates_cached_spelling(tmp_path):
    (tmp_path / 'old').write_bytes(b'old')
    reader = LocalFiles('r', tmp_path)
    assert reader.read('old')[1] == b'old'
    (tmp_path / 'new').write_bytes(b'new')
    assert reader.read('new')[1] == b'new'
    (tmp_path / 'old').unlink()
    (tmp_path / 'old').symlink_to('../secret')
    with pytest.raises(InputError) as fault:
        reader.read('old')
    assert fault.value.code == 'corpus.input-path-invalid'


def test_directory_limit_fails_before_building_an_unbounded_inventory(tmp_path):
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits

    for name in ('a', 'b', 'c'):
        (tmp_path / name).touch()
    reader = LocalFiles('r', tmp_path, budget=CaptureBudget(CaptureLimits(members=2)))
    with pytest.raises(InputError) as fault:
        reader.directory_entries('.')
    assert fault.value.code == 'corpus.input-limit-exceeded'
    assert reader.budget.entries == 2 and not reader._directories


def test_cached_spelling_miss_relists_even_with_unchanged_timestamps(tmp_path):
    (tmp_path / "old").touch()
    reader = LocalFiles("r", tmp_path)
    assert reader.read("old")[1] == b""
    (tmp_path / "new").write_bytes(b"new")
    # Keep the old listing and give it the directory's current timestamps.
    fd = open_directory(tmp_path)
    try:
        info = os.fstat(fd)
    finally:
        os.close(fd)
    reader._directories[info.st_dev, info.st_ino] = ((info.st_mtime_ns, info.st_ctime_ns), {"old"})
    assert reader.read("new")[1] == b"new"
    assert reader.budget.entries == 3


@pytest.mark.skipif(os.name != "nt", reason="Requires NTFS junctions and Windows sharing semantics")
def test_windows_handle_blocks_replacement_and_junction_cannot_extend_grant(tmp_path):
    import _winapi

    source, model = tmp_path / "source", tmp_path / "external"
    source.mkdir()
    model.mkdir()
    member = model / "record"
    member.write_bytes(b"selected")
    _winapi.CreateJunction(str(model), str(source / ".assurance"))
    with reading_within([source]):
        with pytest.raises(InputError) as denied:
            LocalFiles("source", source).read(".assurance/record")
        assert denied.value.code == "corpus.input-path-invalid"
        with pytest.raises(InputError) as denied:
            LocalFiles("model", model).read("record")
        assert denied.value.code == "corpus.workspace-access-denied"
    with reading_within([model]):
        reader = LocalFiles("model", model)
        with reader._acquire("record") as (fd, _, _):
            with pytest.raises(PermissionError):
                member.rename(model / "moved")
            with pytest.raises(PermissionError):
                member.write_bytes(b"other")
            assert os.read(fd, 8) == b"selected"


@pytest.mark.skipif(os.name != "nt", reason="Exercises NTFS directory enumeration cursors")
def test_windows_scans_of_one_pinned_directory_have_independent_cursors(tmp_path):
    from continuous_assurance import windows_files as nt

    # Enough entries for several native batches. Finish the second scan while
    # the first is suspended in its first batch, then resume the first.
    expected = [f"member-{index:03d}" for index in range(80)]
    for name in expected:
        (tmp_path / name).touch()
    with nt.owned(open_directory(tmp_path)) as fd, nt.scandir(fd) as first:
        observed = [next(first).name]
        with nt.scandir(fd) as second:
            assert sorted(entry.name for entry in second) == expected
        observed.extend(entry.name for entry in first)
        assert sorted(observed) == expected


@pytest.mark.skipif(os.name != "nt", reason="Exercises NTFS sharing on a pinned capture directory")
def test_windows_inventory_allows_publication_into_the_open_directory(tmp_path, monkeypatch):
    from continuous_assurance import repository_files, windows_files as nt

    directory = tmp_path / "captured"
    directory.mkdir()
    (tmp_path / "staged").write_bytes(b"editor content")
    scan = repository_files.scan_directory

    def publish_before_listing(fd):
        if os.path.samestat(os.fstat(fd), directory.stat()):
            # Another handle publishes into the directory being listed.
            with nt.owned(nt.open_absolute(tmp_path)) as parent:
                with nt.owned(nt.child(parent, "staged", access=nt.con.DELETE)) as staged:
                    nt.rename(staged, fd, "published")
        return scan(fd)

    monkeypatch.setattr(repository_files, "scan_directory", publish_before_listing)
    assert LocalFiles("r", tmp_path).directory_entries("captured") == ["published"]
    assert (directory / "published").read_bytes() == b"editor content"


def test_atomic_publication_requires_exclusive_use_of_named_stage(tmp_path):
    from continuous_assurance.repository_files import atomic_write

    target = tmp_path / "registry"
    target.write_bytes(b"committed")
    stage = tmp_path / "pending"
    stage.write_bytes(b"reserved")
    with pytest.raises(FileExistsError):
        atomic_write(target, b"new", replace=True, staging_name=stage.name)
    assert target.read_bytes() == b"committed"
    assert stage.read_bytes() == b"reserved"
    stage.unlink()
    atomic_write(target, b"new", replace=True, staging_name=stage.name)
    assert target.read_bytes() == b"new"
    assert not stage.exists()


@pytest.mark.parametrize("name", ["", "..", "../pending", "REGISTRY"])
def test_atomic_publication_rejects_invalid_staging_name(tmp_path, name):
    from continuous_assurance.repository_files import atomic_write

    with pytest.raises(ValueError, match="distinct sibling filename"):
        atomic_write(tmp_path / "registry", b"new", replace=True, staging_name=name)
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(os.name != "nt", reason="Requires NTFS per-stream and publication semantics")
def test_windows_publication_uses_pinned_parent_and_cleans_its_own_stage(tmp_path, monkeypatch):
    import _winapi
    from continuous_assurance import windows_files
    from continuous_assurance.repository_files import atomic_write

    parent, outside = tmp_path / "parent", tmp_path / "outside"
    parent.mkdir()
    outside.mkdir()
    target = parent / "report"
    atomic_write(target, b"first", replace=False)
    with pytest.raises(FileExistsError):
        atomic_write(target, b"second", replace=False)
    assert target.read_bytes() == b"first"
    rename = windows_files.rename
    def concurrent(fd, directory, name, **options):
        with pytest.raises(PermissionError):
            parent.rename(tmp_path / "moved")
        return rename(fd, directory, name, **options)
    monkeypatch.setattr(windows_files, "rename", concurrent)
    atomic_write(target, b"replacement", replace=True)
    assert target.read_bytes() == b"replacement" and list(parent.iterdir()) == [target]
    _winapi.CreateJunction(str(outside), str(parent / "junction"))
    with pytest.raises(OSError):
        atomic_write(parent / "junction" / "file", b"outside", replace=True)
    assert not list(outside.iterdir())
    with pytest.raises(OSError):
        atomic_write(parent / "report:stream", b"stream", replace=False)


@pytest.mark.skipif(os.name != "nt", reason="Requires NTFS root identity checks")
def test_windows_unbounded_reader_rejects_replaced_directory(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "member").write_bytes(b"before")
    reader = LocalFiles("r", root)
    root.rename(tmp_path / "old")
    root.mkdir()
    (root / "member").write_bytes(b"after")
    with pytest.raises(InputError) as denied:
        reader.read("member")
    assert denied.value.code == "corpus.workspace-access-denied"
