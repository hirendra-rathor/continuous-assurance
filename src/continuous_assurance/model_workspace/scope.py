"""Bind modeling responsibilities to literal paths and grow their coverage by union."""

from pathlib import Path
import stat

from ..contract_validation.schemas import validate_payload
from ..file_boundary import open_directory, owned, regular_stream
from ..repository_files import InputError, bounded_file_read, checked_path
from ..yaml_loader import YamlLoadError, load_yaml_bytes
from .source_revision import _git


def directory_root(scope):
    """Legacy directories produce relative inventory rows. Named areas use repository paths."""
    return scope if isinstance(scope, str) else "."


def areas(scope):
    if isinstance(scope, str):
        return [{"responsibility": f"Full coverage of {scope}", "paths": [scope]}]
    return scope["areas"]


def roots(scope):
    return tuple(sorted({path for area in areas(scope) for path in area["paths"]}))


def git_roots(scope):
    """Preserve legacy Git spelling checks. Named scopes can limit the Git pathspec."""
    selected = roots(scope)
    return () if isinstance(scope, str) or "." in selected else selected


def contains(selected, path):
    return any(parent == "." or path == parent or path.startswith(parent + "/") for parent in selected)


def child_selection(scope):
    """Look up only the next named components until reaching a selected root."""
    if isinstance(scope, str):
        return {}
    children = {}
    selected = roots(scope)
    for path in selected:
        parent = Path(".")
        for part in Path(path).parts:
            if contains(selected, parent.as_posix()):
                break
            children.setdefault(parent.as_posix(), set()).add(part)
            parent /= part
    return children


def named_scope(value, tooling):
    errors = validate_payload(tooling, "model-source", value, definition="namedScope")
    if errors:
        raise InputError("corpus.modeling-scope-invalid", f"Supply responsibilities and their repository-relative paths: {errors}")
    ordered = {}
    for area in value["areas"]:
        name = area["responsibility"].strip()
        if not name or name in ordered or any(not char.isprintable() for char in name):
            raise InputError("corpus.modeling-scope-invalid", "Give each responsibility a distinct, single-line name.")
        for path in area["paths"]:
            if path != ".":
                checked_path(path)
            if any(part.casefold() in {".git", ".assurance"} for part in Path(path).parts):
                raise InputError("corpus.modeling-scope-invalid", f"Choose source outside Git and model storage: {path}.")
        ordered[name] = sorted(area["paths"])
    return {"areas": [{"responsibility": name, "paths": paths} for name, paths in sorted(ordered.items())]}


def read_scope_file(path, tooling):
    try:
        with owned(open_directory(path.parent.resolve(strict=True))) as parent, regular_stream(parent, path.name) as stream:
            return named_scope(load_yaml_bytes(bounded_file_read(stream)), tooling)
    except (OSError, YamlLoadError) as exc:
        raise InputError("corpus.modeling-scope-invalid", f"Cannot read the selected scope file: {exc}") from exc


def check_locations(source, paths, *, model=None):
    """Check newly selected roots. A retained root may later be deleted in Git."""
    for path in paths:
        member = source
        try:
            for part in Path(path).parts:
                member /= part
                info = member.lstat()
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise ValueError("symbolic link or reparse point")
                if stat.S_ISDIR(info.st_mode):
                    if part.startswith(".") or (member / ".git").exists():
                        raise ValueError("hidden directory or nested repository")
                elif not stat.S_ISREG(info.st_mode):
                    raise ValueError("expected a directory or regular file")
            if model is not None and member.is_relative_to(model):
                raise ValueError("inside selected model storage")
        except (OSError, ValueError) as exc:
            raise InputError("corpus.modeling-scope-invalid", f"Cannot select {path!r} as source: {exc}") from exc


def check_committed_locations(source, paths, commit):
    """Require each new literal location to exist with its exact committed spelling."""
    for path in sorted(set(paths) - {"."}):
        entries = _git(source, "--literal-pathspecs", "ls-tree", "-z", "--full-tree", commit, "--", path)
        names = {entry.split(b"\t", 1)[1].decode("utf-8", "surrogateescape")
                 for entry in entries.split(b"\0") if entry}
        if path not in names:
            raise InputError("corpus.modeling-scope-invalid",
                             f"Select a path with its exact spelling in commit {commit}: {path!r}.")


def extend(scope, additions):
    """Return the preserved union and just the new responsibility/path obligations."""
    previous = {area["responsibility"]: set(area["paths"]) for area in areas(scope)}
    delta = []
    for area in additions["areas"]:
        name = area["responsibility"]
        paths = previous.setdefault(name, set())
        added = sorted(set(area["paths"]) - paths)
        if added:
            paths.update(added)
            delta.append({"responsibility": name, "paths": added})
    if not delta:
        return scope, []
    union = [{"responsibility": name, "paths": sorted(paths)} for name, paths in sorted(previous.items())]
    return {"areas": union}, delta
