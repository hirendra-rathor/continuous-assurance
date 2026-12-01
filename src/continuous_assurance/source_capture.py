"""Accumulate declared source bytes and locations through supplied readers.

Local area and tooling readers, committed corpus readers, and filesystem corpus
readers own path resolution. The accumulator merges roles and symlink captures
and aggregates independent read failures.
"""

from pathlib import PurePosixPath

from .diagnostics import diagnostic
from .repository_files import CaptureBudget, InputError
from .source_models import CapturedFile, FileSelection


class SourceCapture:
    def __init__(self, readers, *, budget=None):
        self.budget = budget or CaptureBudget()
        self.readers = readers
        self.captures = {}
        self.diagnostics = []
        self._reads = {}

    @property
    def files(self) -> tuple[CapturedFile, ...]:
        return tuple(
            CapturedFile(source, content, frozenset(roles))
            for source, (content, roles) in sorted(self.captures.items())
        )

    def capture(
        self, source: FileSelection, role: str, *, package: str | None = None
    ) -> FileSelection | None:
        repo = self.readers.get(source.repository)
        if repo is None:
            self.diagnostics.append(
                diagnostic(
                    "corpus.input-selection-invalid",
                    f"File {source.repository}:{source.path} has no usable selected repository.",
                )
            )
            return None
        try:
            if source not in self._reads:
                self._reads[source] = repo.read(source.path, budget=self.budget)
            path, content, links = self._reads[source]
            if package is not None and not PurePosixPath(path).is_relative_to(package):
                raise InputError(
                    "corpus.member-outside-package",
                    f"Member {source.path} resolves outside its Semantic Area package.",
                )
            resolved = FileSelection(source.repository, path)
            self.captures.setdefault(resolved, (content, set()))[1].add(role)
            for link, raw in links:
                self.captures.setdefault(
                    FileSelection(source.repository, link), (raw, set())
                )[1].add("symlink")
            return resolved
        except InputError as exc:
            location = {
                **source.binding(),
                "span": {
                    "start": {"line": 1, "column": 1},
                    "end": {"line": 1, "column": 1},
                },
            }
            self.diagnostics.append(diagnostic(exc.code, str(exc), location=location))
            return None
