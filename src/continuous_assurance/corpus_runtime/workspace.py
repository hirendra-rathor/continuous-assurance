"""Open one selected model against its calling worktree.

The binding and model identity stay fixed for a process. Filesystem capture owns
file containment and reads current bytes; this adapter never prepares or edits a
workspace and does not require a Git repository.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes
from continuous_assurance.corpus_snapshots.models import SnapshotQualificationError, freeze
from continuous_assurance.corpus_sources import FilesystemRepositorySelection, SourceSelection
from continuous_assurance.model_workspace.paths import resolve_roots, workspace_paths
from continuous_assurance.model_workspace.metadata import load_lifecycle_metadata, check_source_identity
from continuous_assurance.model_workspace.registry import Selection
from continuous_assurance.file_boundary import bounded
from continuous_assurance.repository_files import InputError, LocalFiles, software_release, same_path
from continuous_assurance.repository_sources.modelers import resolve_modeler
from continuous_assurance.source_models import FileSelection
from continuous_assurance.source_layouts.versions import LIFECYCLE_LAYOUTS
from .access import SnapshotAccess


CAPTURE_ID = "repo:workspace"  # Only used to diagnose context reads before its identity is known.
CONTEXT_PATH = "model/corpus-context.yaml"
WORKSPACE_KEY = ()


@contextmanager
def _selection_diagnostics():
    """Normalize selection faults while preserving existing input diagnostics."""
    try:
        yield
    except (InputError, SnapshotQualificationError):
        raise
    except OSError as exc:
        raise InputError("corpus.source-unavailable", str(exc)) from exc
    except (ValueError, YamlLoadError) as exc:
        raise InputError("corpus.input-selection-invalid", str(exc)) from exc


def _context(reader):
    _, raw, _ = reader.read(CONTEXT_PATH)
    context = load_yaml_bytes(raw)
    if not isinstance(context, dict) or context.get("layout_version") not in LIFECYCLE_LAYOUTS:
        raise ValueError("Workspace selection requires a supported layout in model/corpus-context.yaml.")
    return raw, context


def _system_repositories(context):
    declarations = context.get("modeled_system")
    system = context.get("system")
    if not isinstance(declarations, list) or not isinstance(system, str) or not system:
        return ()
    selected = [item for item in declarations if isinstance(item, dict) and item.get("id") == system]
    if len(selected) != 1:
        return ()
    repositories = selected[0].get("repositories")
    if not isinstance(repositories, list) or not all(isinstance(item, str) for item in repositories):
        return ()
    return tuple(sorted(repositories))


def validation_binding(source_root, *, model_directory=None):
    """Read only the identity needed to start validation of the current files.

    Reader admission and full metadata checks would hide conformance findings
    when, for example, an author is correcting an invalid source reference.
    The validator owns those diagnostics once the repository can be identified.
    """
    from ..contract_validation.corpus.context import metadata_members

    worktree, _, selection, root = resolve_roots(Path(source_root), ".", model_directory=model_directory)
    workspace_paths(root)
    reader = LocalFiles(CAPTURE_ID, root)
    _, context = _context(reader)
    member = metadata_members(FileSelection(CAPTURE_ID, CONTEXT_PATH), context)["source"]
    _, raw, _ = reader.read(member.path)
    source = load_yaml_bytes(raw)
    binding = source.get("binding") if isinstance(source, dict) else None
    repository = binding.get("repository") if isinstance(binding, dict) else None
    if not isinstance(repository, str) or not repository.strip():
        raise ValueError(f"{member.path} must identify the bound source repository.")
    declarations = source.get("repository")
    if selection.clone_id and isinstance(declarations, list):
        bound = [item for item in declarations if isinstance(item, dict) and item.get("id") == repository]
        if len(bound) == 1:
            check_source_identity(worktree, {"source_binding": binding, "repository": bound})
    return root, repository


@dataclass(frozen=True)
class WorkspaceSelection:
    source_root: Path
    model_root: Path
    corpus_id: str
    system_id: str
    modeler_root: Path
    modeler_id: str
    modeler_revision: int
    repository_ids: tuple[str, ...]
    tooling_root: Path
    bound_repository: str
    require_modeler_revision: bool = True
    # Keep the supplied revision fixed across Reload even when it differs from provenance.
    supplied_modeler_revision: int | None = None
    selection: Selection | None = None
    directory_identities: tuple = ()

    @classmethod
    def load(cls, source_root, *, tooling_root, modeler_root=None, require_modeler_revision=True, model_directory=None, selection=None):
        source, _, selection, root = resolve_roots(Path(source_root), ".", model_directory=model_directory, selection=selection)
        workspace_paths(root)
        _, context = _context(LocalFiles(CAPTURE_ID, root))
        context = load_lifecycle_metadata(LocalFiles(CAPTURE_ID, root), tooling_root)
        if selection.clone_id and not bounded():
            check_source_identity(source, context)
        bound_repository = context["source_binding"]["repository"]
        reference = context.get("modeler")
        if (not isinstance(reference, dict) or reference.get("id") not in {"compact", "detailed"}
                or not isinstance(reference.get("revision"), int)):
            raise ValueError("The model context must identify its compact or detailed modeler and revision.")
        package = resolve_modeler(modeler_root or Path(tooling_root) / "modelers" / reference["id"],
                                  tooling_root=tooling_root, reference=reference,
                                  require_revision=require_modeler_revision)
        if not all(isinstance(context.get(key), str) and context[key] for key in ("corpus", "system")):
            raise ValueError("The model context must identify its corpus and modeled system.")
        repositories = _system_repositories(context)
        return cls(source, root, context["corpus"], context["system"], package.root,
                   reference["id"], reference["revision"], repositories, Path(tooling_root).resolve(),
                   bound_repository, require_modeler_revision, package.revision,
                   selection, tuple((s.st_dev, s.st_ino) for s in (source.stat(), root.stat())))

    @property
    def capture_id(self):
        return self.bound_repository

    @property
    def owner(self):
        return self

    @property
    def revision(self):
        # Current files have no authoritative corpus commit.
        return None

    @property
    def context(self):
        return {"source_root": str(self.source_root), "model_root": str(self.model_root),
                "corpus_id": self.corpus_id, "system_id": self.system_id,
                "modeler": {"id": self.modeler_id, "revision": self.modeler_revision}}

    def key(self, requested):
        if requested:
            raise ValueError("This process reads one workspace; repository and publication selectors are unsupported.")
        return WORKSPACE_KEY

    def declares(self, key):
        return key == WORKSPACE_KEY

    def refresh(self):
        if self.model_root.resolve(strict=False) != self.model_root:
            raise InputError("corpus.input-selection-invalid",
                             "The selected model path changed. Reopen the workspace after using "
                             "'ca associate-model' to select the intended directory.")
        with _selection_diagnostics():
            current = self.load(self.source_root, tooling_root=self.tooling_root, modeler_root=self.modeler_root,
                                require_modeler_revision=self.require_modeler_revision,
                                selection=self.selection)
        if current != self:
            raise InputError("corpus.input-selection-invalid",
                             "A selected directory, model identity, or modeler changed. Reopen the workspace to select it.")
        return current

    def capture(self, key, **options):
        self.key(key)
        self.refresh()
        # Supplemental explanations are bounded by the same payload root.
        # Workflow records are provenance, not corpus reading content.
        reader = LocalFiles(self.capture_id, self.model_root)
        supporting = []
        pending = ["."]
        while pending:
            directory = pending.pop()
            for name in reader.directory_entries(directory):
                if same_path(reader.root / directory / name, reader.root / directory / ".git") or name.startswith((".#", "._")):
                    continue
                path = name if directory == "." else f"{directory}/{name}"
                if directory == "." and any(same_path(reader.root / name, reader.root / excluded)
                    for excluded in ("model", "construction", "review", "validation",
                                     "reconciliation.md", "review.md", "maintenance.md")):
                    continue
                _, kind, linked = reader.entry_info(path)
                if kind == "directory" and not linked:
                    pending.append(path)
                elif kind == "file" and Path(name).suffix in {".md", ".mmd", ".txt"}:
                    supporting.append(FileSelection(self.capture_id, path))
        return SourceSelection(
            repositories=(FilesystemRepositorySelection(self.capture_id, self.model_root),),
            systems=(FileSelection(self.capture_id, CONTEXT_PATH),),
            modeler_root=self.modeler_root, supporting=tuple(sorted(supporting, key=lambda item: item.path)),
            require_modeler_revision=self.require_modeler_revision,
        )

    def verify(self, selection, result):
        inputs = result.validation_result["inputs"]
        if ({"id": self.capture_id, "source": "local-files"} not in inputs["repositories"]
                or {"repository": self.capture_id, "path": CONTEXT_PATH} not in inputs["systems"]):
            raise ValueError("The build does not identify the selected local model capture.")

    def bind(self, snapshot, graph, key):
        self.key(key)
        if graph.snapshot_id != snapshot.id:
            raise ValueError("Query access must identify the same captured model.")
        return SnapshotAccess(graph, freeze(self.context), None, software_release())
