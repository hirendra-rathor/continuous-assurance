"""Capture a standalone area's members independently of its tooling location.

External packages use the area-set root for logical identities, including a
declared sibling shared profile. Schemas and layouts still come from the tooling
root. LocalFiles supplies the same spelling and identity checks as other readers.
"""

from pathlib import Path

from ...repository_files import (
    AREA_REPOSITORY, TOOLING_REPOSITORY, InputError, LocalFiles,
    canonical_directory, path_within,
)
from ...source_models import CapturedFile, FileSelection


class PackageSources:
    def __init__(self, repository: Path, package: Path):
        tooling = canonical_directory(repository)
        self.package = canonical_directory(package)
        root = tooling if path_within(self.package, tooling) else self.package.parent
        identity = TOOLING_REPOSITORY if root == tooling else AREA_REPOSITORY
        self.files = LocalFiles(identity, root)
        self.path = self.package.relative_to(root).as_posix()

    def binding(self, member: str, *, shared=False) -> FileSelection:
        root = self.package.parent if shared else self.package
        return FileSelection(self.files.identity, (root / member).relative_to(self.files.root).as_posix())

    def capture(self, member: str, *, shared=False) -> CapturedFile:
        requested = self.binding(member, shared=shared)
        resolved, kind, links = self.files.entry_info(requested.path)
        path = self.files.root / resolved
        if kind != "file":
            raise InputError("corpus.member-unreadable", f"Member must be a regular file: {member}.")
        if shared:
            if links or path.parent != self.package.parent:
                raise InputError("corpus.member-outside-package",
                                 "The shared profile must be a direct file at the area-set root.")
        elif not path_within(path, self.package):
            raise InputError("corpus.member-outside-package", f"Member leaves the selected package: {member}.")
        resolved, content, _ = self.files.read(requested.path)
        return CapturedFile(FileSelection(self.files.identity, resolved), content)
