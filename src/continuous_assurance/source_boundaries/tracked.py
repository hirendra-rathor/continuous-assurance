"""Batch committed path membership for filesystem evidence eligibility."""

from pathlib import Path

from ..repository_git import run_git


def committed_files(basis: dict) -> frozenset[str]:
    """Select regular files at the entry commit, excluding gitlinks and symlinks.

    This is tree metadata, not a live boundary check or a source-content read.
    The caller reuses the result while checking many inventory paths or locators.
    """
    paths = basis.get("paths", ())
    options = ("--literal-pathspecs",) if paths else ()
    selected = ("--", *paths) if paths else ()
    tree = run_git(basis["repository"], Path(basis["repository_path"]),
                   *options, "ls-tree", "-rz", "--full-tree", basis["expected_commit"], *selected, code="source.unavailable")
    files = set()
    for entry in tree.split(b"\0"):
        if entry:
            metadata, path = entry.split(b"\t", 1)
            mode, kind, _ = metadata.split()
            if mode in {b"100644", b"100755"} and kind == b"blob":
                files.add(path.decode("utf-8", "surrogateescape"))
    return frozenset(files)
