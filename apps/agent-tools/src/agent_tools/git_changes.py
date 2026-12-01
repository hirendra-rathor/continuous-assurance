"""Compare committed endpoints and inspect history only for a named ambiguity.

The caller supplies repository identity, scope, and any managed-output exclusions.
These observations neither establish baseline trust nor perform source checks.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re

from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.repository_files import InputError, checked_path, same_path

from .errors import ToolError
from .files import _budget, page_entries
from .git_process import COMMIT, GitReader, Limits


URI = schema_id("git-changes", package="agent-tools")
KINDS = {"A": "added", "D": "deleted", "M": "modified", "R": "renamed", "T": "type-changed"}


def relative_path(value: str, *, scope=False) -> str:
    """Match the shared portable path contract without consulting current files."""
    if scope and value == ".":
        return value
    try:
        checked_path(value)
    except InputError as exc:
        raise ToolError("unsupported-git-path", str(exc)) from exc
    if ".git" in value.split("/"):
        raise ToolError("unsupported-git-path", f"Git metadata is not a source path: {value!r}")
    return value


def _path(raw: bytes, commit: str | None) -> str:
    try:
        return relative_path(raw.decode("utf-8"))
    except (UnicodeError, ToolError) as exc:
        name = repr(raw.decode("utf-8", errors="surrogateescape"))[:200]
        raise ToolError("unsupported-git-path", f"Committed name {name} at {commit} is not a portable source locator.") from exc


def _within(path: str, root: str) -> bool:
    return root == "." or path == root or path.startswith(root + "/")


@dataclass
class Comparison:
    git: GitReader
    repository: str
    root: str
    excludes: tuple[str, ...]
    baseline: str
    target: str

    @classmethod
    def bind(cls, *, repository_path: Path, repository: str, baseline: str, target: str,
             root: str = ".", excludes=(), limits: Limits | None = None):
        if not isinstance(repository, str) or not repository.strip():
            raise ToolError("invalid-git-binding", "Supply the repository identity verified by the caller")
        if not all(isinstance(c, str) and COMMIT.fullmatch(c) for c in (baseline, target)):
            raise ToolError("invalid-git-revision", "Supply full lowercase commit object IDs for B and T")
        root = relative_path(root, scope=True)
        excludes = tuple(sorted(set(relative_path(p) for p in excludes)))
        try:
            path = Path(repository_path).resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ToolError("invalid-git-binding", "Source repository directory is unavailable") from exc
        if not path.is_dir():
            raise ToolError("invalid-git-binding", "Source repository must be a directory")
        git = GitReader(path, limits or Limits())
        try:
            output, code = git.run("rev-parse", "--show-toplevel", allowed=(0, 128))
            if code == 128:
                raise ToolError("invalid-git-binding", f"Cannot read the Git worktree root: {git.last_error}")
            actual = output.decode("utf-8").rstrip("\n")
        except UnicodeError as exc:
            raise ToolError("invalid-git-binding", "Repository directory is not UTF-8") from exc
        if not same_path(Path(actual), path):
            raise ToolError("invalid-git-binding", "Supply the Git worktree root, not a nested source scope")
        # Object type checks reject tag, tree and blob IDs; peeling would silently
        # replace a caller's supposed full commit identity.
        checks = git.read("cat-file", "--batch-check", data=f"{baseline}\n{target}\n".encode()).splitlines()
        if len(checks) != 2 or any(len(line.split()) != 3 or line.split()[:2] != [c.encode(), b"commit"]
                                   for c, line in zip((baseline, target), checks, strict=True)):
            raise ToolError("git-revision-unavailable", f"B and T must identify locally available commit objects: {git.last_error}")
        graft_path = git.metadata_path("info/grafts")
        if graft_path.exists() and graft_path.stat().st_size:
            raise ToolError("unsupported-git-history", "Grafted history is unsupported; supply an ordinary local history")
        if baseline != target:
            if git.read("rev-parse", "--is-shallow-repository").strip() != b"false":
                raise ToolError("unsupported-git-history", "Shallow history cannot qualify B-to-T progression; prepare complete history externally")
            _, code = git.run("merge-base", "--is-ancestor", baseline, target, allowed=(0, 1))
            if code == 1:
                raise ToolError("git-not-ancestor", "B is not an ancestor of T; select a supported baseline and target")
        return cls(git, repository, root, excludes, baseline, target)

    def contains(self, path: str) -> bool:
        return _within(path, self.root) and not any(_within(path, p) for p in self.excludes)

    def context(self) -> dict:
        return {"schema": URI, "source": {"repository": self.repository,
                "repository_path": str(self.git.root), "root": self.root, "excludes": list(self.excludes)},
                "baseline": self.baseline, "target": self.target,
                "relationship": "same-commit" if self.baseline == self.target else "ancestor",
                "limits": asdict(self.git.limits)}

    def diff_args(self) -> tuple[str, ...]:
        return ("--raw", "-r", "-z", "--no-abbrev", "--no-ext-diff", "--no-textconv",
                "--ignore-submodules=none", "-M50%", f"-l{self.git.limits.rename_candidates}")

    def prepare_diff(self) -> None:
        # Git's rename similarity uses attributes even for --raw/--no-textconv.
        # An empty attribute tree makes that heuristic depend on blob contents.
        # info/attributes has no read-only bypass, so reject that local override.
        attributes = self.git.metadata_path("info/attributes")
        if attributes.exists() and attributes.stat().st_size:
            raise ToolError("unsupported-git-attributes", "Change analysis requires a repository without info/attributes overrides")
        empty = self.git.read("hash-object", "-t", "tree", "--stdin").decode("ascii").strip()
        if not COMMIT.fullmatch(empty):
            raise ToolError("invalid-git-output", "Git did not identify its empty attribute tree")
        # hash-object without -w writes no object. The reader also isolates the
        # index for Git releases that predate attribute-tree selection.
        self.git.attribute_source = (self.git.metadata_path("."), empty)

    def changes(self, data: bytes, before: str | None, after: str, *, selected_paths=()) -> list[dict]:
        """Decode NUL-delimited raw records; no line splitting of file names."""
        tokens = data.split(b"\0")
        if tokens.pop() != b"":
            raise ToolError("invalid-git-output", "Git returned an incomplete change record")
        entries, i = [], 0
        try:
            while i < len(tokens):
                old_mode, new_mode, old_oid, new_oid, status = tokens[i].decode("ascii").split()
                if (not re.fullmatch(r":[0-7]{6}", old_mode) or not re.fullmatch(r"[0-7]{6}", new_mode)
                        or not COMMIT.fullmatch(old_oid) or not COMMIT.fullmatch(new_oid)
                        or not re.fullmatch(r"[ADMT]|R(?:[0-9]{1,2}|0[0-9]{2}|100)", status)):
                    raise ValueError("unsupported raw change kind")
                name = tokens[i + 1]
                i += 2
                new_name = name
                if status.startswith("R"):
                    new_name = tokens[i]
                    i += 1
                old_name = None if status == "A" else name
                new_name = None if status == "D" else new_name
                # Unqualified names can be compared with the verified scope
                # before requiring every retained locator to be portable.
                if not any(p is not None and self.contains(p.decode("utf-8", errors="surrogateescape"))
                           for p in (old_name, new_name)):
                    continue
                if selected_paths and not any(p is not None and p.decode("utf-8", errors="surrogateescape") in selected_paths
                                              for p in (old_name, new_name)):
                    continue
                def locator(path, commit, mode, oid):
                    if path is None:
                        return None
                    path = _path(path, commit)
                    return {"path": path, "commit": commit, "mode": mode,
                            "object": oid, "in_scope": self.contains(path)}
                entry = {"kind": KINDS[status[0]],
                         "before": locator(old_name, before, old_mode[1:], old_oid),
                         "after": locator(new_name, after, new_mode, new_oid)}
                if status.startswith("R"):
                    entry["similarity"] = int(status[1:])
                entries.append(entry)
        except ToolError:
            raise
        except (ValueError, IndexError, UnicodeError) as exc:
            raise ToolError("invalid-git-output", "Git returned an unsupported raw change record") from exc
        return entries

    def warnings(self) -> list[dict]:
        return [{"code": "git-warning", "detail": value} for value in dict.fromkeys(self.git.warnings)]


def analyze(*, repository_path: Path, repository: str, baseline: str, target: str,
            root=".", excludes=(), view="files", paths=(), reason=None,
            limits: Limits | None = None, max_bytes=12000, limit=25, cursor=None) -> dict:
    """Return endpoint changes by default; history requires paths and a reason."""
    _budget(max_bytes)
    if view not in ("files", "history"):
        raise ToolError("invalid-git-view", "Choose files or history")
    paths = tuple(sorted(set(relative_path(p) for p in paths)))
    if view == "history" and (not paths or not isinstance(reason, str) or not reason.strip() or len(reason) > 1000):
        raise ToolError("history-purpose-required", "History requires selected paths and a specific ambiguity (1–1000 characters)")
    if view == "files" and (paths or reason is not None):
        raise ToolError("invalid-git-view", "Paths and ambiguity reasons apply only to the history view")
    comparison = Comparison.bind(repository_path=repository_path, repository=repository,
                                 baseline=baseline, target=target, root=root, excludes=excludes, limits=limits)
    if any(not comparison.contains(p) for p in paths):
        raise ToolError("outside-git-scope", "Every history path must be within the source scope and outside its exclusions")
    if paths:
        from .git_tree import metadata
        for commit in dict.fromkeys((baseline, target)):
            if any(item["state"] == "directory" for item in metadata(comparison.git, commit, paths).values()):
                raise ToolError("invalid-history-selection", "Select file paths; a history path is a directory at B or T")
    if baseline != target:
        comparison.prepare_diff()
    qualifications = []
    if view == "files":
        data = comparison.git.read("diff-tree", "--no-commit-id", *comparison.diff_args(), baseline, target)
        entries = comparison.changes(data, baseline, target) if data else []
        entries.sort(key=lambda e: ((e["before"] or e["after"])["path"], (e["after"] or e["before"])["path"]))
    else:
        entries, qualifications = _history(comparison, paths)
    if len(entries) > comparison.git.limits.max_records:
        entries = entries[:comparison.git.limits.max_records]
        qualifications.append({"code": "change-record-limit", "detail": "Additional change records were omitted; increase the bound or narrow scope"})
    qualifications.extend(comparison.warnings())
    context = {**comparison.context(), "view": view, "analysis_complete": not qualifications,
               "qualifications": qualifications}
    if view == "history":
        context["investigation"] = {"paths": list(paths), "reason": reason}
    return page_entries(entries, query=context, operation="git.changes", context=context,
                        max_bytes=max_bytes, limit=limit, cursor=cursor)


def _history(comparison: Comparison, paths: tuple[str, ...]) -> tuple[list[dict], list[dict]]:
    if comparison.baseline == comparison.target:
        return [], []
    git = comparison.git
    # No first-parent or path simplification: either would lose merged history.
    lines = git.read("rev-list", "--topo-order", "--parents", f"--max-count={git.limits.max_history + 1}",
                     f"{comparison.baseline}..{comparison.target}").splitlines()
    qualifications = []
    if len(lines) > git.limits.max_history:
        qualifications.append({"code": "history-commit-limit", "detail": "Older reachable commits were omitted; this is not complete history"})
    pairs = []
    for line in lines[:git.limits.max_history]:
        commit, *parents = line.decode("ascii").split()
        for parent in parents or [None]:
            pairs.append((commit, parent, parents))
    request = "".join(f"{commit}{' ' + parent if parent else ''}\n" for commit, parent, _ in pairs)
    data = git.read("diff-tree", "--stdin", "--always", "--root", *comparison.diff_args(), data=request.encode())
    # --always emits a commit header even for an empty parent comparison.
    tokens = data.split(b"\0")
    if tokens.pop() != b"":
        raise ToolError("invalid-git-output", "Incomplete history comparison")
    chunks = []
    # Consume raw record widths; a path can itself be a full commit hash.
    index = 0
    for commit, parent, parents in pairs:
        if index >= len(tokens) or tokens[index] != commit.encode():
            raise ToolError("invalid-git-output", "History headers do not match the requested parent comparisons")
        index += 1
        start = index
        while index < len(tokens) and tokens[index].startswith(b":"):
            fields = tokens[index].split()
            if len(fields) != 5:
                raise ToolError("invalid-git-output", "Malformed history change header")
            index += 3 if fields[-1].startswith(b"R") else 2
        changes = comparison.changes(b"\0".join(tokens[start:index]) + b"\0", parent, commit,
                                     selected_paths=paths) if index > start else []
        for change in changes:
            chunks.append({"commit": commit, "parent": parent, "parents": parents, **change})
    if index != len(tokens):
        raise ToolError("invalid-git-output", "Unconsumed history data")
    return chunks, qualifications
