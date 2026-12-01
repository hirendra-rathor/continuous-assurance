"""Present one local checkout observation against the model's source binding."""

from datetime import datetime, timezone
import logging

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_runtime.model_status import compare_checkout
from continuous_assurance.model_workspace.checkout import git
from continuous_assurance.repository_files import InputError, LocalFiles, ToolingConfigurationError
from continuous_assurance.repository_git import checkout_status


LOGGER = logging.getLogger(__name__)


def _basis(workspace):
    """Read the current source declaration using the offline schema registry."""
    path = "model/source.yaml"
    reader = LocalFiles("repo:model-basis", workspace.model_root)
    try:
        _, content, links = reader.read(path)
        source = load_yaml_bytes(content)
        if links or validate_payload(workspace.tooling_root, "model-source", source):
            return None, f"{path} is not a valid model source declaration."
        binding = source["binding"]
        if binding["repository"] != workspace.bound_repository or not binding.get("target_commit"):
            return None, f"{path} has no recorded commit for the bound source repository."
    except (OSError, ValueError, YamlLoadError):
        return None, f"Design Explorer could not read the source binding in {path}."
    return {"kind": "git", "commit": binding["target_commit"], "branch": binding.get("branch")}, None


def observe_source(workspace):
    """Keep optional observation failures separate from model admission."""
    value = {"observed_at": datetime.now(timezone.utc).isoformat(), "state": "unknown",
             "working_tree": "unknown", "basis_records": []}
    try:
        basis, reason = _basis(workspace)
        if basis:
            value.update(basis_revision=basis["commit"], basis_records=["model/source.yaml"])
        observation = compare_checkout(workspace.source_root, basis)
        current = observation["checkout"]
        value.update(observed_at=observation["observed_at"], state=observation["relationship"])
        if current.get("commit"):
            value["head_revision"] = current["commit"]
        if current["kind"] == "git":
            value["branch"] = current.get("branch") or "detached HEAD"
            # The overview reports all working-tree changes, including model output.
            value["working_tree"] = "modified" if checkout_status(
                lambda *args: git(workspace.source_root, *args)) else "clean"
        if value["state"] == "equal":
            value.update(ahead=0, behind=0)
        elif "ahead" in observation:
            value.update(ahead=observation["ahead"], behind=observation["behind"])
        if reason or value["state"] == "unknown":
            value["reason"] = reason or observation["message"]
    except (InputError, ToolingConfigurationError, OSError, ValueError):
        value.update(state="unknown", working_tree="unknown",
                     reason="Local source history is unavailable for this observation.")
    except Exception:
        LOGGER.exception("Design Explorer source observation failed")
        value.update(state="unknown", working_tree="unknown",
                     reason="Design Explorer could not observe the model's source history.")
    return value
