"""File identities and captured bytes shared by tooling and corpus readers."""

from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True, order=True)
class FileSelection:
    repository: str
    path: str

    def binding(self) -> dict[str, str]:
        return {"repository": self.repository, "path": self.path}

    def is_within_system(self, context: "FileSelection") -> bool:
        """Whether this file belongs to the root containing a selected context."""
        return self.repository == context.repository and PurePosixPath(self.path).is_relative_to(
            PurePosixPath(context.path).parent
        )


@dataclass(frozen=True)
class CapturedFile:
    source: FileSelection
    content: bytes
    roles: frozenset[str] = frozenset({"corpus"})
