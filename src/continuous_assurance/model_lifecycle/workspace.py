"""Bind one lifecycle workspace without persisting host-specific paths."""

from dataclasses import dataclass
from pathlib import Path

from ..corpus_sources import FilesystemRepositorySelection, SourceSelection
from ..model_workspace.checkout import observe_checkout
from ..model_workspace.paths import resolve_roots
from ..model_workspace.metadata import load_lifecycle_metadata, check_source_identity
from ..model_workspace.registry import Selection
from ..model_workspace.scope import directory_root
from ..file_boundary import bounded
from ..model_workspace.source_revision import _git, bind_source_revision, canonical_repository_url
from ..file_boundary import descend, open_directory, owned
from ..repository_files import InputError, LocalFiles, scan_directory
from ..repository_sources.modelers import resolve_modeler
from ..source_models import FileSelection
from ..source_layouts import load_layout
from ..source_layouts.selection import layout_path
from ..source_layouts.tree import ignored_basename
STAGING_PREFIX = ".#model-lifecycle-"
# Compact's workflow table defines the group order and Semantic Area membership.
GROUP_AREAS = {"state-and-subsystem": ("state-management", "subsystem-design", "subsystem-interfaces"),
               "architecture": ("architecture",), "domain": ("domain",), "verification": ("verification",)}
GROUPS = tuple(GROUP_AREAS)
AREA_GROUPS = {area: group for group, areas in GROUP_AREAS.items() for area in areas}
UNFINISHED_OUTCOMES = frozenset({"in-progress", "failed"})
PHASES = (*GROUPS, "reconciliation", "review")
RECORDS = tuple(f"construction/{group}/handoff.md" for group in GROUPS) + (
    "reconciliation.md", "review.md", "maintenance.md")


def model_ignored_basenames(workspace):
    layout = load_layout(workspace.tooling, layout_path(workspace.tooling, "corpus-layout"))
    return layout["tree"].get("ignore_basenames", [])


def model_markdown_paths(workspace):
    """Find model documents while pruning ignored names before inspecting links."""
    patterns = model_ignored_basenames(workspace)
    pending = [Path("model")]
    with owned(open_directory(workspace.root)) as root:
        while pending:
            relative = pending.pop()
            with owned(descend(root, relative.parts)) as parent, scan_directory(parent) as entries:
                for entry in sorted(entries, key=lambda child: child.name):
                    if ignored_basename(entry.name, patterns):
                        continue
                    member = relative / entry.name
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(member)
                    elif member.suffix == ".md":
                        yield workspace.root / member


@dataclass(frozen=True)
class LifecycleWorkspace:
    source: Path
    root: Path
    context: dict
    modeler: object
    tooling: Path
    require_modeler_revision: bool = True
    selected: Selection | None = None

    @classmethod
    def load(cls, source, *, tooling, modeler_root=None, check_scope=True, require_modeler_revision=True, model_directory=None, selection=None):
        source, _, selection, root = resolve_roots(Path(source), ".", model_directory=model_directory, selection=selection)
        reader = LocalFiles("repo:workspace", root)
        context = load_lifecycle_metadata(reader, tooling)
        if selection.clone_id and not bounded():
            check_source_identity(source, context)
        package = resolve_modeler(modeler_root or Path(tooling) / "modelers" / context["modeler"]["id"],
                                  tooling_root=Path(tooling), reference=context["modeler"],
                                  require_revision=require_modeler_revision)
        # Authoring needs the source scope on disk. A historical graph can outlive it.
        if check_scope:
            resolve_roots(source, directory_root(context["source_binding"]["scope"]), selection=selection)
        return cls(source, root, context, package, Path(tooling), require_modeler_revision, selection)

    @property
    def binding(self):
        return self.context["source_binding"]

    @property
    def selection(self):
        identity = self.binding["repository"]
        return SourceSelection((FilesystemRepositorySelection(identity, self.root),),
            systems=(FileSelection(identity, "model/corpus-context.yaml"),), modeler_root=self.modeler.root,
            require_modeler_revision=self.require_modeler_revision)

    def observe(self, *, target=None, checkout=None, check_branch=True):
        """Verify the selected clean commit and storage. Detached HEAD identifies a commit too."""
        commit = target or self.binding.get("target_commit")
        if commit is None:
            raise InputError("lifecycle.source-unverified", "This model has no verified Git commit for maintenance.")
        checkout = checkout if checkout is not None else observe_checkout(self.source)
        if checkout["kind"] != "git" or not checkout.get("commit"):
            raise InputError("lifecycle.source-unverified", "Select a Git worktree with a committed target.")
        branch = checkout["branch"]
        if check_branch and self.binding.get("branch") != branch:
            raise InputError("lifecycle.branch-mismatch", "The checkout is on a different branch from the recorded source.")
        declared = next(item for item in self.context["repository"] if item["id"] == self.binding["repository"])
        if declared.get("url"):
            remotes = _git(self.source, "remote", "-v").decode().splitlines()
            actual = {url for line in remotes if len(line.split()) >= 2
                      if (url := canonical_repository_url(line.split()[1])) is not None}
            expected = canonical_repository_url(declared["url"])
            if actual and expected is not None and expected not in actual:
                raise InputError("lifecycle.repository-mismatch", "Available remote identity disagrees with model/source.yaml.")
        guard = bind_source_revision(self.source, self.root, {"repository": self.binding["repository"], "commit": commit}, verify_fidelity=True, checkout=checkout)
        return {"outcome": "pass", "repository": self.binding["repository"], "branch": branch,
                "expected_commit": commit, "observed_commit": guard.commit, "clean": True,
                "binding_matches": True, "model_storage": guard.model_storage}, guard
