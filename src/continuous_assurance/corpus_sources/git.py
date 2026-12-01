"""Read tracked corpus files from a clean checkout and check build boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
import posixpath

from ..repository_files import InputError, LocalFiles, checked_path, same_path
from ..repository_git import checkout_status, fidelity_problems, run_git, status_paths


class SourceChangedError(InputError):
    """A Git-backed operation cannot accept its captured source state."""

    def __init__(self, message):
        super().__init__("corpus.source-changed", message)


def _run_git(identity: str, root: Path, *args: str,
             code: str = "corpus.source-unavailable", input: bytes | None = None) -> bytes:
    return run_git(identity, root, *args, code=code, input=input)


@dataclass(frozen=True)
class CheckoutGuard:
    identity: str
    root: Path
    revision: str

    def _run(self, *args, **kwargs):
        return _run_git(self.identity, self.root, *args, **kwargs)

    def check_clean(self):
        for problem in fidelity_problems(self._run):
            raise SourceChangedError(f"Corpus checkout {self.identity} {problem.message}")
        status = checkout_status(self._run)
        if status:
            raise SourceChangedError(
                f"Corpus checkout {self.identity} has staged, unstaged, deleted, "
                "conflicted, or untracked files. Commit or remove those changes "
                f"and retry the operation. Changed paths: {status_paths(status)}."
            )

    def check_revision(self):
        current = self._run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        if current != self.revision:
            raise SourceChangedError(
                f"Corpus checkout {self.identity} changed commit during the operation. "
                "Select the intended commit and retry the operation with a stable checkout."
            )

    def verify_unchanged(self):
        """Check once at completion; restored transient changes are not detected."""
        try:
            self.check_clean()
            self.check_revision()
        except SourceChangedError:
            raise
        except InputError as exc:
            raise SourceChangedError(f"Cannot verify corpus checkout {self.identity}: {exc}") from exc


class GitCheckout(LocalFiles):
    def __init__(self, identity: str, root: Path, revision: str, *, budget=None):
        super().__init__(identity, root, budget=budget)
        if not self.root.is_dir():
            raise InputError(
                "corpus.repository-unavailable", f"Local repository {identity} is unavailable."
            )
        actual = _run_git(
            identity, self.root,
            "rev-parse", "--show-toplevel", code="corpus.repository-unavailable"
        ).decode().strip()
        if not same_path(Path(actual), self.root):
            raise InputError(
                "corpus.repository-unavailable",
                f"The location {self.root} for {identity} must be its Git worktree root {actual}.",
            )
        self.root = Path(actual).resolve()
        head = _run_git(
            identity, self.root,
            "rev-parse", "--verify", "HEAD^{commit}", code="corpus.revision-unavailable"
        ).decode().strip()
        selected = head if revision == "HEAD" else _run_git(
            identity, self.root,
            "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}",
            code="corpus.revision-unavailable",
        ).decode().strip()
        if selected != head:
            raise InputError(
                "corpus.revision-unavailable",
                f"Selected revision for {identity} must match its checked-out HEAD; "
                "historical loading from another commit is not supported.",
            )
        self.revision = head
        self.guard = CheckoutGuard(identity, self.root, head)
        self.guard.check_clean()
        self.entries: dict[str, tuple[str, str]] = {}
        self._children = {".": set()}
        for entry in self.guard._run("ls-tree", "-rz", "--full-tree", head).split(b"\0"):
            if not entry:
                continue
            self.budget.discover()
            metadata, raw_path = entry.split(b"\t", 1)
            mode, _, oid = metadata.decode("ascii").split()
            name = raw_path.decode("utf-8", errors="surrogateescape")
            self.entries[name] = (mode, oid)
            member = PurePosixPath(name)
            for parent in member.parents:
                name = str(parent)
                if name not in self._children:
                    self.budget.discover()
                    self._children[name] = set()
                self._children[name].add(member.relative_to(parent).parts[0])

    def markdown_paths(self, roots):
        return tuple(sorted(
            path for path in self.entries if path.endswith(".md")
            and any(PurePosixPath(path).is_relative_to(root) for root in roots)
        )), ()

    @contextmanager
    def _acquire(self, path):
        """Keep Git-tracked names authoritative while reading through safe handles."""
        self._tracked_entry(path)  # Reject submodule and untracked selections before acquisition.
        with super()._acquire(path, check_spelling=False) as opened:
            _, resolved, links = opened
            for name in (resolved, *(name for name, _ in links)):
                for parent in (PurePosixPath(name), *PurePosixPath(name).parents):
                    if self.entries.get(str(parent), (None,))[0] == "160000":
                        raise InputError(
                            "corpus.input-path-invalid",
                            f"Select submodule {self.identity}:{parent} as a separate local repository.",
                        )
                if name not in self.entries and name not in self._children:
                    raise InputError(
                        "corpus.source-unavailable",
                        f"Entry {name!r} is not tracked in the selected corpus checkout.",
                    )
            yield opened

    def _tracked_entry(self, path):
        """Resolve metadata in the fixed Git tree without acquiring working files."""
        path = checked_path(path) if path != "." else path
        seen = set()
        while True:
            parts = [] if path == "." else path.split("/")
            for index in range(1, len(parts) + 1):
                prefix = "/".join(parts[:index])
                mode, oid = self.entries.get(prefix, (None, None))
                if mode == "160000":
                    raise InputError("corpus.input-path-invalid",
                                     f"Select submodule {self.identity}:{prefix} as a separate local repository.")
                if mode != "120000":
                    continue
                if prefix in seen or len(seen) >= 40:
                    raise InputError("corpus.input-path-invalid", f"Symlink cycle at {prefix}.")
                seen.add(prefix)
                try:
                    link = self.guard._run("cat-file", "blob", oid).decode("utf-8")
                except UnicodeError as exc:
                    raise InputError("corpus.input-path-invalid", f"Symlink {prefix} has an invalid target.") from exc
                if link.startswith("/") or "\\" in link:
                    raise InputError("corpus.input-path-invalid", f"Symlink {prefix} leaves the selected resource root.")
                path = checked_path(posixpath.normpath(str(PurePosixPath(prefix).parent / link / PurePosixPath(*parts[index:]))))
                break
            else:
                if path not in self.entries and path not in self._children:
                    raise InputError("corpus.source-unavailable", f"Entry {path!r} is not tracked in the selected corpus checkout.")
                return path, bool(seen)

    def entry_info(self, path):
        resolved, linked = self._tracked_entry(path)
        if resolved in self._children:
            kind = "directory"
        else:
            kind = "file" if self.entries[resolved][0] in {"100644", "100755"} else "other"
        return resolved, kind, linked

    def directory_entries(self, path):
        resolved, kind, _ = self.entry_info(path)
        if kind != "directory":
            raise InputError("corpus.source-unavailable", f"Entry {path!r} is not a directory.")
        names = self._children[resolved]
        for _ in names:
            self.budget.discover()
        return sorted(names)
