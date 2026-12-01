"""Verify current compact evidence; a baseline is never a serving fallback.

Schema checks precede association checks. Readers retain this evidence in their
snapshot so a failed replacement cannot mutate the previously admitted result.
"""
from hashlib import sha256

from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import load_yaml_bytes, YamlLoadError
from ..contract_validation.schemas import validate_payload
from ..repository_files import InputError, LocalFiles
from .workspace import GROUPS
from .local_validation import qualification_record, require_local_validation
from .receipts import matches_recorded_selection, candidate_receipt, records_receipt, resources_receipt


def read_record(workspace, name, schema):
    _, raw, links = LocalFiles(workspace.binding["repository"], workspace.root).read(name)
    if links:
        raise InputError("lifecycle.invalid-record", "Authority records must be regular files.")
    try:
        value = load_yaml_bytes(raw)
    except (YamlLoadError, ValueError, TypeError) as exc:
        raise InputError("lifecycle.invalid-record", f"Cannot read {name}: {exc}") from exc
    errors = validate_payload(workspace.tooling, schema, value)
    if errors:
        raise InputError("lifecycle.invalid-record", f"Invalid {name}: {errors}")
    return value, raw


def passing(checks, *, categories=("source", "model", "records")):
    return set(checks) == {"source", "model", "records"} and all(
        c["outcome"] == "pass" and c["coverage"] == "complete" and not c["skipped"]
        and not any(d.get("severity", "error") == "error" for d in c["diagnostics"])
        for c in (checks[name] for name in categories))


def verify_recorded(workspace, loaded, *, require_local=True):
    """Verify the unchanged candidate and its historical evidence, independently of applicability.

    Current resources and source Git state are checked by verify_current. This
    split lets Design Explorer inspect a preserved model without claiming a fresh pass.
    """
    state, state_raw = read_record(workspace, "state.yaml", "model-lifecycle-state")
    validation, validation_raw = read_record(workspace, "validation.yaml", "model-lifecycle-validation")
    attempt = state.get("attempt", {})
    receipt = attempt.get("completion", {})
    qualification = validation.get("current_qualification")
    if (attempt.get("outcome") != "complete" or not qualification or not receipt
            or sha256(validation_raw).hexdigest() != receipt["validation_digest"]
            or not passing(receipt["checks"]) or receipt["checks"] != validation["checks"]):
        raise InputError("lifecycle.not-qualified", "The current attempt lacks complete passing qualification; finish or repair it before loading.")
    basis = {"candidate": candidate_receipt(workspace), "resources": resources_receipt(workspace, loaded),
             "records": records_receipt(workspace)}
    recorded_basis = qualification["basis"]
    if not matches_recorded_selection(recorded_basis["resources"], workspace.context):
        raise InputError("lifecycle.invalid-record", "The qualification resource selection disagrees with the captured model contracts.")
    target = workspace.binding.get("target_commit")
    revision = {"repository": workspace.binding["repository"], "commit": target}
    if (validation["attempt"] != attempt["id"] or qualification["attempt"] != attempt["id"]
            or any(item != recorded_basis for item in (validation["basis"], receipt["basis"], attempt.get("checkpoint")))
            or any(basis[key] != recorded_basis[key] for key in ("candidate", "records"))
            or qualification["source_revision"] != revision or attempt.get("target_commit") != target
            or qualification["corpus"] != workspace.context["corpus"]
            or qualification["scope"] != sorted(p["id"] for p in workspace.context.get("perspective", []))
            or attempt["scope"] != workspace.binding["scope"]
            or validation["software_release"] != qualification["software_release"]):
        raise InputError("lifecycle.qualification-stale", "Current candidate, source, scope, or governing resources differ from their qualification. Revalidate or explicitly update the model.")
    if ("completion" in receipt) != ("completion" in qualification):
        raise InputError("lifecycle.qualification-stale", "The validation and phase receipt disagree about the closing observation.")
    boundaries = ("entry",) if attempt.get("operation") in GROUPS and "completion" not in receipt else ("entry", "completion")
    for boundary in boundaries:
        observation = receipt.get(boundary, {})
        if (qualification.get(boundary) != observation or observation["outcome"] != "pass"
                or observation.get("observed_commit") != target or observation.get("expected_commit") != target
                or observation["repository"] != revision["repository"]
                or observation.get("model_storage") != qualification["model_storage"]):
            raise InputError("lifecycle.qualification-stale", "Qualification requires agreeing entry and completion observations.")
    if attempt["entry"] != receipt["entry"]:
        raise InputError("lifecycle.qualification-stale", "The current attempt and qualification have different entry observations.")
    owner = state.get("last_success") if attempt["operation"] == "maintenance" else state["phases"].get(attempt["operation"])
    if (not owner or owner["decision"]["outcome"] != "complete" or owner["decision"]["self_review"] != "pass"
            or owner["scope"] != attempt["scope"] or owner["receipt"]["validation_digest"] != receipt["validation_digest"]
            or owner["receipt"]["checks"] != receipt["checks"]
            or owner["decision"]["producer"] != attempt["producer"] or owner["decision"]["method"] != attempt["method"]):
        raise InputError("lifecycle.not-qualified", "The completed attempt does not agree with its owning semantic decision.")
    if require_local:
        require_local_validation(workspace, "qualification", qualification_record(state, validation_raw))
    return qualification, validation, (state_raw, validation_raw), basis


def verify_current(workspace, loaded):
    qualification, validation, original, basis = verify_recorded(workspace, loaded)
    guard = verify_applicability(workspace, qualification, basis)
    return qualification, validation, guard, original


def verify_applicability(workspace, qualification, basis):
    """Check whether historical passing evidence applies to current resources and Git."""
    # The recorded qualification binds the source commit. A branch switch at
    # that commit leaves its source and storage checks applicable. Observe the
    # source first: waivable resource drift must not hide an unverifiable or
    # mismatched repository, which stale browsing still rejects.
    observation, guard = workspace.observe(check_branch=False)
    storage = qualification["model_storage"]
    if any(observation["model_storage"].get(k) != storage.get(k) for k in ("kind", "path")):
        raise InputError("lifecycle.qualification-stale", "Model storage changed after qualification.")
    if basis["resources"] != qualification["basis"]["resources"]:
        raise InputError("lifecycle.qualification-stale", "Governing resources differ from their qualification. Revalidate or explicitly update the model.")
    return guard


def verify_unchanged(workspace, loaded, original, basis):
    current = tuple(read_record(workspace, name, schema)[1] for name, schema in (
        ("state.yaml", "model-lifecycle-state"), ("validation.yaml", "model-lifecycle-validation")))
    if (current != original or candidate_receipt(workspace) != basis["candidate"]
            or resources_receipt(workspace, loaded) != basis["resources"]
            or records_receipt(workspace) != basis["records"]):
        raise InputError("lifecycle.read-drift", "Candidate or qualification changed while loading; retry with stable files.")


def exchange(validation, preparation):
    """Project compact checked evidence into the existing read-only validation API.

    The exchange carries diagnostics and current scope. It does not invent old
    success lists or claim that this reader executed the producer's policies.
    """
    q = validation["current_qualification"]
    loaded = preparation.prepared.loaded
    return {"schema": schema_id("validation-result"),
            "inputs": loaded.inputs, "scope": {"files": [s.binding() for s in loaded.corpus_files], "perspectives": q["scope"]},
            "outcome": "pass", "coverage": "complete", "phases": ["source", "compilation", "graph"],
            "source_revision": q["source_revision"], "model_storage": q["model_storage"],
            "diagnostics": [{"code": d["code"], "message": d["detail"], "severity": d.get("severity", "error"), "owner": "corpus"}
                for check in validation["checks"].values() for d in check["diagnostics"]],
            "execution": {"software_release": q["software_release"], "basis": "compact-model-lifecycle"}, "perspectives": []}
