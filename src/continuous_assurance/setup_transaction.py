"""Recover a locked assistant setup after failure or process interruption.

The journal retains preimages before changing destinations. Each publication
uses a sibling rename, including when profile and runtime are on different
filesystems. Recovery refuses to overwrite an unrelated concurrent edit.
"""

from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import shutil
import stat
from uuid import uuid4

from ._tools.runtime_checks import InstallationError
from .repository_files import atomic_write
from . import protected_state


_OWNER_MARKER = b"continuous-assurance-setup:v1"


def _protected(check, *args, **kwargs):
    try:
        return check(*args, **kwargs)
    except protected_state.UnsafeState as exc:
        raise InstallationError(f"setup.{exc.kind}: {exc}") from exc


def regular_path(path):
    return _protected(protected_state.regular_path, path)


def trusted_directory(path, *, create=False):
    return _protected(protected_state.trusted_directory, path, create=create)


def trusted_file(path):
    return _protected(protected_state.trusted_file, path)


class _SharingViolation(InstallationError):
    pass


@contextmanager
def _report_sharing_violation(path):
    try:
        yield
    except OSError as exc:
        if getattr(exc, "winerror", None) != 32:
            raise
        raise _SharingViolation(f"setup.busy: Another process is using {path}. "
                                "Close it and retry setup.") from exc


@contextmanager
def locked(paths):
    with ExitStack() as stack:
        for path in sorted(set(map(regular_path, paths))):
            trusted_directory(path.parent, create=True)
            if os.name == "nt":
                from . import windows_setup
                stack.enter_context(windows_setup.lock(path))
                continue
            import fcntl
            trusted_file(path)
            descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            stream = stack.enter_context(os.fdopen(descriptor, "r+b"))
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise InstallationError(f"setup.busy: Another setup owns {path}. Retry when it finishes.") from exc
        yield


def digest(path):
    regular_path(path)
    if not path.exists():
        return None
    if path.is_file():
        return read_file(path)[1]
    value = sha256()
    members = sorted(path.rglob("*"))
    for member in members:
        if protected_state.is_link(member) or not (member.is_dir() or member.is_file()):
            raise InstallationError(f"setup.path: Refusing a nonregular installed member: {member}")
        value.update(str(member.relative_to(path)).encode())
        value.update(str(member.stat().st_mode & 0o777).encode())
        if member.is_file():
            value.update(read_file(member)[0])
    return value.hexdigest()


def read_file(path):
    """Return file bytes and the digest of that same observation, including mode."""
    regular_path(path)
    try:
        with _report_sharing_violation(path):
            descriptor = protected_state.read_descriptor(path)
    except FileNotFoundError:
        return b"", None
    try:
        return file_observation(descriptor, path)
    finally:
        os.close(descriptor)


def file_observation(descriptor, path):
    with os.fdopen(descriptor, "rb", closefd=False) as stream:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise InstallationError(f"setup.path: Refusing a nonregular file: {path}")
        mode = info.st_mode & 0o777
        raw = stream.read()
    value = sha256(b"." + str(mode).encode() + raw)
    return raw, value.hexdigest()


def remove(path):
    regular_path(path)
    if os.name == "nt":
        from . import windows_files as nt
        with _report_sharing_violation(path), nt.owned(nt.open_absolute(path.parent)) as parent:
            nt.remove_entry(parent, path.name)
    elif path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def copy(source, target):
    """Create private staging before copying bytes and discard special bits."""
    regular_path(source)
    if source.is_dir():
        if os.name == "nt":
            from . import windows_files
            windows_files.make_directory(target)
        else:
            target.mkdir(mode=0o700)
        for member in source.iterdir():
            copy(member, target / member.name)
        target.chmod(source.stat().st_mode & 0o777)
    else:
        raw, _ = read_file(source)
        if os.name == "nt":
            atomic_write(target, raw, replace=False)
            target.chmod(source.stat().st_mode & 0o777)
            return
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fchmod(stream.fileno(), source.stat().st_mode & 0o777)


def sync_tree(root):
    for path in [*root.rglob("*"), root]:
        descriptor = os.open(path, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def publish(source, target, token, *, expected=None):
    """Publish a prepared preimage or replacement on the destination filesystem."""
    if os.name == "nt":
        from . import windows_setup
        with _report_sharing_violation(target):
            windows_setup.publish(source, target, token, expected)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    staged = target.parent / f".#ca-setup-{token}-new"
    displaced = target.parent / f".#ca-setup-{token}-old"
    remove(staged)
    if source is not None:
        copy(source, staged)
        if staged.is_dir():
            sync_tree(staged)
        else:
            with staged.open("rb") as stream:
                os.fsync(stream.fileno())
    if target.is_dir():
        if displaced.exists():
            raise InstallationError(f"setup.recovery: Unexpected displaced directory {displaced}")
        target.rename(displaced)
    if source is None:
        if target.exists():
            target.unlink()
    else:
        os.replace(staged, target)
    descriptor = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class Transaction:
    def __init__(self, root, permitted):
        self.root = regular_path(root)
        self.permitted = set(map(regular_path, permitted))

    def recover(self):
        with _report_sharing_violation(self.root):
            self._recover()

    def _close_journal(self):
        if os.name == "nt":
            # Publication or rollback has finished. Retire the journal before
            # deleting images so a retry never validates a partial preimage.
            # The owner marker identifies the directory throughout cleanup.
            remove(self.root / "journal.json")
            for member in self.root.iterdir():
                if member.name != "owner":
                    remove(member)
        remove(self.root)

    def _recover(self):
        if not self.root.exists():
            return
        trusted_directory(self.root)
        if os.name != "nt" and self.root.stat().st_mode & 0o077:
            raise InstallationError(f"setup.ownership: Recovery images must be private to their owner: {self.root}.")
        for member in self.root.rglob("*"):
            regular_path(member)
            info = member.lstat()
            # Images retain destination modes, including group-write bits. The
            # private transaction root prevents another account reaching them.
            if (os.name != "nt" and info.st_uid != os.getuid()) or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise InstallationError(f"setup.ownership: Refusing an unsafe recovery member: {member}.")
        owner = regular_path(self.root / "owner")
        # Recovery historically read this one-line marker with universal newlines.
        if not owner.is_file() or read_file(owner)[0] not in (
            _OWNER_MARKER + b"\n", _OWNER_MARKER + b"\r\n", _OWNER_MARKER + b"\r"
        ):
            raise InstallationError(f"setup.ownership: Refusing an unrecognized transaction directory at {self.root}.")
        journal = regular_path(self.root / "journal.json")
        if not journal.exists():
            # No publication can begin until the journal is durable.
            self._close_journal()
            return
        plan = json.loads(read_file(journal)[0])
        entries = plan.get("entries") if isinstance(plan, dict) else None
        valid = (isinstance(entries, list) and plan.get("version") == 1
                 and plan.get("phase") in ("prepared", "committed"))
        seen = set()
        if valid:
            for entry in entries:
                if (not isinstance(entry, dict) or set(entry) != {"path", "token", "before", "after"}
                        or not isinstance(entry["path"], str) or Path(entry["path"]) not in self.permitted
                        or entry["path"] in seen or not isinstance(entry["token"], str)
                        or not re.fullmatch(r"[0-9a-f]{32}", entry["token"])
                        or any(value is not None and (not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value))
                               for value in (entry["before"], entry["after"]))):
                    valid = False
                    break
                seen.add(entry["path"])
        if not valid:
            raise InstallationError(f"setup.recovery: Inspect the incompatible journal at {journal} before retrying.")
        if plan["phase"] != "committed":
            for entry in entries:
                if entry["before"] is not None and digest(self.root / "before" / entry["token"]) != entry["before"]:
                    raise InstallationError(f"setup.recovery: The saved preimage is damaged in {journal}.")
        preserved = {}
        if plan["phase"] != "committed":
            for entry in reversed(plan["entries"]):
                target = Path(entry["path"])
                current = digest(target)
                displaced = target.parent / f".#ca-setup-{entry['token']}-old"
                known = current in (entry["before"], entry["after"])
                if current is None and displaced.exists():
                    # Publication can stop between displacing and installing an entry.
                    known = known or digest(displaced) in (entry["before"], entry["after"])
                if not known:
                    preserved[target] = displaced if displaced.exists() else None
                    continue
                if current != entry["before"]:
                    backup = self.root / "before" / entry["token"] if entry["before"] is not None else None
                    # A crash may have left the old entry beside the target.
                    if (os.name == "nt" and displaced.exists()
                            and digest(displaced) not in (entry["before"], entry["after"])):
                        raise InstallationError(f"setup.concurrent-edit: Inspect the changed displaced entry at {displaced}.")
                    # A missing NTFS target needs no displacement. Keep its old
                    # sibling as evidence if restoration itself is interrupted.
                    if current is not None or os.name != "nt":
                        remove(displaced)
                    publish(backup, target, entry["token"], expected=current)
        for entry in plan["entries"]:
            target = Path(entry["path"])
            for suffix in ("new", "old"):
                sibling = target.parent / f".#ca-setup-{entry['token']}-{suffix}"
                if sibling == preserved.get(target):
                    # A writer filled the vacated name. The displaced entry is
                    # the operator's original, even after we close the journal.
                    continue
                if (os.name == "nt" and suffix == "old" and sibling.exists()
                        and digest(sibling) not in (entry["before"], entry["after"])):
                    raise InstallationError(f"setup.concurrent-edit: Inspect the changed displaced entry at {sibling}.")
                remove(sibling)
        self._close_journal()
        if preserved:
            paths = [f"{target} (previous content at {old})" if old else str(target)
                     for target, old in preserved.items()]
            raise InstallationError("setup.concurrent-edit: Preserved external changes to "
                                    + ", ".join(paths)
                                    + ". Restored the other destinations and closed the transaction. Retry setup when host settings are idle.")

    def apply(self, replacements, *, expected=None):
        with _report_sharing_violation(self.root):
            return self._apply(replacements, expected)

    def _apply(self, replacements, expected):
        self.recover()
        expected = expected or {}
        if not expected.keys() <= replacements.keys():
            raise InstallationError("setup.path: Expected preimages must name replacement destinations.")
        if os.name == "nt":
            from . import windows_files
            windows_files.ensure_directory(self.root.parent)
            windows_files.make_directory(self.root)
        else:
            self.root.mkdir(mode=0o700, parents=True)
        atomic_write(self.root / "owner", _OWNER_MARKER + b"\n", replace=False, creation_mode=0o600)
        (self.root / "before").mkdir(mode=0o700)
        (self.root / "after").mkdir(mode=0o700)
        plan = {"version": 1, "phase": "prepared", "entries": []}
        try:
            for target, value in replacements.items():
                if target not in self.permitted:
                    raise InstallationError(f"setup.path: Unexpected transaction destination {target}")
                token = uuid4().hex
                before = digest(target)
                if target in expected and before != expected[target]:
                    raise InstallationError(f"setup.concurrent-edit: {target} changed after its replacement was prepared.")
                if before is not None:
                    copy(target, self.root / "before" / token)
                    if digest(self.root / "before" / token) != before:
                        raise InstallationError(f"setup.concurrent-edit: {target} changed while saving its previous content.")
                staged = self.root / "after" / token
                if isinstance(value, bytes):
                    atomic_write(staged, value, replace=False, creation_mode=0o600)
                    staged.chmod(target.stat().st_mode & 0o777 if target.exists() else 0o600)
                elif value is not None:
                    copy(value, staged)
                plan["entries"].append({"path": str(target), "token": token, "before": before,
                                        "after": digest(staged) if value is not None else None})
            # Windows flushes each image's writable handle before publication.
            # POSIX also synchronizes the directory entries.
            if os.name != "nt":
                sync_tree(self.root)
            journal = regular_path(self.root / "journal.json")
            atomic_write(journal, json.dumps(plan).encode(), replace=False, creation_mode=0o600)
            for entry in plan["entries"]:
                target = Path(entry["path"])
                if digest(target) != entry["before"]:
                    raise InstallationError(f"setup.concurrent-edit: {target} changed during preparation.")
                source = self.root / "after" / entry["token"] if entry["after"] is not None else None
                publish(source, target, entry["token"], expected=entry["before"])
            plan["phase"] = "committed"
            atomic_write(journal, json.dumps(plan).encode(), replace=True)
        except BaseException as exc:
            try:
                self.recover()
            except _SharingViolation:
                raise
            except Exception as recovery:
                if self.root.exists():
                    raise InstallationError(f"setup.recovery: Retained {self.root}. {recovery}") from exc
                raise recovery from exc
            raise
        self.recover()
        return {Path(entry["path"]) for entry in plan["entries"] if entry["before"] != entry["after"]}
