"""Qualify workflow-independent file operations at the function and CLI boundaries.

Fixtures include ordinary text, Unicode, long lines, and excluded directories;
these tests do not depend on construction templates or corpus modeling.
"""

import json
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator
import pytest

from agent_tools.errors import ToolError
from agent_tools.files import encoded, page_entries, read_files, scan
from agent_tools.paths import write_record
from tools.yaml_loader import load_yaml


ROOT = Path(__file__).resolve().parents[3]
SCHEMA = load_yaml(ROOT / "contracts/agent-tools/schemas/files.schema.yaml")


@pytest.mark.parametrize("entrypoint", ["agent_tools", "continuous_assurance"])
@pytest.mark.skipif(sys.platform == "win32", reason="Windows holds an open handle on the process working directory")
def test_cli_does_not_resolve_an_unused_default_from_a_deleted_cwd(tmp_path, entrypoint):
    (tmp_path / "input").write_text("selected explicitly\n")
    code = """
import os
from pathlib import Path
import sys
root = Path(sys.argv[1])
lost = root / 'removed'
lost.mkdir()
os.chdir(lost)
lost.rmdir()
if sys.argv[2] == 'agent_tools':
    from agent_tools.cli import main
    prefix = []
else:
    from continuous_assurance.cli import main
    prefix = ['modeler']
try:
    main([*prefix, '--help'])
except SystemExit as exc:
    assert exc.code == 0
raise SystemExit(main([*prefix, 'files', 'read', '--root', str(root), 'input']))
"""
    result = subprocess.run([sys.executable, "-c", code, str(tmp_path), entrypoint],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == "" and "selected explicitly" in result.stdout


def test_multifile_pages_recover_original_unicode_crlf_and_empty_files(tmp_path):
    original = {"first.txt": "hé🙂\r\n" * 1600, "empty.txt": "", "long.txt": "x" * 2500}
    for name, text in original.items():
        (tmp_path / name).write_bytes(text.encode())
    found = {name: "" for name in original}
    cursor = None
    for _ in range(100):
        result = read_files(list(original), root=tmp_path, max_bytes=1400, cursor=cursor)
        Draft202012Validator(SCHEMA).validate(result)
        assert len((encoded(result) + "\n").encode()) <= 1400
        for segment in result["segments"]:
            prefix = found[segment["path"]]
            assert segment["start_line"] == prefix.count("\n") + 1
            assert segment["start_column"] == len(prefix) - prefix.rfind("\n")
            found[segment["path"]] += segment["text"]
        if result["complete"]:
            break
        assert result["next_cursor"] != cursor
        cursor = result["next_cursor"]
    else:
        pytest.fail("pagination made insufficient progress")
    assert found == original


@pytest.mark.parametrize("case,code", [("escape", "outside-root"), ("symlink", "symlink-path"),
                                     ("directory", "not-regular-file"), ("binary", "non-utf8-text"),
                                     ("cursor", "invalid-cursor"), ("budget", "invalid-budget")])
def test_read_rejections(tmp_path, case, code):
    path = tmp_path / "text"
    path.write_text("hello")
    kwargs = {}
    selected = "text"
    if case == "escape": selected = "../outside"
    if case == "symlink":
        (tmp_path / "link").symlink_to(path)
        selected = "link"
    if case == "directory": selected = "."
    if case == "binary": path.write_bytes(b"\xff")
    if case == "cursor": kwargs["cursor"] = "invalid!"
    if case == "budget": kwargs["max_bytes"] = 0
    with pytest.raises(ToolError, match=code):
        read_files([selected], root=tmp_path, **kwargs)


def test_cursor_cannot_be_used_for_different_paths(tmp_path):
    for name in ("a", "b"): (tmp_path / name).write_text("x" * 2000)
    first = read_files(["a"], root=tmp_path, max_bytes=1024)
    with pytest.raises(ToolError, match="invalid-cursor"):
        read_files(["b"], root=tmp_path, cursor=first["next_cursor"])


def test_large_query_bindings_leave_room_for_entries_and_text(tmp_path):
    query = ["large binding", "context" * 4000]
    entries = [{"path": "one"}, {"path": "two"}]
    first = page_entries(entries, query=query, operation="test", limit=1)
    assert first["entries"] == entries[:1]
    assert len(first["next_cursor"]) < 200
    final = page_entries(entries, query=query, operation="test", cursor=first["next_cursor"])
    assert final["complete"] and final["entries"] == entries[1:]
    with pytest.raises(ToolError, match="invalid-cursor"):
        page_entries(entries, query=[*query, "changed"], operation="test", cursor=first["next_cursor"])

    (tmp_path / "text").write_text("x" * 20000)
    page = read_files(["text"], root=tmp_path, cursor_scope=query)
    assert len(page["next_cursor"]) < 200
    assert len((encoded(page) + "\n").encode()) <= 12000
    assert len(page["segments"][0]["text"]) > 10000
    final = read_files(["text"], root=tmp_path, cursor_scope=query, cursor=page["next_cursor"])
    assert final["complete"]
    assert page["segments"][0]["text"] + final["segments"][0]["text"] == "x" * 20000
    with pytest.raises(ToolError, match="invalid-cursor"):
        read_files(["text"], root=tmp_path, cursor_scope=[*query, "changed"], cursor=page["next_cursor"])


def test_enumeration_includes_hidden_and_ignored_files_and_stops_boundaries(tmp_path):
    for name in (".git", "nested/.git", "ordinary"): (tmp_path / name).mkdir(parents=True)
    for name in (".hidden", "ignored.py", ".git/secret", "nested/secret", "ordinary/main.py"):
        (tmp_path / name).write_text("content")
    (tmp_path / ".gitignore").write_text("ignored.py\n")
    (tmp_path / "loop").symlink_to(tmp_path, target_is_directory=True)
    entries = scan(tmp_path, exclude_names=(".git",), stop_at_repositories=True)
    assert [e["path"] for e in entries] == [".git", ".gitignore", ".hidden", "ignored.py", "loop", "nested", "ordinary/main.py"]
    assert entries[0]["boundary"] == "excluded-name"
    assert entries[4]["kind"] == "symlink"
    assert entries[5]["boundary"] == "repository"


def test_unreadable_directory_remains_explicit(tmp_path, monkeypatch):
    import agent_tools.files as files
    (tmp_path / "blocked").mkdir()
    original = files._directory_entries
    def denied(path, descriptor):
        if Path(path).name == "blocked": raise PermissionError("blocked fixture")
        return original(path, descriptor)
    monkeypatch.setattr(files, "_directory_entries", denied)
    entries = scan(tmp_path)
    assert len(entries) == 1
    assert entries[0]["path"] == "blocked" and entries[0]["boundary"] == "unreadable"


@pytest.mark.parametrize("pruned", [False, True])
def test_unreadable_repository_marker_preserves_sibling_enumeration(tmp_path, monkeypatch, pruned):
    (tmp_path / "blocked").mkdir()
    (tmp_path / "main.py").write_text("pass\n")
    import os
    import agent_tools.files as files

    original = files._repository_marker
    def denied(descriptor):
        if os.path.samestat(os.fstat(descriptor), (tmp_path / "blocked").stat()):
            assert not pruned, "Pruned directories must not probe descendant metadata"
            raise PermissionError("blocked marker")
        return original(descriptor)
    monkeypatch.setattr(files, "_repository_marker", denied)
    entries = scan(tmp_path, stop_at_repositories=True,
                   prune=lambda path: "Excluded fixture" if pruned and path.name == "blocked" else None)
    assert entries[0]["path"] == "blocked"
    assert entries[0]["boundary"] == ("pruned" if pruned else "unreadable")
    assert entries[1]["path"] == "main.py"


def test_unreadable_root_has_stable_error(tmp_path, monkeypatch):
    import agent_tools.files as files
    def denied(path, descriptor):
        raise PermissionError("blocked root")
    monkeypatch.setattr(files, "_directory_entries", denied)
    with pytest.raises(ToolError, match="unreadable-root"):
        scan(tmp_path)


@pytest.mark.parametrize("mask,expected", [(0o022, 0o644), (0o077, 0o600)])
@pytest.mark.skipif(sys.platform == "win32", reason="Exercises the POSIX creation mask and mode bits")
def test_record_permissions_respect_umask_and_preserve_existing_mode(tmp_path, mask, expected):
    code = '''import os, stat, sys
from pathlib import Path
from agent_tools.paths import write_record
root=Path(sys.argv[1]); os.umask(int(sys.argv[2]))
write_record(root, 'record', 'one', replace=False)
assert stat.S_IMODE((root/'record').stat().st_mode)==int(sys.argv[3])
(root/'record').chmod(0o640)
write_record(root, 'record', 'two', replace=True)
assert stat.S_IMODE((root/'record').stat().st_mode)==0o640
assert (root/'record').read_text()=='two'
'''
    result = subprocess.run([sys.executable, "-c", code, str(tmp_path), str(mask), str(expected)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_atomic_record_initialization_and_replacement(tmp_path):
    write_record(tmp_path, "record", "one\n", replace=False)
    with pytest.raises(ToolError, match="existing-result"):
        write_record(tmp_path, "record", "two\n", replace=False)
    assert (tmp_path / "record").read_text() == "one\n"
    write_record(tmp_path, "record", "two\n", replace=True)
    assert (tmp_path / "record").read_text() == "two\n"
    assert len(list(tmp_path.iterdir())) == 1


@pytest.mark.e2e
def test_cli_from_another_directory_and_schema_examples(tmp_path):
    (tmp_path / "input").write_bytes(b"content\n")
    result = subprocess.run([sys.executable, "-m", "agent_tools", "files", "read", "input"],
                            cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["segments"][0]["text"] == "content\n"
    Draft202012Validator.check_schema(SCHEMA)
    for example in SCHEMA["$defs"]["read"]["examples"]:
        Draft202012Validator(SCHEMA).validate(example)


def test_boundaries_and_unrepresentable_pages_fail_explicitly(tmp_path):
    with pytest.raises(ToolError, match="invalid-root"):
        read_files(["text"], root=tmp_path / "missing")
    with pytest.raises(ToolError, match="missing-paths"):
        read_files([], root=tmp_path)
    with pytest.raises(ToolError, match="invalid-exclusion"):
        scan(tmp_path, exclude_names=("../outside",))
    with pytest.raises(ToolError, match="invalid-limit"):
        page_entries([], query=[], operation="test", limit=0)
    with pytest.raises(ToolError, match="response-budget-too-small"):
        page_entries([{"text": "x" * 2000}], query=[], operation="test", max_bytes=1024)
    with pytest.raises(ToolError, match="missing-directory"):
        write_record(tmp_path, "missing/record", "content", replace=False)
    (tmp_path / "link").symlink_to(tmp_path / "outside")
    with pytest.raises(ToolError, match="symlink-path"):
        write_record(tmp_path, "link", "content", replace=True)
    assert not (tmp_path / "outside").exists()


def test_large_file_pages_never_serialize_the_unreturned_tail(tmp_path, monkeypatch):
    import agent_tools.files as files
    (tmp_path / "large").write_text("x\n" * 500000)
    original = files.encoded
    def bounded(value):
        if isinstance(value, dict) and "segments" in value:
            assert sum(len(s["text"]) for s in value["segments"]) <= 1400
        return original(value)
    monkeypatch.setattr(files, "encoded", bounded)
    cursor = None
    for _ in range(3):
        page = read_files(["large"], root=tmp_path, max_bytes=1400, cursor=cursor)
        assert not page["complete"]
        assert len(encoded(page).encode()) + 1 <= 1400
        cursor = page["next_cursor"]


def test_large_entry_page_serializes_each_entry_once_and_preserves_byte_bound(monkeypatch):
    import agent_tools.files as files
    entries = [{"path": f"file-{i:04d}-🙂"} for i in range(4000)]
    visits = 0
    original = files.encoded
    def count(value):
        nonlocal visits
        if isinstance(value, dict) and "path" in value:
            visits += 1
        if isinstance(value, dict) and "entries" in value:
            assert not value["entries"]  # Sizing never re-encodes an accumulated page.
        return original(value)
    monkeypatch.setattr(files, "encoded", count)
    page = page_entries(entries, query=["large"], operation="test", limit=4000, max_bytes=128000)
    assert len(page["entries"]) > 2000
    assert visits <= len(page["entries"]) + 1
    assert len(original(page).encode()) + 1 <= 128000



@pytest.mark.skipif(sys.platform == "win32", reason="Exercises POSIX directory fsync after rename")
def test_record_syncs_directory_after_atomic_publication(tmp_path, monkeypatch):
    import stat
    from continuous_assurance import repository_files as paths
    events = []
    fsync, replace = paths.os.fsync, paths.os.replace
    def synced(fd):
        events.append("directory" if stat.S_ISDIR(paths.os.fstat(fd).st_mode) else "file")
        fsync(fd)
    def replaced(source, target, *, src_dir_fd, dst_dir_fd):
        assert src_dir_fd == dst_dir_fd
        assert paths.os.path.samestat(paths.os.fstat(dst_dir_fd), tmp_path.stat())
        events.append("replace")
        return replace(source, target, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd)
    monkeypatch.setattr(paths.os, "fsync", synced)
    monkeypatch.setattr(paths.os, "replace", replaced)
    write_record(tmp_path, "state.yaml", "state", replace=True, staging_prefix=".#model-lifecycle-")
    assert events == ["file", "replace", "directory"]


def test_prepared_root_aliases_preserve_internal_link_rejection(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    (root / "file").write_text("source")
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path, target_is_directory=True)
    selected = alias / "source"
    from agent_tools.paths import contained
    assert contained(selected, "file") == root / "file"
    assert read_files([str(selected / "file")], root=selected)["segments"][0]["text"] == "source"
    write_record(selected, "record", b"selected directory", replace=False)
    assert (root / "record").read_bytes() == b"selected directory"
    linked_root = tmp_path / "linked-source"
    linked_root.symlink_to(root, target_is_directory=True)
    assert read_files([str(linked_root / "file")], root=linked_root)["complete"]
    (root / "link").symlink_to(root / "file")
    with pytest.raises(ToolError, match="symlink-path"):
        read_files([str(selected / "link")], root=selected)


def test_inventory_exclusion_uses_filesystem_identity(tmp_path):
    model = tmp_path / "Model"
    model.mkdir()
    alias = tmp_path / "model"
    if not alias.exists():
        pytest.skip("Requires case-insensitive filesystem")
    (model / "metadata").write_text("model content")
    assert scan(tmp_path, exclude_roots=(alias,)) == [
        {"path": "Model", "kind": "directory", "boundary": "excluded-root"}]


def test_repository_names_do_not_merge_distinct_entries(tmp_path):
    import os
    from agent_tools.paths import RepositoryNames

    (tmp_path / "name").write_text("source")
    os.link(tmp_path / "name", tmp_path / "other")
    assert RepositoryNames(tmp_path, ["name"]).match("other") is None
    if not (tmp_path / "NAME").exists():
        (tmp_path / "NAME").write_text("distinct")
        assert RepositoryNames(tmp_path, ["name"]).match("NAME") is None
        assert RepositoryNames(tmp_path, ["name", "NAME"]).match("NAME") == "NAME"


def test_spelling_alias_keeps_its_own_hardlink_name(tmp_path, monkeypatch):
    from contextlib import contextmanager
    import os
    from agent_tools.paths import RepositoryNames, contained

    (tmp_path / "Code").write_text("source")
    if not (tmp_path / "code").exists():
        pytest.skip("Requires case-insensitive filesystem")
    os.link(tmp_path / "Code", tmp_path / "untracked")
    scandir = os.scandir

    @contextmanager
    def ordered(path):
        with scandir(path) as entries:
            entries = list(entries)
        # Directory iteration order must not select the other hardlink first.
        if isinstance(path, int) and os.path.samestat(os.fstat(path), tmp_path.stat()):
            entries.sort(key=lambda entry: entry.name == "Code")
        yield iter(entries)

    monkeypatch.setattr(os, "scandir", ordered)
    assert contained(tmp_path, "code") == tmp_path / "Code"
    names = RepositoryNames(tmp_path, ["code"])
    assert names.match("Code") == "code"
    assert names.match("untracked") is None


def test_overlapping_writes_publish_only_their_own_complete_bytes(tmp_path, monkeypatch):
    import os
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    first_waiting, release_first = Event(), Event()
    real_fsync = os.fsync
    blocked = False

    def hold_first(fd):
        nonlocal blocked
        if not blocked:
            blocked = True
            first_waiting.set()
            assert release_first.wait(10)
        return real_fsync(fd)

    monkeypatch.setattr(os, "fsync", hold_first)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(write_record, tmp_path, "state", "first\n" * 1000,
                            replace=True, staging_prefix=".#model-lifecycle-")
        try:
            assert first_waiting.wait(10)
            write_record(tmp_path, "state", "second\n" * 1000,
                         replace=True, staging_prefix=".#model-lifecycle-")
            assert (tmp_path / "state").read_text() == "second\n" * 1000
        finally:
            release_first.set()
        first.result()
    assert (tmp_path / "state").read_text() == "first\n" * 1000
    assert sorted(p.name for p in tmp_path.iterdir()) == ["state"]


@pytest.mark.parametrize("raw", [b"[" * 1200 + b"]" * 1200, b"x" * 10000])
def test_deep_or_oversized_cursor_returns_coded_cli_failure(tmp_path, capsys, raw):
    import base64
    import json
    from agent_tools.cli import main

    (tmp_path / "source").write_text("readable\n")
    cursor = base64.urlsafe_b64encode(raw).decode()
    assert main(["files", "read", "source", "--root", str(tmp_path), "--cursor", cursor]) == 2
    output = capsys.readouterr()
    assert not output.out and json.loads(output.err)["error"]["code"] == "invalid-cursor"


@pytest.mark.skipif(sys.platform != "win32", reason="Requires an NTFS junction")
def test_windows_file_operations_stop_at_junctions(tmp_path):
    import _winapi

    root, outside = tmp_path / "project", tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    target = outside / "settings"
    target.write_bytes(b"unrelated")
    _winapi.CreateJunction(str(outside), str(root / "junction"))
    assert scan(root) == [{"path": "junction", "kind": "symlink"}]
    with pytest.raises(ToolError, match="symlink-path"):
        read_files(["junction/settings"], root=root)
    with pytest.raises(ToolError, match="symlink-path"):
        write_record(root, "junction/settings", b"replacement", replace=True)
    assert target.read_bytes() == b"unrelated"


def test_inventory_reports_file_metadata_from_the_scan(tmp_path):
    member = tmp_path / "member"
    member.write_bytes(b"observed bytes")
    entry, = scan(tmp_path, include_stat=True)
    assert (entry["path"], entry["kind"]) == ("member", "regular-file")
    size, modified, changed, identity = entry["stat"]
    assert size == len(b"observed bytes") and identity == member.stat().st_ino
    assert modified > 0 and changed > 0


def test_cli_reads_only_one_window_and_defers_invalid_utf8(tmp_path, monkeypatch, capsys):
    from agent_tools import files
    from agent_tools.cli import main

    valid = ("α\r\n🚲" * 160).encode()
    (tmp_path / "log").write_bytes(valid + b"\xff")
    open_stream = files.regular_stream
    reads = []

    class Counted:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def fileno(self):
            return self.stream.fileno()

        def seek(self, offset):
            self.stream.seek(offset)

        def read(self, size):
            reads.append((self.stream.tell(), size))
            assert 0 < size <= 1025
            return self.stream.read(size)

    monkeypatch.setattr(files, "regular_stream", lambda parent, name: Counted(open_stream(parent, name)))
    base = ["files", "read", "log", "--root", str(tmp_path), "--max-bytes", "1024"]
    args, text = base, ""
    for _ in range(16):
        code = main(args)
        output = capsys.readouterr()
        assert reads[-1][0] == len(text.encode())
        if code == 2:
            assert json.loads(output.err)["error"]["code"] == "non-utf8-text"
            assert text.encode() == valid
            break
        assert len(output.out.encode()) <= 1024
        page = json.loads(output.out)
        part, = page["segments"]
        assert part["start_line"] == text.count("\n") + 1
        assert part["start_column"] == len(text) - text.rfind("\n")
        text += part["text"]
        assert part["end_line"] == text.count("\n") + 1 - text.endswith("\n")
        args = [*base, "--cursor", page["next_cursor"]]
    else:
        pytest.fail("The reader did not report the invalid byte")


def test_legacy_character_cursor_gives_restart_instruction(tmp_path):
    from agent_tools.files import _cursor

    (tmp_path / "text").write_text("aé", encoding="utf-8")
    query = ["read", str(tmp_path), ["text"]]
    assert read_files(["text"], root=tmp_path, cursor=_cursor(query, [0, 0]))["complete"]
    with pytest.raises(ToolError, match="Restart.*without --cursor"):
        read_files(["text"], root=tmp_path, cursor=_cursor(query, [0, 1]))


@pytest.mark.skipif(sys.platform != "win32", reason="Requires Windows device-name validation")
@pytest.mark.parametrize("name", ["NUL", "aux.txt", "nested/COM1.md"])
def test_reserved_device_names_give_a_cli_diagnostic(tmp_path, capsys, name):
    from agent_tools.cli import main

    assert main(["files", "read", name, "--root", str(tmp_path)]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "invalid-path"


def test_scan_depth_is_independent_of_python_recursion_limit(tmp_path):
    parent = tmp_path
    for _ in range(65):
        parent /= "d"
        parent.mkdir()
    (parent / "last").touch()
    original = sys.getrecursionlimit()
    # Keep the fixture small, including on hosts with short path limits.
    depth, frame = 0, sys._getframe()
    while frame is not None:
        depth += 1
        frame = frame.f_back
    try:
        sys.setrecursionlimit(depth + 40)
        entries = scan(tmp_path)
    finally:
        sys.setrecursionlimit(original)
    assert entries == [{"path": ("d/" * 65) + "last", "kind": "regular-file"}]

@pytest.mark.skipif(sys.platform == "win32", reason="NTFS holds these open directories against renames")
@pytest.mark.parametrize("replace", [False, True])
def test_record_publication_stays_in_the_open_directory(tmp_path, monkeypatch, replace):
    import os

    selected, moved = tmp_path / "records", tmp_path / "previous"
    selected.mkdir()
    if replace:
        (selected / "handoff.md").write_bytes(b"prior")
    sync = os.fsync

    def move_after_staging(fd):
        sync(fd)
        if not moved.exists():
            selected.rename(moved)
            selected.mkdir()

    monkeypatch.setattr(os, "fsync", move_after_staging)
    write_record(tmp_path, "records/handoff.md", b"complete", replace=replace)
    assert (moved / "handoff.md").read_bytes() == b"complete"
    assert [p.name for p in moved.iterdir()] == ["handoff.md"]
    assert list(selected.iterdir()) == []


@pytest.mark.skipif(sys.platform == "win32", reason="NTFS holds these open entries against renames")
@pytest.mark.parametrize("operation", ["read", "scan"])
def test_read_and_enumeration_consume_the_acquired_directory(tmp_path, monkeypatch, operation):
    from agent_tools import files

    selected, moved = tmp_path / "records", tmp_path / "previous"
    selected.mkdir()
    (selected / "entry").write_bytes(b"before")

    def move():
        selected.rename(moved)
        selected.mkdir()
        (selected / "different").touch()

    if operation == "read":
        acquire = files.regular_stream

        def acquire_after_move(parent, name):
            move()
            return acquire(parent, name)

        monkeypatch.setattr(files, "regular_stream", acquire_after_move)
        page = read_files(["records/entry"], root=tmp_path)
        assert page["segments"][0]["text"] == "before"
    else:
        enumerate_entries = files._directory_entries

        def enumerate_after_move(path, descriptor):
            if path == selected:
                move()
            return enumerate_entries(path, descriptor)

        monkeypatch.setattr(files, "_directory_entries", enumerate_after_move)
        assert scan(tmp_path) == [{"path": "records/entry", "kind": "regular-file"}]
