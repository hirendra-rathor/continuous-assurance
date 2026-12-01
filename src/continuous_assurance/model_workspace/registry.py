"""Persist one selected model per local clone in the operator's private CA home."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

from ..file_boundary import reading_within
from ..protected_state import UnsafeState, read_descriptor, regular_path, trusted_directory, trusted_file
from ..repository_files import InputError, atomic_write, canonical_directory, path_within, same_path
from .clone import (candidate_git_directories, check_destination, confirms_worktree, find_clone,
                    matches_directory, unverified_main_pointer, worktree_git_directory)


_CONFIG_FILE = "config.json"
_CONFIG_STAGE = "config.lock"
_REGISTRY_GUARD = Path("state", "clone-registry.guard")
_JSON_VALUE_SEPARATOR = re.compile(r"\s*:\s*")


def ca_home():
    # The host selects the profile. Resolve its aliases before appending private
    # state, whose own components must still pass protected-state link checks.
    return Path.home().resolve() / ".continuous-assurance"


@dataclass(frozen=True)
class Selection:
    source: Path
    model: Path
    clone_id: str | None = None

    def __post_init__(self):
        if _overlaps_private_state(self.model):
            raise InputError("corpus.workspace-path-invalid", "The model directory overlaps private CA state.")


def _invalid(detail):
    return InputError("corpus.workspace-registry-invalid", f"Cannot use {ca_home() / _CONFIG_FILE}: {detail}")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _reject_constant(token):
    raise ValueError(f"invalid JSON constant {token!r}")


@dataclass
class _ProfileConfig:
    text: str | None
    clones: dict
    keys: tuple[str, ...]

    def updated_bytes(self):
        # Replace only the managed value. Re-encoding unrelated JSON values
        # could round numbers in settings the registry does not interpret.
        text = self.text if self.text is not None else "{}\n"
        first_break = re.search(r"\r\n?|\n", text)
        newline = first_break.group() if first_break else "\n"
        value = json.dumps(self.clones, indent=2, sort_keys=True).replace("\n", newline + "  ")
        decoder = json.JSONDecoder()
        opening = text.index("{") + 1
        cursor = opening
        # The reader has validated these members and retained their order.
        for key in self.keys:
            _, end = decoder.raw_decode(text, text.index('"', cursor))
            start = _JSON_VALUE_SEPARATOR.match(text, end).end()
            _, cursor = decoder.raw_decode(text, start)
            if key == "clones":
                return (text[:start] + value + text[cursor:]).encode()
        separator = "," if self.keys else newline
        return (text[:opening] + newline + '  "clones": ' + value + separator + text[opening:]).encode()


def _read_config():
    path = ca_home() / _CONFIG_FILE
    try:
        regular_path(path)
        if not path.parent.exists():
            return _ProfileConfig(None, {}, ())
        trusted_file(path)
        try:
            descriptor = read_descriptor(path)
        except FileNotFoundError:
            return _ProfileConfig(None, {}, ())
        with os.fdopen(descriptor, encoding="utf-8", newline="") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("expected a regular file")
            if os.name != "nt" and info.st_mode & 0o077:
                raise ValueError("the file must be private. Run chmod 600 ~/.continuous-assurance/config.json")
            text = stream.read()
            data = json.loads(text.removeprefix("\ufeff"), object_pairs_hook=_unique, parse_constant=_reject_constant)
        if not isinstance(data, dict):
            raise ValueError("expected a configuration object")
        entries = data.get("clones", {})
        if not isinstance(entries, dict):
            raise ValueError("expected clones to be a mapping")
        ids = set()
        for key, entry in entries.items():
            if (not Path(key).is_absolute() or ".." in Path(key).parts or not isinstance(entry, dict)
                    or set(entry) != {"clone_id", "model_directory"}):
                raise ValueError(f"invalid clone entry for {key!r}")
            ident, model = entry["clone_id"], entry["model_directory"]
            if (not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", ident)
                    or ident in ids or not isinstance(model, str) or not Path(model).is_absolute()
                    or ".." in Path(model).parts):
                raise ValueError(f"invalid clone ID or model directory for {key!r}")
            ids.add(ident)
        return _ProfileConfig(text, entries, tuple(data))
    except (OSError, ValueError, RuntimeError) as exc:
        raise _invalid(exc) from exc


def _unassociated():
    return InputError("corpus.workspace-unassociated",
                      "Open a registered Git worktree. Create a personal model or use 'ca associate-model' for its clone.")


def _unsupported_worktree():
    return InputError("corpus.workspace-layout-unsupported",
                      "The clone's Git metadata does not verify this worktree. Select a verified worktree. "
                      "For a separate main Git directory, configure core.worktree in the clone's local Git config.")


def _require_worktree(source, common):
    # A conventional main worktree contains the common directory itself. A
    # gitfile needs independent evidence from the clone that owns the model.
    try:
        admin = worktree_git_directory(source)
        if admin == source / ".git" and matches_directory(admin, common):
            return
        if admin is not None:
            for candidate in candidate_git_directories(common, source):
                if matches_directory(candidate, admin) and confirms_worktree(source, common, candidate):
                    return
    except (OSError, ValueError, RuntimeError) as exc:
        raise _unsupported_worktree() from exc
    raise _unsupported_worktree()


def registered(source, common):
    entries = _read_config().clones
    entry = entries.get(str(common))
    if entry is None:
        # Bounded readers retain the authorized spelling and cannot enumerate ancestors.
        entry = next((value for path, value in entries.items() if matches_directory(Path(path), common)), None)
    if entry is None:
        raise _unassociated()
    _require_worktree(source, common)
    return _selection(source, entry)


def _selection(source, entry):
    model = Path(entry["model_directory"])
    if _overlaps_private_state(model):
        raise InputError("corpus.workspace-path-invalid",
                         f"The registered model directory overlaps private CA state: {model}. "
                         "Use 'ca associate-model' with a valid model directory to repair the association.")
    if model.resolve(strict=False) != model:
        raise InputError("corpus.workspace-access-denied", "The registered model path changed. Associate the intended directory explicitly.")
    return Selection(source, model, entry["clone_id"])


@dataclass(frozen=True)
class RegisteredBinding:
    selection: Selection
    common: Path
    admin: Path
    directories: dict[Path, tuple[int, int]]

    def current(self):
        """A retained capture depends on this mapping and these directory identities."""
        entry = _read_config().clones.get(str(self.common))
        if (entry is None or entry["clone_id"] != self.selection.clone_id
                or entry["model_directory"] != str(self.selection.model)):
            return False
        try:
            with reading_within(self.directories):
                return confirms_worktree(self.selection.source, self.common, self.admin)
        except (OSError, ValueError, RuntimeError):
            return False


def _verified_directories(source, common, admin):
    # A path match can be a stale worktree record or registry key. Only the
    # reciprocal checks make it a candidate for model selection.
    directories = {}
    try:
        for path in dict.fromkeys((admin, common, source)):
            info = path.stat()
            directories[path] = (info.st_dev, info.st_ino)
        with reading_within(directories):
            if confirms_worktree(source, common, admin):
                return directories
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def registered_binding(source):
    """Verify every registry-side candidate before selecting one model."""
    entries = _read_config().clones
    matches = []
    for key, entry in entries.items():
        common = Path(key)
        for admin in candidate_git_directories(common, source):
            directories = _verified_directories(source, common, admin)
            if directories is not None:
                matches.append((common, admin, entry, directories))
    if not matches:
        if unverified_main_pointer(source, (Path(key) for key in entries)):
            raise _unsupported_worktree()
        raise _unassociated()
    if len(matches) > 1:
        raise InputError("corpus.workspace-ambiguous",
                         "Multiple registered clone entries identify this worktree. Correct the duplicate association before reopening.")
    common, admin, entry, directories = matches[0]
    selection = _selection(source, entry)
    info = selection.model.stat()
    directories[selection.model] = (info.st_dev, info.st_ino)
    return RegisteredBinding(selection, common, admin, directories)


def destination_path(value):
    path = Path(value).expanduser()
    try:
        if path.is_symlink() and not path.exists():
            raise OSError("broken model directory link")
        return canonical_directory(path) if path.is_dir() else path.resolve()
    except (OSError, RuntimeError) as exc:
        raise InputError("corpus.workspace-root-unavailable", f"Cannot select {path}: {exc}.") from exc


def selected(source, model_directory=None):
    source = canonical_directory(source)
    clone = find_clone(source, require_root=True)
    if clone is None:
        if model_directory is None:
            raise InputError("corpus.workspace-unassociated", "A source outside Git requires an explicit model directory.")
        result = Selection(source, destination_path(model_directory))
    else:
        result = registered(clone.source, clone.common)
        if (model_directory is not None and destination_path(model_directory) != result.model
                and not same_path(model_directory, result.model)):
            raise InputError("corpus.workspace-identity-mismatch",
                             f"This clone selects {result.model}. Use 'ca associate-model' to change its model.")
    check_destination(result.source, result.model, clone=clone)
    return result


def _discard_interrupted_write(path):
    if os.name == "nt":
        from .. import windows_files as nt
        try:
            descriptor = nt.open_regular(path, access=nt.con.GENERIC_READ | nt.con.DELETE, share=0)
        except FileNotFoundError:
            return
        with nt.owned(descriptor):
            nt.discard(descriptor)
    else:
        trusted_file(path)
        path.unlink(missing_ok=True)


@contextmanager
def _locked(home, clone):
    from .._tools.runtime_checks import InstallationError
    from ..setup_transaction import locked
    with ExitStack() as stack:
        try:
            # Registration must keep its private files outside every worktree.
            guard = regular_path(home / _REGISTRY_GUARD)
            check_destination(clone.source, home / _CONFIG_FILE, guard, clone=clone)
            trusted_directory(home, create=True)
            stack.enter_context(locked([guard]))
            # Only the guard owner can know that a leftover stage has no writer.
            _discard_interrupted_write(home / _CONFIG_STAGE)
        except InstallationError as exc:
            if str(exc).startswith("setup.busy:"):
                raise InputError("corpus.workspace-registry-busy", "The clone registry is busy. Please retry when the active registration finishes.") from exc
            raise _invalid(exc) from exc
        except (OSError, UnsafeState) as exc:
            raise _invalid(exc) from exc
        yield


def _identifier(common, entries):
    name = common.parent.name if common.name == ".git" else common.stem
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "clone"
    digest = sha256(os.fsencode(common)).hexdigest()
    used = {e["clone_id"] for e in entries.values()}
    for size in range(10, 65, 2):
        ident = f"{slug}-{digest[:size]}"
        if ident not in used:
            return ident
    raise _invalid("no unique clone identifier is available")


def _reserved_entry(entry, target, *, case_witness=None):
    name = entry.name.rstrip(" .") if os.name == "nt" else entry.name
    if name.casefold() != target.name or not matches_directory(entry.parent, target.parent):
        return False
    if name == target.name or same_path(entry, target):
        return True
    if entry.exists() or target.exists():
        return False  # Distinct entries on this filesystem.
    # For an absent reserved name, an existing sibling can establish how the
    # parent resolves case. Until then, keep the ambiguous spelling reserved.
    return (case_witness is None or not case_witness.exists()
            or same_path(case_witness, case_witness.with_name(case_witness.name.upper())))


def _overlaps_private_state(model):
    home = ca_home()
    state = home / "state"
    if home.is_relative_to(model) or path_within(home, model) or _reserved_entry(model, home) or path_within(model, state):
        return True
    if _reserved_entry(model, home / "models", case_witness=state):
        return True
    # The model itself can be absent. Its ancestors may already identify the
    # private tree under another spelling, or include a still-reserved filename.
    protected = (state, home / _CONFIG_FILE, home / _CONFIG_STAGE)
    return any(_reserved_entry(entry, target, case_witness=state)
               for entry in (model, *model.parents) for target in protected)


@contextmanager
def registration(source, destination, *, associate=False):
    """Validate or initialize inside the lock. Publish only on successful exit."""
    clone = find_clone(source, require_root=True)
    if clone is None:
        if associate or destination is None:
            raise InputError("corpus.workspace-unassociated", "Outside Git, supply the source and model directories explicitly.")
        result = Selection(canonical_directory(source), destination_path(destination))
        check_destination(result.source, result.model)
        yield result
        return
    _require_worktree(clone.source, clone.common)
    home = ca_home()
    with _locked(home, clone):
        config = _read_config()
        entries = config.clones
        key = str(clone.common)
        previous = entries.get(key)
        ident = previous["clone_id"] if previous else _identifier(clone.common, entries)
        if destination is not None:
            model = destination_path(destination)
        elif previous:
            model = Path(previous["model_directory"])
        else:
            model = ca_home() / "models" / ident
        entry = {"clone_id": ident, "model_directory": str(model)}
        if previous and previous != entry and not associate:
            raise InputError("corpus.workspace-identity-mismatch",
                             f"This clone already selects {previous['model_directory']}. Use 'ca associate-model' to change it.")
        check_destination(clone.source, model, clone=clone)
        selection = (_selection(clone.source, previous) if previous and destination is None
                     else Selection(clone.source, model, ident))
        if previous == entry and model.resolve(strict=False) != model:
            raise InputError("corpus.workspace-access-denied", "The registered model path changed. Associate the intended directory explicitly.")
        if previous == entry and not model.is_dir():
            raise InputError("corpus.workspace-root-unavailable", f"The registered model directory is unavailable: {model}.")
        if not associate and destination is None and not previous:
            try:
                trusted_directory(home / "models", create=True)
            except (OSError, UnsafeState) as exc:
                raise _invalid(exc) from exc
        yield selection
        if entry != previous:
            # Editors do not take the CA guard. Keep settings saved during
            # preparation, but require a retry if the registration basis changed.
            latest = _read_config()
            if latest.clones != entries or (config.text is not None and latest.text is None):
                raise InputError("corpus.workspace-registry-busy",
                                 "config.json was removed or its clone associations changed during preparation. "
                                 "Check the configuration and retry.")
            latest.clones[key] = entry
            try:
                atomic_write(home / _CONFIG_FILE, latest.updated_bytes(), replace=True, creation_mode=0o600,
                             staging_name=_CONFIG_STAGE)
            except OSError as exc:
                raise _invalid(exc) from exc
