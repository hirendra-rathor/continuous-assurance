"""Remember successful local checks outside the model that supplies their claims.

The operator's private state directory owns these receipts. Readers only compare
existing receipts; explicit validation publishes them after checking stable inputs.
"""

from hashlib import sha256
import json
import os
from pathlib import Path
import stat
from unicodedata import normalize

from ..repository_files import InputError, atomic_write, path_within
from ..model_workspace.registry import ca_home
from ..protected_state import UnsafeState, is_link, read_descriptor, regular_path, trusted_directory, trusted_file


PURPOSES = frozenset({"model-check", "qualification", "baseline"})


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def qualification_record(state, validation_raw):
    """Bind authority and author decisions without making diagnostic reads stale."""
    return {"state": {key: value for key, value in state.items() if key != "last_invocation"},
            "validation": sha256(validation_raw).hexdigest()}


def model_check_record(validation):
    """A model check can be reused only for the same attempt and captured inputs."""
    return {"attempt": validation["attempt"], "software_release": validation["software_release"],
            "candidate": validation["basis"]["candidate"], "resources": validation["basis"]["resources"],
            "model": validation["checks"]["model"]}


def _location_key(path):
    """Use equivalent case/Unicode spellings without listing ancestor contents.

    Normalize a component only when both spellings identify the same entry.
    Different directories on case-sensitive storage keep distinct path keys.
    """
    current = Path(path.anchor)
    for part in path.parts[1:]:
        original = current / part
        alias = current / normalize("NFC", part).casefold()
        try:
            equivalent = os.path.samestat(original.lstat(), alias.lstat())
        except OSError:
            equivalent = False
        current = alias if equivalent else original
    return str(current)


def _path(workspace, purpose, *, create):
    if purpose not in PURPOSES:
        raise ValueError("Unknown local validation receipt purpose")
    directory = ca_home() / "state/validation"
    selection = getattr(workspace, "selected", None)
    if selection and selection.clone_id:
        directory /= selection.clone_id
    directory = regular_path(directory)
    if any(path_within(directory, root) for root in (workspace.source, workspace.root)):
        raise InputError("lifecycle.local-authority-unavailable",
                         "Keep the operator validation store outside the source and selected model directories.")
    if not create and not directory.exists():
        return None
    trusted_directory(directory, create=create)
    if os.name != "nt" and directory.stat().st_mode & 0o077:
        raise InputError("lifecycle.local-authority-unavailable",
                         f"Local validation state must be private to its owner: {directory}.")
    identity = []
    for root in (workspace.source, workspace.root):
        info = root.stat(follow_symlinks=False)
        if not stat.S_ISDIR(info.st_mode) or is_link(root):
            raise InputError("lifecycle.local-authority-unavailable", "A selected workspace directory was replaced.")
        identity.append([_location_key(root), info.st_dev, info.st_ino])
    return directory / (purpose + "-" + _digest({"workspace": identity, "purpose": purpose}) + ".receipt")


def _failure(exc):
    return InputError("lifecycle.local-authority-unavailable",
                      f"Cannot use the operator's local validation state: {exc}. "
                      "Restore private operator-owned storage, then explicitly validate the model.")


def locally_validated(workspace, purpose, value):
    """Read without creating state, acquiring a write lock, or running policies."""
    try:
        path = _path(workspace, purpose, create=False)
        if path is None:
            return False
        trusted_file(path)
        try:
            descriptor = read_descriptor(path)
        except FileNotFoundError:
            return False
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or (os.name != "nt" and
                    (info.st_uid != os.getuid() or info.st_mode & 0o077)):
                raise InputError("lifecycle.local-authority-unavailable", "A local validation receipt has unsafe ownership or permissions.")
            try:
                record = json.loads(stream.read(65537))
                return (record["purpose"] == purpose and record["evidence_digest"] == _digest(value)
                        and _location_key(Path(record["source_worktree"])) == _location_key(workspace.source)
                        and _location_key(Path(record["model_directory"])) == _location_key(workspace.root))
            except (ValueError, TypeError, KeyError, UnicodeError):
                return False
    except (UnsafeState, OSError) as exc:
        raise _failure(exc) from exc


def _publication_path(workspace, purpose):
    path = _path(workspace, purpose, create=True)
    trusted_file(path)
    if os.name != "nt" and path.exists() and path.stat().st_mode & 0o077:
        raise InputError("lifecycle.local-authority-unavailable", "A local validation receipt is not private to its owner.")
    return path


def prepare_validation(workspace, *purposes):
    """Reject an unusable authority store before a producer changes model records."""
    try:
        for purpose in purposes:
            _publication_path(workspace, purpose)
    except (UnsafeState, OSError) as exc:
        raise _failure(exc) from exc


def remember_validation(workspace, purpose, value):
    """Publish one checked result after its producer has verified input stability."""
    try:
        path = _publication_path(workspace, purpose)
        record = {"purpose": purpose, "source_worktree": str(workspace.source), "model_directory": str(workspace.root),
                  "evidence_digest": _digest(value)}
        atomic_write(path, (json.dumps(record, sort_keys=True) + "\n").encode(), replace=True, creation_mode=0o600)
    except (UnsafeState, OSError) as exc:
        raise _failure(exc) from exc


def require_local_validation(workspace, purpose, value):
    if not locally_validated(workspace, purpose, value):
        raise InputError("lifecycle.local-validation-unverified",
                         "Recorded passing validation is an unverified claim by the model's author. "
                         "Run 'ca modeler lifecycle verify-local' with the source and model selection to validate it locally.")
