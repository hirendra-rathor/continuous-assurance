"""Resolve one supplied modeler with the caller's revision requirement.

Resolution is fail-fast: an unusable manifest or package boundary prevents area
capture. Area discovery and dependency diagnostics remain owned by areas.py.
"""

from dataclasses import dataclass
from pathlib import Path

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes
from ..contract_validation.schemas import validate_payload
from ..repository_files import InputError, LocalFiles
from ..source_models import CapturedFile, FileSelection


MODELER_REPOSITORY = "repo:modeler"


@dataclass(frozen=True)
class ResolvedModeler:
    id: str
    revision: int
    root: Path
    manifest: CapturedFile

    @property
    def reference(self) -> dict:
        return {"id": self.id, "revision": self.revision}

    @property
    def area_root(self) -> Path:
        return self.root / "semantic-areas"


def resolve_modeler(root: Path, *, tooling_root: Path, reference: dict | None = None,
                    require_revision: bool = True, budget=None) -> ResolvedModeler:
    """Read the supplied package, optionally requiring a corpus's recorded revision.

    The caller selects a package directory. This operation never scans siblings,
    downloads packages, selects a latest revision, or reads a legacy area set.
    Readers may relax revision equality; modeler identity still namespaces areas,
    and downstream compilation must check their recorded releases.
    """
    try:
        reader = LocalFiles(MODELER_REPOSITORY, root, budget=budget)
        path, content, links = reader.read("modeler.yaml")
        if links:
            raise InputError("corpus.modeler-invalid", "modeler.yaml must be a regular file, not a symlink.")
    except (InputError, OSError, RuntimeError) as exc:
        if getattr(exc, "code", None) in {"corpus.modeler-invalid", "corpus.input-limit-exceeded"}:
            raise
        if getattr(exc, "code", None) == "corpus.input-path-invalid":
            raise InputError("corpus.modeler-invalid", f"Invalid modeler manifest path: {exc}") from exc
        raise InputError("corpus.modeler-unavailable", f"Cannot load modeler package at {root}: {exc}") from exc
    try:
        manifest = load_yaml_bytes(content)
    except (YamlLoadError, ValueError, TypeError, RecursionError) as exc:
        raise InputError("corpus.modeler-invalid", f"Cannot decode modeler.yaml: {str(exc)[:512]}") from exc
    invalid = validate_payload(tooling_root, "modeler", manifest)
    if invalid:
        raise InputError("corpus.modeler-invalid", "Invalid modeler.yaml: " + "; ".join(d["message"] for d in invalid))
    selected = {key: manifest[key] for key in ("id", "revision")}
    if reference is not None and (selected["id"] != reference["id"]
                                  or require_revision and selected != reference):
        raise InputError("corpus.modeler-mismatch",
                         f"Corpus requires {reference['id']} revision {reference['revision']}; "
                         f"the supplied package is {selected['id']} revision {selected['revision']}.")
    try:
        _, kind, linked = reader.entry_info("semantic-areas")
        if kind != "directory" or linked:
            raise ValueError("semantic-areas must be a directory inside the package, not a symlink")
    except (InputError, OSError, ValueError) as exc:
        raise InputError("corpus.modeler-invalid", f"Invalid modeler area boundary: {exc}") from exc
    return ResolvedModeler(manifest["id"], manifest["revision"], reader.root,
                           CapturedFile(FileSelection(MODELER_REPOSITORY, path), content,
                                        frozenset({"modeler-manifest"})))
