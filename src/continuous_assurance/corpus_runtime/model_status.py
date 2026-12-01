"""Explain a fixed model capture against an explicitly dated, live checkout observation."""

from datetime import datetime, timezone
import re

from continuous_assurance.yaml_loader import load_yaml_bytes
from ..model_lifecycle.authority import read_record
from ..model_lifecycle.progress import progress
from ..model_lifecycle.workspace import LifecycleWorkspace
from ..model_workspace.checkout import observe_checkout, git
from ..repository_git import revision_distance
from ..repository_files import InputError, LocalFiles, ToolingConfigurationError


def recorded_status(workspace, qualification):
    """Capture progress with the graph. Future status calls reread only local Git facts."""
    basis = None
    analyzed_commit = None
    state = {"state": "unknown", "completed_groups": [], "remaining_groups": [], "handoffs": [], "reconciled_groups": []}
    if workspace.bound_repository is not None:
        model = LifecycleWorkspace.load(workspace.source_root, tooling=workspace.tooling_root, modeler_root=workspace.modeler_root,
                                        check_scope=False, selection=workspace.selection)
        binding = model.binding
        basis = binding.get("construction_source")
        commit = binding.get("target_commit")
        if commit and (not basis or basis.get("commit") != commit or basis.get("branch") != binding.get("branch")):
            basis = {"kind": "git", "commit": commit, "branch": binding.get("branch")}
            if qualification:
                basis["dirty"] = False
        if not (basis and basis.get("dirty")):
            analyzed_commit = commit
        try:
            retained, _ = read_record(model, "state.yaml", "model-lifecycle-state")
            state = progress(retained)
        except InputError as exc:
            if not (model.root / "state.yaml").exists():
                state["next_action"] = "No workflow state was recorded. Completion and maintenance eligibility cannot be established."
            else:
                state["next_action"] = str(exc)
    else:
        health = qualification and qualification["validation"]
        if health:
            revision = health.get("source_revision")
        else:
            reader = LocalFiles("repo:workspace", workspace.model_root)
            _, raw, _ = reader.read("model/corpus-context.yaml")
            revision = load_yaml_bytes(raw).get("source_revision")
        if isinstance(revision, dict) and re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", str(revision.get("commit"))):
            analyzed_commit = revision["commit"]
            basis = {"kind": "git", "commit": analyzed_commit}
    return state, basis, analyzed_commit


def compare_checkout(source, basis, *, baseline=None):
    observed_at = datetime.now(timezone.utc).isoformat()
    current = {"kind": "unknown"}
    relation = "unknown"
    messages = []
    counts = {}
    try:
        current = observe_checkout(source)
        if basis and basis.get("kind") == "non-git":
            messages.append("The model was built from a directory outside Git. Its files may differ from the files on disk.")
        elif basis and basis.get("dirty"):
            messages.append("The model includes uncommitted working files accepted by the user. Git history cannot reproduce them.")
        if basis and basis.get("kind") == "git" and not basis.get("commit"):
            messages.append("The Git repository had no commit when the model was built.")
        if current["kind"] == "non-git":
            messages.append("The current source directory is outside Git.")
        if basis and current.get("commit") and basis.get("commit"):
            previous, head = basis["commit"], current["commit"]
            if "branch" in basis and basis["branch"] != current.get("branch"):
                was = f"branch {basis['branch']}" if basis["branch"] else "a detached HEAD"
                now = f"branch {current['branch']}" if current["branch"] else "a detached HEAD"
                messages.append(f"The model was built on {was}. The checkout now uses {now}.")
            if previous == head:
                relation = "equal"
                messages.append("The checkout is at the recorded commit.")
            elif git(source, "rev-parse", "--is-shallow-repository").strip() == b"true":
                messages.append("The checkout is at a different commit. Its shallow history cannot establish the distance.")
            else:
                relation, ahead, behind = revision_distance(lambda *args: git(source, *args), previous, head)
                counts = {"ahead": ahead, "behind": behind}
                if ahead and behind:
                    messages.append(f"The histories have diverged. The checkout is {ahead} ahead and {behind} behind the modeled commit.")
                elif ahead:
                    messages.append(f"The checkout has {ahead} additional commit{'s' if ahead != 1 else ''} since the model was built.")
                else:
                    messages.append(f"The checkout is {behind} commit{'s' if behind != 1 else ''} behind the modeled source.")
    except (InputError, ToolingConfigurationError, OSError, ValueError):
        messages.append("Local Git history could not establish how the checkout relates to the model.")
    if current.get("dirty"):
        messages.append("The checkout has uncommitted changes. Details on disk may differ from the model.")
    if not messages:
        messages.append("The recorded source cannot be compared with the current working files.")
    if baseline and basis and basis.get("commit") == baseline and current.get("dirty") is False and relation in {"equal", "ahead"}:
        maintenance = "verify-baseline"
    else:
        maintenance = "unavailable"
    return {"observed_at": observed_at, "checkout": current, "relationship": relation, "message": " ".join(messages),
            "maintenance": maintenance, **counts}
