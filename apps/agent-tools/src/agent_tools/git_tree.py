"""Read selected committed path metadata without expanding unselected subtrees.

Baseline content reads and history admission share this bounded selection logic;
the caller owns the Git reader's aggregate request budget.
"""

from .errors import ToolError
from .git_process import COMMIT, GitReader


def metadata(git: GitReader, commit: str, paths: tuple[str, ...]) -> dict[str, dict]:
    observations = {p: {"path": p, "commit": commit, "object": None,
                        "mode": None, "size": None, "state": "absent"} for p in paths}
    # An ancestor pathspec would expand its subtree when Git also descends for a
    # selected child. Query only the deepest selections; -t includes their tree
    # ancestors. A second batch recovers selected ancestors that are not trees.
    deepest = tuple(p for p in paths if not any(other.startswith(p + "/") for other in paths))
    _tree_metadata(git, commit, deepest, observations)
    missing_ancestors = tuple(p for p in paths if p not in deepest and observations[p]["state"] == "absent")
    if missing_ancestors:
        _tree_metadata(git, commit, missing_ancestors, observations)
    return observations


def _tree_metadata(git: GitReader, commit: str, paths: tuple[str, ...], observations: dict[str, dict]) -> None:
    # Literal, nonrecursive pathspecs preserve selected directory metadata without
    # enumerating its contents. Filter unselected names before qualifying them.
    data = git.read("ls-tree", "-zt", "--full-tree", commit, "--", *paths)
    selected = {p.encode("utf-8"): p for p in observations}
    tokens = data.split(b"\0")
    if tokens.pop() != b"":
        raise ToolError("invalid-git-output", "Incomplete committed tree metadata")
    try:
        for token in tokens:
            header, raw_path = token.split(b"\t", 1)
            if raw_path not in selected:
                continue
            path = selected[raw_path]
            mode, kind, oid = header.decode("ascii").split()
            if not COMMIT.fullmatch(oid) or mode not in ("040000", "100644", "100755", "120000", "160000"):
                raise ValueError("unsupported tree metadata")
            expected_kind = "tree" if mode == "040000" else "commit" if mode == "160000" else "blob"
            if kind != expected_kind:
                raise ValueError("mode does not match object kind")
            state = {"040000": "directory", "120000": "symlink", "160000": "submodule"}.get(mode, "pending")
            observations[path].update(object=oid, mode=mode, state=state)
    except ToolError:
        raise
    except (ValueError, UnicodeError) as exc:
        raise ToolError("invalid-git-output", "Malformed committed tree metadata") from exc
