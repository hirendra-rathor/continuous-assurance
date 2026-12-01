"""Interpret directory rules through a source loader's selected tree.

Readers supply immediate child names and resolved entry types. They own I/O and
symlink resolution; this interpreter owns matching, membership and cardinality.
The selected root may be a captured context's parent or an area manifest's root.
"""

from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from .definitions import _name_pattern
from .results import input_failure_code


def ignored_basename(name, patterns):
    """Match an excluded name before inspecting its type, links, or contents."""
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def inspect_source_tree(layout: dict, reader, root: str) -> dict:
    """Aggregate independent faults without acquiring any member contents.

    ``directory_entries(path)`` returns immediate basenames. ``entry_info(path)``
    returns (resolved repository-relative path, file/directory/other, has_link).
    Readers raise ValueError or OSError for unavailable or unsafe entries.
    """
    result = {"entries": [], "diagnostics": []}
    root = PurePosixPath(root).as_posix()

    def error(code, path, detail):
        result["diagnostics"].append({"code": code, "path": path, "detail": detail})

    try:
        boundary, kind, linked = reader.entry_info(root)
        if kind != "directory":
            raise ValueError("The selected tree root is not a directory.")
    except (OSError, ValueError, RuntimeError) as exc:
        error(input_failure_code(exc, "layout.root-invalid"), root, str(exc))
        return result

    if linked and layout["tree"]["symlinks"] == "reject":
        error("layout.path-invalid", root, "The symlink policy rejects the root.")
        return result

    def visit(directory, spec, captures, ancestry):
        patterns = [_name_pattern(node["name"], layout["path_variables"]) for node in spec["children"]]
        counts, ambiguous = [0] * len(patterns), set()
        try:
            names = sorted(reader.directory_entries(directory))
        except (OSError, ValueError, RuntimeError) as exc:
            error(input_failure_code(exc, "layout.directory-unreadable"), directory, str(exc))
            return
        for name in names:
            if ignored_basename(name, layout["tree"].get("ignore_basenames", [])):
                continue
            path = str(PurePosixPath(directory) / name)
            matches = [(i, pattern.fullmatch(name)) for i, pattern in enumerate(patterns)]
            matches = [(i, match) for i, match in matches if match]
            if not matches:
                if spec["unmatched"] == "reject":
                    error("layout.unexpected-entry", path, "No child rule matches this basename.")
                continue
            if len(matches) != 1:
                error("layout.ambiguous-entry", path, "Several child rules match this basename.")
                ambiguous.update(i for i, _ in matches)
                continue
            index, match = matches[0]
            node = spec["children"][index]
            counts[index] += 1
            try:
                target, kind, linked = reader.entry_info(path)
                if not PurePosixPath(target).is_relative_to(boundary):
                    raise ValueError("The entry leaves the selected tree root.")
                if linked and layout["tree"]["symlinks"] == "reject":
                    raise ValueError("The symlink policy rejects this entry.")
                if kind == "directory" and target in ancestry:
                    raise ValueError("Directory cycle.")
            except (OSError, ValueError, RuntimeError) as exc:
                error(input_failure_code(exc, "layout.path-invalid"), path, str(exc))
                continue
            if kind != node["kind"]:
                error("layout.kind-invalid", path, f"Expected {node['kind']}.")
                continue
            bound = {**captures, **match.groupdict()}
            entry = {"path": path, "role": node["role"], "captures": bound}
            for key in ("entity", "content"):
                if key in node:
                    entry[key] = node[key].copy() if key == "content" else node[key]
            result["entries"].append(entry)
            if kind == "directory":
                visit(path, node, bound, ancestry | {target})
        for index, (node, count) in enumerate(zip(spec["children"], counts, strict=True)):
            bounds = node["count"]
            if index not in ambiguous and (count < bounds["min"] or (bounds["max"] is not None and count > bounds["max"])):
                error("layout.count-invalid", directory, f"{node['role']}: found {count}, expected {bounds}.")

    visit(root, layout["tree"], {}, {boundary})
    return result


def classify_path(layout: dict, relative: str) -> dict | None:
    """Classify a member address without I/O; full tree checks belong to loading."""
    captures, node = {}, layout["tree"]
    for part in PurePosixPath(relative).parts:
        matches = [(child, _name_pattern(child["name"], layout["path_variables"]).fullmatch(part))
                   for child in node.get("children", [])]
        matches = [(child, match) for child, match in matches if match]
        if len(matches) != 1:
            return None
        node, match = matches[0]
        captures.update(match.groupdict())
    return {**node, "captures": captures}
