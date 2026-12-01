"""Identify the calling worktree and its common Git directory."""

from configparser import ConfigParser, Error as ConfigError
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
from unicodedata import normalize

from ..file_boundary import descend, entry_stat, open_directory, owned, reading_within, regular_stream
from ..repository_files import InputError, canonical_directory, path_within, same_path, scan_directory
from .checkout import git


@dataclass(frozen=True)
class Clone:
    source: Path
    common: Path


def find_clone(source, *, require_root=False):
    source = canonical_directory(source)
    for parent in (source, *source.parents):
        if os.path.lexists(parent / ".git"):
            # A broken checkout is a discovery error, never a plain directory.
            top = Path(os.fsdecode(git(source, "rev-parse", "--show-toplevel").removesuffix(b"\n")))
            if not same_path(top, parent):
                raise InputError("corpus.workspace-path-invalid", "Git reports a worktree outside the selected source.")
            if require_root and not same_path(top, source):
                raise InputError("corpus.workspace-input-invalid",
                                 "Select the Git worktree root as the source directory; "
                                 "give a source subdirectory as its scope.")
            common = git(source, "rev-parse", "--path-format=absolute", "--git-common-dir")
            return Clone(canonical_directory(top), canonical_directory(Path(os.fsdecode(common.removesuffix(b"\n")))))
    return None


def check_destination(source, model, *additional, clone=None):
    """Reject overlap with a write destination even before it exists."""
    excluded = {source}
    if clone is not None:
        excluded.add(clone.common)
        entries = git(clone.source, "worktree", "list", "--porcelain", "-z").split(b"\0")
        excluded.update(Path(os.fsdecode(entry[9:])) for entry in entries if entry.startswith(b"worktree "))
    for destination in (model, *additional):
        if any(path_within(destination, other) or path_within(other, destination) or destination == other
               or destination.is_relative_to(other) or other.is_relative_to(destination) for other in excluded):
            raise InputError("corpus.workspace-path-invalid",
                             f"Keep the write destination outside the source worktrees and Git metadata: {destination}.")


def _pointer(parent, name, prefix=b""):
    with regular_stream(parent, name) as stream:
        value = stream.read(8193).removesuffix(b"\n").removesuffix(b"\r")
    if len(value) > 8192 or not value.startswith(prefix) or not value[len(prefix):] or b"\0" in value:
        raise InputError("corpus.workspace-path-invalid", f"Invalid Git directory pointer in {name}.")
    return Path(os.fsdecode(value[len(prefix):]))


def worktree_git_directory(source):
    """Read only the authorized project's .git entry, without running Git."""
    with owned(open_directory(source)) as parent:
        try:
            info = entry_stat(parent, ".git")
        except FileNotFoundError:
            _reject_known_nested_source(source)
            return None
        if stat.S_ISDIR(info.st_mode):
            return source / ".git"
        return (source / _pointer(parent, ".git", b"gitdir: ")).resolve()


def _reject_known_nested_source(source):
    """Inspect only authorized ancestor entries; never extend a read grant."""
    for ancestor in source.parents:
        try:
            with owned(open_directory(ancestor)) as parent:
                try:
                    entry_stat(parent, ".git")
                except FileNotFoundError:
                    continue
        except InputError as exc:
            if exc.code == "corpus.workspace-access-denied":
                return  # Unavailable ancestry cannot declare this source non-Git.
            raise
        raise InputError("corpus.workspace-input-invalid",
                         "Select the Git worktree root as the source directory; "
                         "give a source subdirectory as its scope.")


def common_git_directory(git_directory):
    """Read commondir only after the caller has authority for the Git directory."""
    with owned(open_directory(git_directory)) as parent:
        try:
            pointer = _pointer(parent, "commondir")
        except FileNotFoundError:
            return git_directory
    return (git_directory / pointer).resolve(strict=True)


def matches_directory(left, right):
    """Compare recorded path spellings without enumerating their ancestors."""
    if str(left) == str(right):
        return True
    return (normalize("NFC", str(left)).casefold() == normalize("NFC", str(right)).casefold()
            and same_path(left, right))


def _points_to_source(descriptor, admin, source):
    # Git can store the backlink relative to the worktree administration directory.
    target = Path(os.path.abspath(admin / _pointer(descriptor, "gitdir")))
    return target.name == ".git" and matches_directory(target.parent, source)


def main_worktree(common):
    """Find a main worktree from registered metadata without following config includes."""
    try:
        with owned(open_directory(common)) as directory, regular_stream(directory, "config") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            return None
        config = ConfigParser(interpolation=None, strict=False, allow_no_value=True, delimiters=("=",))
        config.read_string(raw.decode("utf-8"))
        # ConfigParser defaults and section casing do not have Git's semantics.
        if config.defaults() or any(section.lower() == "core" and section != "core" for section in config.sections()):
            return None
        if config.getboolean("core", "bare", fallback=False) is not False:
            return None
        if any(section.lower() == "include" or section.lower().startswith(('includeif "', "includeif."))
               for section in config.sections()):
            return None
        value = config.get("core", "worktree", fallback=None)
        if value is None:
            return common.parent if common.name == ".git" and not config.has_option("core", "worktree") else None
        if value and value.startswith('"'):
            if re.fullmatch(r'"(?:[^"\\\x00-\x1f]|\\["\\ntb])*"', value) is None:
                return None
            value = json.loads(value)
        elif value and any(character in value for character in '"\\#;\r\n'):
            return None
        if not value or "\0" in value or value.startswith(("~", "%(")):
            return None
        return (common / value).resolve(strict=False)
    except (OSError, ValueError, RuntimeError, ConfigError):
        return None


def unverified_main_pointer(source, commons):
    """Recognize an unsupported layout for diagnostics without authorizing model access."""
    commons = tuple(commons)
    if not commons:
        return False
    try:
        with reading_within([source]):
            admin = worktree_git_directory(source)
        return admin is not None and any(matches_directory(admin, common) for common in commons)
    except (OSError, ValueError, RuntimeError):
        return False


def candidate_git_directories(common, source):
    """Yield every path-matching candidate from the registered clone's metadata."""
    main = main_worktree(common)
    if main is not None and matches_directory(main, source):
        yield common
    records = common / "worktrees"
    try:
        with owned(open_directory(records)) as parent, scan_directory(parent) as children:
            for child in children:
                admin = records / child.name
                try:
                    with owned(descend(parent, (child.name,))) as descriptor:
                        if _points_to_source(descriptor, admin, source):
                            yield admin
                except (InputError, OSError, ValueError):
                    continue  # An inaccessible or stale sibling cannot establish membership.
    except (InputError, OSError):
        pass


def confirms_worktree(source, common, admin):
    """Check both ends of a linked worktree using the caller's pinned roots."""
    if admin == common:
        main = main_worktree(common)
        if main is None or not matches_directory(main, source):
            return False
    else:
        with owned(open_directory(admin)) as descriptor:
            if not _points_to_source(descriptor, admin, source):
                return False
    git_dir = worktree_git_directory(source)
    return (git_dir is not None and matches_directory(git_dir, admin)
            and matches_directory(common_git_directory(admin), common))
