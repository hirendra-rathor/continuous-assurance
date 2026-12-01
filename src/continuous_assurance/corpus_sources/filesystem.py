"""Discover and read current corpus files without Git or repository mutation.

The caller keeps inputs unchanged during acquisition. Discovery does not follow
directory symlinks or inspect Git ignore rules; file reads use shared containment
checks. Captured inputs are not rechecked against the evolving filesystem.
"""

from pathlib import Path, PurePosixPath
from contextlib import contextmanager

from ..diagnostics import diagnostic, ordered_diagnostics
from ..repository_files import InputError, LocalFiles, checked_path, scan_directory


class FilesystemSources(LocalFiles):
    def __init__(self, identity: str, root: Path, *, budget=None):
        super().__init__(identity, root, budget=budget)
        if not self.root.is_dir():
            raise InputError(
                "corpus.repository-unavailable",
                f"Corpus directory {identity} is unavailable.",
            )

    def markdown_paths(
        self, roots: tuple[PurePosixPath, ...]
    ) -> tuple[tuple[str, ...], tuple[dict, ...]]:
        """Aggregate discovery faults while retaining independently readable roots."""
        paths: set[str] = set()
        visited: set[PurePosixPath] = set()
        pending = list(roots)
        errors = []

        def reject(path, exc):
            errors.append(diagnostic(
                getattr(exc, "code", "corpus.source-unavailable"),
                f"Cannot discover corpus files at {self.identity}:{str(path)!r}: {exc}.",
            ))

        while pending:
            directory = pending.pop()
            if directory in visited:
                continue
            visited.add(directory)
            try:
                with self._scan(str(directory)) as entries:
                    for entry in entries:
                        if entry.name == ".git" or entry.name.startswith((".#", "._")):
                            continue
                        path = directory / entry.name
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                checked_path(str(path))
                                pending.append(path)
                            elif entry.name.endswith(".md"):
                                checked_path(str(path))
                                paths.add(str(path))
                        except (InputError, OSError) as exc:
                            reject(path, exc)
            except (InputError, OSError) as exc:
                reject(directory, exc)
        return tuple(sorted(paths)), tuple(ordered_diagnostics(errors))

    @contextmanager
    def _scan(self, directory):
        with self._acquire(directory) as (descriptor, _, _):
            # Populate the bounded spelling inventory once for all later reads.
            names = self._directory_names(descriptor)
            with scan_directory(descriptor) as entries:
                def bounded_entries():
                    for count, entry in enumerate(entries, 1):
                        if count > self.budget.limits.members:
                            raise InputError("corpus.input-limit-exceeded", "Directory grew beyond the supported member limit.")
                        if entry.name not in names:
                            self.budget.discover()
                            names.add(entry.name)
                        self.budget.discover()
                        yield entry
                yield bounded_entries()
