"""Own in-place lifecycle transitions under the caller’s single-writer assumption.

Author decisions remain explicit inputs. Every content mutation follows durable
invalidation; final authority is published only after checks and a stable capture.
"""

from copy import deepcopy
from hashlib import sha256
import json
from uuid import uuid4

import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_compiler import compilation_selection
from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.corpus_snapshots import build_loaded_sources
from continuous_assurance.integrity_engine import integrity_selection
from continuous_assurance.model_lifecycle import LifecycleWorkspace, candidate_receipt, resources_receipt, records_receipt
from continuous_assurance.model_lifecycle.workspace import GROUPS, GROUP_AREAS, PHASES, STAGING_PREFIX, UNFINISHED_OUTCOMES
from continuous_assurance.model_lifecycle.receipts import resource_key
import os
from continuous_assurance.model_lifecycle.progress import construction_not_started, progress
from continuous_assurance.model_lifecycle.authority import passing
from continuous_assurance.model_lifecycle.local_validation import (
    locally_validated, model_check_record, prepare_validation, qualification_record, remember_validation,
)
from continuous_assurance.model_workspace.scope import extend, named_scope
from continuous_assurance.model_workspace.checkout import admit_source, change_reason, observe_checkout
from continuous_assurance.repository_files import InputError, software_release
from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import load_yaml_bytes, YamlLoadError
from ..construction.context import TOOLING
from ..errors import ToolError
from ..paths import physical_member, load_yaml, read_bytes, read_text, write_record
from . import inventory, records, review


def accepted_source_limitation(checks, entry):
    """Recognize the source limitation admitted for working-file modeling."""
    return (entry["outcome"] == "unavailable" and checks["source"]["outcome"] == "incomplete"
            and checks["source"]["skipped"] == ["committed-source"])


def validation_outcome(checks, entry):
    """Distinguish accepted working-file modeling from a failing authoring check."""
    if passing(checks):
        return "pass"
    if accepted_source_limitation(checks, entry) and passing(checks, categories=("model", "records")):
        return "pass-with-source-limitation"
    return "fail"


def record_for(operation):
    if operation in GROUPS:
        return f"construction/{operation}/handoff.md"
    if operation in {"reconciliation", "review", "maintenance"}:
        return operation + ".md"
    raise ToolError("lifecycle.invalid-operation", operation)


def check_schema(workspace, schema, value, *, definition=None):
    errors = validate_payload(workspace.tooling, schema, value, definition=definition)
    if errors:
        raise ToolError("lifecycle.invalid-record", str(errors))
    return value


def read_record(workspace, path, schema, *, missing=None):
    target = physical_member(workspace.root, path)
    try:
        value = load_yaml(target)
    except FileNotFoundError:
        if missing is None:
            raise
        return deepcopy(missing)
    return check_schema(workspace, schema, value)


def yaml_text(value):
    # Remove shared Python references so a tool never emits implicit YAML aliases.
    return yaml.safe_dump(json.loads(json.dumps(value)), sort_keys=False, allow_unicode=False)


class Lifecycle:
    def __init__(self, source, *, exclusive=False, tooling=TOOLING, modeler_root=None, model_directory=None):
        self.workspace = LifecycleWorkspace.load(source, tooling=tooling, modeler_root=modeler_root, model_directory=model_directory)
        self.root_identity = self.workspace.root.stat()
        self.source_identity = self.workspace.source.stat()
        self.exclusive = exclusive
        self.state = read_record(self.workspace, "state.yaml", "model-lifecycle-state", missing={
            "schema": schema_id("model-lifecycle-state"), "phases": {},
            "last_invocation": {"operation": "prepare", "outcome": "complete", "diagnostics": []}})

    def _write(self, path, value, schema=None):
        if not self.exclusive:
            raise ToolError("lifecycle.exclusive-access-required", "Declare the single-writer assumption with --exclusive before changing shared records.")
        self._check_roots()
        if schema:
            check_schema(self.workspace, schema, value)
        write_record(self.workspace.root, path, yaml_text(value), replace=True,
                     expected_root=self.root_identity, staging_prefix=STAGING_PREFIX)

    def preflight_semantic_write(self, attempt):
        current = self._owner(attempt)
        self._loaded()  # Recheck binding before creating a directory or replacing a record.
        return current

    def write_semantic_record(self, attempt, content):
        current = self.preflight_semantic_write(attempt)
        write_record(self.workspace.root, current["record"], content, replace=True,
                     expected_root=self.root_identity, staging_prefix=STAGING_PREFIX, create_parents=True)

    def _publish_state(self, candidate):
        """Install prepared state in memory only after its durable replacement succeeds."""
        self._write("state.yaml", candidate, "model-lifecycle-state")
        self.state = candidate

    def _refuse(self, operation, exc):
        detail = exc.detail if isinstance(exc, ToolError) else str(exc)
        if self.exclusive and getattr(exc, "code", "") != "lifecycle.dirty-consent-required":
            candidate = deepcopy(self.state)
            if (getattr(exc, "code", "") == "lifecycle.source-changed" and self.state.get("attempt")
                    and progress(self.state)["state"] != "complete"):
                candidate["source_change"] = detail
            candidate["last_invocation"] = {"operation": operation, "outcome": "refused",
                "diagnostics": [{"code": getattr(exc, "code", "lifecycle.preflight-failed"), "detail": detail}]}
            self._publish_state(candidate)
        raise exc

    def _owner(self, attempt):
        if not self.exclusive:
            raise ToolError("lifecycle.exclusive-access-required", "Re-establish the caller’s single-writer assumption.")
        if self.state.get("source_change"):
            raise ToolError("lifecycle.rebuild-required", self.state["source_change"])
        current = self.state.get("attempt")
        if not current or current["id"] != attempt or current["outcome"] not in UNFINISHED_OUTCOMES:
            raise ToolError("lifecycle.attempt-mismatch", "Select the unfinished owning attempt explicitly.")
        return current

    def _check_roots(self):
        for path, expected in ((self.workspace.source, self.source_identity), (self.workspace.root, self.root_identity)):
            if not path.is_dir() or not os.path.samestat(path.stat(follow_symlinks=False), expected):
                raise ToolError("lifecycle.binding-drift", f"The selected directory changed: {path}. Reopen the workspace.")

    def _loaded(self):
        self._check_roots()
        refreshed = LifecycleWorkspace.load(self.workspace.source, tooling=self.workspace.tooling, modeler_root=self.workspace.modeler.root,
                                            selection=self.workspace.selected)
        if (refreshed.root != self.workspace.root or refreshed.binding["repository"] != self.workspace.binding["repository"]
                or refreshed.binding["scope"] != self.workspace.binding["scope"] or refreshed.context["corpus"] != self.workspace.context["corpus"]):
            raise ToolError("lifecycle.binding-drift", "Workspace identity or scope changed; explicitly rebuild before continuing.")
        self.workspace = refreshed
        loaded = load_sources(compilation_selection(integrity_selection(self.workspace.selection)), tooling_root=self.workspace.tooling)
        versions = {area.id: area.version for area in loaded.areas}
        if any(versions.get(p["semantic_area"]) != p["version"] for p in refreshed.context.get("perspective", [])):
            raise ToolError("lifecycle.update-required", "A selected Perspective requires another Area release; explicitly update/rebuild with a compatible modeler.")
        return loaded

    def basis(self, loaded=None, *, paths=None):
        loaded = loaded or self._loaded()
        return {"candidate": candidate_receipt(self.workspace), "resources": resources_receipt(self.workspace, loaded),
                "records": records_receipt(self.workspace, paths=paths)}

    def _observe(self, target, *, local=False, attempt=None, checkout=None):
        checkout = checkout if checkout is not None else observe_checkout(self.workspace.source)
        if local and target is None:
            origin = self.workspace.binding.get("construction_source", {})
            if checkout.get("dirty") and origin.get("dirty_consent"):
                checkout = {**checkout, "dirty_consent": True}
            first = self.state["phases"].get(GROUPS[0], {}).get("receipt", {}).get("entry", {})
            return {"outcome": "unavailable", "repository": self.workspace.binding["repository"],
                    "branch": checkout.get("branch"), "invocation": first.get("invocation", attempt), "checkout": checkout,
                    "diagnostics": [{"code": "lifecycle.local-source", "detail": "Modeled working files have no verified Git baseline for maintenance."}]}
        observation, _ = self.workspace.observe(target=target, checkout=checkout,
            check_branch="construction_source" not in self.workspace.binding and not self.state.get("last_success"))
        return {**observation, "checkout": checkout}

    def _check_continuity(self, expected, checkout, operation):
        if expected:
            if expected["kind"] == "git" and checkout["kind"] == "unknown":
                raise ToolError("lifecycle.source-unverified", "Restore access to Git before resuming this checkout.")
            reason = change_reason(expected, checkout)
            if reason:
                if operation == "review":
                    raise ToolError("lifecycle.source-unverified", reason + " Select the reviewed source to continue the assessment.")
                if progress(self.state)["state"] == "complete":
                    raise ToolError("lifecycle.source-unverified", "The completed model describes different working files. Construct a new model to describe this source.")
                raise ToolError("lifecycle.source-changed", reason + " Preserve this incomplete model for queries or delete it and construct it again.")

    def _updated_source(self, target, origin, branch, scope):
        """A new construction source or target can change the model's binding."""
        binding = self.workspace.binding
        new_origin = origin is not None and origin != binding.get("construction_source")
        new_target = target is not None and target != binding.get("target_commit")
        if not (new_origin or new_target or scope != binding["scope"]):
            return None
        path = physical_member(self.workspace.root, "model/source.yaml")
        value = load_yaml(path)
        value["binding"]["scope"] = scope
        if new_origin:
            value["binding"]["construction_source"] = origin
        if new_target:
            value["binding"]["target_commit"] = target
        if branch is None:
            value["binding"].pop("branch", None)
        else:
            value["binding"]["branch"] = branch
        return check_schema(self.workspace, "model-source", value)

    def select_group(self, operation):
        """Select declared Area releases mechanically; explicit dependencies remain authored metadata."""
        if operation not in GROUPS:
            return
        areas = GROUP_AREAS[operation]
        path = physical_member(self.workspace.root, "model/corpus-context.yaml")
        value = load_yaml(path)
        selected = value.setdefault("perspective", [])
        changed = False
        for area in areas:
            manifest = load_yaml(self.workspace.modeler.area_root / area / "manifest.yaml")
            existing = [p for p in selected if p["semantic_area"] == manifest["id"]]
            if existing:
                if len(existing) > 1:
                    identities = ", ".join(p["id"] for p in existing)
                    raise ToolError("lifecycle.duplicate-perspective",
                        f"Declare one Perspective for {manifest['id']}; found {identities}. "
                        "Correct model/corpus-context.yaml before resuming.")
                if existing[0]["version"] != manifest["version"]:
                    raise ToolError("lifecycle.update-required", "Selected Perspective release differs from the installed Area; rebuild explicitly.")
                continue
            selected.append({"id": value["namespace"] + ":" + manifest["id"].split(":", 1)[1],
                "title": area.replace("-", " ").title(), "system": value["system"],
                "semantic_area": manifest["id"], "version": manifest["version"], "depends_on": []})
            changed = True
        if changed:
            self._write("model/corpus-context.yaml", value, "corpus-context")

    def prerequisites(self, operation, target, basis, groups):
        selected = GROUPS[:GROUPS.index(operation)] if operation in GROUPS else groups
        if operation in {"state-and-subsystem", "maintenance"}:
            return
        if not selected:
            raise ToolError("lifecycle.phase-prerequisite", "Complete the selected construction scope first.")
        if operation == "review" and self.state.get("last_success"):
            baseline = self.state["last_success"]
            expected = baseline["receipt"]["basis"]
            if (baseline["source_revision"]["commit"] == target and passing(baseline["receipt"]["checks"])
                    and baseline["decision"]["outcome"] == "complete" and baseline["decision"]["self_review"] == "pass"
                    and self.basis(paths=expected["records"]["paths"]) == expected):
                return
        for group in selected:
            phase = self.state["phases"].get(group)
            if (not phase or phase["decision"]["outcome"] != "complete" or phase["decision"]["self_review"] != "pass"
                    or phase["scope"] != self.workspace.binding["scope"]
                    or phase["receipt"]["basis"]["resources"] != basis["resources"]
                    or target is not None and (not passing(phase["receipt"]["checks"])
                        or phase["receipt"]["entry"].get("observed_commit") != target)
                    or sha256(read_bytes(self.workspace.root / phase["record"])).hexdigest() != phase["record_digest"]):
                raise ToolError("lifecycle.phase-prerequisite", f"Re-establish the complete {group} handoff and its bound receipt first.")
        if operation == "review":
            phase = self.state["phases"].get("reconciliation")
            if (not phase or phase["decision"]["outcome"] != "complete" or phase["receipt"]["basis"]["candidate"] != basis["candidate"]
                    or not set(groups).issubset(phase["groups"])):
                raise ToolError("lifecycle.phase-prerequisite", "Reconcile the current acceptance scope before independent review.")

    def begin(self, operation, *, producer, method, target=None, resume=None, local=False, recovery=None, policy=None, additions=None, groups=None, accept_dirty=False, checkout=None):
        record = record_for(operation)
        check_schema(self.workspace, "model-lifecycle-common", producer, definition="producer")
        check_schema(self.workspace, "model-lifecycle-common", method, definition="method")
        if not self.exclusive:
            raise ToolError("lifecycle.exclusive-access-required", "Declare the single-writer assumption with --exclusive before beginning.")
        if additions is not None and operation != "maintenance":
            raise ToolError("lifecycle.scope-decision-required", "Add coverage through maintenance of a qualified baseline.")
        if policy is not None and operation != "maintenance":
            raise ToolError("lifecycle.policy-not-applicable", "A begin policy applies only to maintenance; use inventory-refresh during construction.")
        if recovery is not None and resume is None:
            raise ToolError("lifecycle.recovery-requires-resume", "Supply --resume with a recovery decision for the retained attempt.")
        try:
            current, origin, observation = self._prepare_begin(operation, record, producer, method,
                target=target, resume=resume, local=local, recovery=recovery, policy=policy, additions=additions,
                groups=groups, accept_dirty=accept_dirty, checkout=checkout)
            source_update = self._updated_source(current.get("target_commit"), origin, observation["branch"], current["scope"])
            self._publish_state(self._begin_state(current))
            # Durable invalidation precedes all model edits. A later failure keeps this owner.
            if source_update is not None:
                self._write("model/source.yaml", source_update)
                self.workspace = LifecycleWorkspace.load(self.workspace.source, tooling=self.workspace.tooling,
                                                         modeler_root=self.workspace.modeler.root, selection=self.workspace.selected)
            self.select_group(operation)
            candidate = deepcopy(self.state)
            current = candidate["attempt"]
            current["checkpoint"] = self.basis()
            self._publish_state(candidate)
            return self._begin_result(current, observation)
        except (ToolError, InputError, OSError, ValueError) as exc:
            return self._refuse(operation, exc)

    def _prepare_begin(self, operation, record, producer, method, *, target, resume, local, recovery, policy, additions, groups, accept_dirty, checkout):
        if self.state.get("source_change"):
            raise ToolError("lifecycle.rebuild-required", self.state["source_change"])
        if local and (target is not None or self.workspace.binding.get("target_commit") is not None):
            raise ToolError("lifecycle.local-source-conflict", "Local-only authoring requires a model without a committed target; preserve this model's source basis and rebuild explicitly if needed.")
        current = self.state.get("attempt")
        origin = self.workspace.binding.get("construction_source")
        if current and current["outcome"] in UNFINISHED_OUTCOMES:
            return self._resume_attempt(current, origin, operation, producer, method,
                                        target=target, resume=resume, groups=groups, recovery=recovery, policy=policy, additions=additions)
        selected = list(groups) if groups is not None else ([operation] if operation in GROUPS else
            list(GROUPS) if operation == "maintenance" else [g for g in GROUPS if g in self.state["phases"]])
        return self._new_attempt(operation, record, producer, method, current, origin, selected,
                                 target=target, resume=resume, local=local, policy=policy, additions=additions,
                                 accept_dirty=accept_dirty, checkout=checkout)

    def _resume_attempt(self, current, origin, operation, producer, method, *, target, resume, groups, recovery, policy, additions):
        """Prepare a continuation without mutating the retained attempt."""
        current = deepcopy(current)
        if resume != current["id"] or operation != current["operation"]:
            raise ToolError("lifecycle.unfinished-operation", "Resume the owning operation or explicitly abandon it in favor of rebuild.")
        if target is not None and target != current.get("target_commit"):
            raise ToolError("lifecycle.target-mismatch", "Resume the unfinished attempt at its original target.")
        target = current.get("target_commit")
        if groups is not None and list(groups) != current["groups"]:
            raise ToolError("lifecycle.scope-decision-required", "Resume the owning attempt's unchanged group scope.")
        if additions is not None:
            proposed, _ = extend(self.state["last_success"]["scope"], named_scope(additions, self.workspace.tooling))
            if proposed != current["scope"]:
                raise ToolError("lifecycle.scope-decision-required", "Resume with the approved coverage. Plan further additions after completion.")
        bound = self.workspace.binding["scope"]
        if bound != current["scope"]:
            delta = current.get("maintenance_basis", {}).get("scope_additions")
            if not delta or bound != self.state.get("last_success", {}).get("scope") or extend(bound, delta)[0] != current["scope"]:
                raise ToolError("lifecycle.binding-drift", "Restore the recorded source binding before resuming the owning attempt.")
        if policy is not None:
            inventory.validate(policy, scope=current["scope"], tooling=self.workspace.tooling)
            if inventory.digest(inventory.policy(policy)) != current.get("maintenance_basis", {}).get("policy"):
                raise ToolError("lifecycle.policy-plan-mismatch", "Resume with the planned policy; restore it or rebuild the completion obligation explicitly.")
        checkout = observe_checkout(self.workspace.source)
        self._check_continuity(current["entry"].get("checkout") or origin, checkout, operation)
        if operation == GROUPS[0] and not self.state["phases"] and origin is not None:
            # The first state write may have survived before source.yaml was replaced.
            origin = current["entry"].get("checkout", origin)
        observation = self._observe(target, local=target is None, attempt=current["id"], checkout=checkout)
        basis = self.basis()
        if basis["resources"] != current.get("checkpoint", {}).get("resources"):
            raise ToolError("lifecycle.update-required", "Governing resources changed; explicitly rebuild with the installed versions before continuing.")
        if basis != current.get("checkpoint"):
            if operation == "maintenance":
                if not recovery:
                    raise ToolError("lifecycle.checkpoint-drift", "Re-examine the changes and retain the recovery decision in maintenance.md.")
                record_path = physical_member(self.workspace.root, current["record"])
                if not record_path.is_file() or recovery not in read_text(record_path):
                    raise ToolError("lifecycle.recovery-record-required", "Retain the maintenance recovery decision and outstanding obligations in maintenance.md.")
            elif not recovery:
                recovery = current["action"] + " Re-examine edits made since the last saved progress."
        if method != current["method"]:
            raise ToolError("lifecycle.update-required", "The workflow method changed; explicitly rebuild before continuing.")
        current["authors"] = sorted(set(current["authors"]) | {producer["id"]})
        current.update(outcome="in-progress", producer=producer, action=recovery or current["action"])
        return current, origin, observation

    def _begin_source(self, operation, current, target, local, origin, checkout, accept_dirty):
        """Admit a new attempt against the construction source or successful baseline."""
        if operation == "maintenance":
            if not self.state.get("last_success"):
                raise ToolError("lifecycle.baseline-missing", "Maintenance requires a complete model reconciled from a clean Git commit. Rebuild on clean Git to establish it.")
            target = target or checkout.get("commit")
        elif self.state.get("last_success"):
            expected = self.workspace.binding.get("target_commit")
            if target is not None and target != expected:
                raise ToolError("lifecycle.target-mismatch", "Use maintenance to update the completed model to a different commit.")
            target = expected
        else:
            if (operation == GROUPS[0] and construction_not_started(self.state)
                    and not self.workspace.binding.get("target_commit")):
                prior_consent = origin == {**checkout, "dirty_consent": True}
                origin = admit_source(checkout, accept_dirty=accept_dirty or prior_consent)
            else:
                expected = current["entry"].get("checkout") if current else None
                self._check_continuity(expected or origin, checkout, operation)
                admit_source(checkout, accept_dirty=origin.get("dirty_consent", False) if origin else accept_dirty)
            local = local or not checkout.get("commit") or checkout.get("dirty") or bool(
                current and current["entry"]["outcome"] == "unavailable")
            if local and target is not None:
                raise ToolError("lifecycle.local-source-conflict", "A working-files model cannot claim a verified target.")
            target = None if local else target or self.workspace.binding.get("target_commit") or checkout["commit"]
        return target, local, origin

    def _new_attempt(self, operation, record, producer, method, previous, origin, selected, *, target, resume, local, policy, additions, accept_dirty, checkout):
        if (not selected or len(set(selected)) != len(selected) or any(g not in GROUPS for g in selected)
                or operation in GROUPS and selected != [operation]
                or operation == "maintenance" and set(selected) != set(GROUPS)):
            raise ToolError("lifecycle.invalid-scope", "Select constructed groups explicitly; maintenance must cover all four groups.")
        if resume:
            raise ToolError("lifecycle.attempt-mismatch", "No matching unfinished operation exists.")
        if previous and previous["outcome"] == "abandoned":
            raise ToolError("lifecycle.rebuild-required", "The previous operation was abandoned; rebuild explicitly before continuing.")
        identity = uuid4().hex
        checkout = checkout if checkout is not None else observe_checkout(self.workspace.source)
        target, local, origin = self._begin_source(operation, previous, target, local, origin, checkout, accept_dirty)
        observation = self._observe(target, local=local, attempt=identity, checkout=checkout)
        if checkout.get("dirty") and origin and origin.get("dirty_consent"):
            observation["checkout"] = {**checkout, "dirty_consent": True}
        loaded = self._loaded()
        basis = self.basis(loaded)
        self.prerequisites(operation, target, basis, selected)
        if any(p["receipt"]["basis"]["resources"] != basis["resources"] for p in self.state["phases"].values()):
            raise ToolError("lifecycle.update-required", "The installed resources differ from completed phases; explicitly rebuild before continuing.")
        scope = self.workspace.binding["scope"]
        maintenance_basis = None
        if operation == "maintenance":
            from .maintenance import plan
            # Planning owns the baseline, scope and ancestry checks. Reuse
            # this entry capture, then recapture at planning's exit boundary.
            planned = plan(self, target, policy=policy, additions=additions, loaded=loaded, basis=basis, observation=observation)
            maintenance_basis = planned["basis"]
            scope = planned["scope"]
        current = {"id": identity, "operation": operation, "scope": scope,
                   "record": record, "outcome": "in-progress", "entry": observation,
                   "checkpoint": basis, "action": "Continue the owning semantic record and checkpoint coherent work.",
                   "producer": producer, "method": method, "groups": selected, "authors": [producer["id"]]}
        if maintenance_basis is not None:
            current["maintenance_basis"] = maintenance_basis
        prior_review = self._prior_review(operation)
        if prior_review is not None:
            current["prior_review"] = prior_review
        if target is not None:
            current["target_commit"] = target
        return current, origin, observation

    def _prior_review(self, operation):
        if operation == "review" and "review" in self.state["phases"]:
            previous_review = self.state["phases"]["review"]
            review_path = physical_member(self.workspace.root, "review.md")
            raw = read_bytes(review_path)
            if sha256(raw).hexdigest() != previous_review["record_digest"]:
                raise ToolError("lifecycle.review-origin-lost", "Restore the prior assessment before beginning supersession; preserve its conclusion origins.")
            return review.conclusions(raw.decode("utf-8"))
        return None

    def _begin_state(self, current):
        candidate = deepcopy(self.state)
        candidate["attempt"] = current
        operation = current["operation"]
        candidate["last_invocation"] = {"operation": operation, "outcome": "in-progress", "diagnostics": []}
        if operation in GROUPS and "reconciliation" in candidate["phases"]:
            candidate["phases"]["reconciliation"]["applicability"] = "stale"
        if "review" in candidate["phases"] and operation != "review":
            candidate["phases"]["review"]["applicability"] = "stale"
        return candidate

    def _begin_result(self, current, observation):
        result = {"operation": "lifecycle.begin", "attempt": current["id"], "outcome": "in-progress", "record": current["record"]}
        result["source_checkout"] = observation["checkout"]
        if observation["outcome"] != "pass":
            result["source_note"] = ("The assurance model describes the selected working files. "
                                     "This construction cannot establish a Git maintenance baseline.")
        if current["operation"] == "review":
            result["review_basis"] = {"candidate": current["checkpoint"]["candidate"], "resources": resource_key(current["checkpoint"]["resources"]),
                "scope": review.scope_label(current), "reviewer": current["producer"]["id"], "independence": current["producer"].get("independence")}
        return result

    def checkpoint(self, attempt, *, action):
        current = self._owner(attempt)
        if not action.strip():
            raise ToolError("lifecycle.recovery-action-required", "Name remaining work or the next bounded action.")
        basis = self.basis()
        if basis["resources"] != current["checkpoint"]["resources"]:
            raise ToolError("lifecycle.update-required", "Governing resources changed during this attempt; explicitly update/rebuild before checkpointing.")
        candidate = deepcopy(self.state)
        current = candidate["attempt"]
        current["checkpoint"] = basis
        current.update(action=action, outcome="in-progress")
        self._publish_state(candidate)
        return {"operation": "lifecycle.checkpoint", "attempt": attempt, "outcome": "in-progress"}

    def refresh_inventory(self, attempt, value=None, *, decision=None):
        current = self._owner(attempt)
        target = physical_member(self.workspace.root, "source-inventory.yaml")
        if value is None:
            value = load_yaml(target)
        inventory.validate(value, scope=self.workspace.binding["scope"], tooling=self.workspace.tooling)
        existing = load_yaml(target) if target.exists() else None
        if target.exists():
            inventory.validate(existing, scope=self.workspace.binding["scope"], tooling=self.workspace.tooling)
        proposed = inventory.digest(inventory.policy(value))
        if current["operation"] == "maintenance" and proposed != current.get("maintenance_basis", {}).get("policy"):
            raise ToolError("lifecycle.policy-plan-mismatch", "The policy differs from the pre-edit B/T plan. Preserve unfinished work and rebuild or restore the planned policy.")
        if existing and inventory.policy(existing) != inventory.policy(value):
            record = physical_member(self.workspace.root, current["record"])
            if not decision or not record.is_file() or decision not in read_text(record):
                raise ToolError("lifecycle.policy-decision-required", "Retain the eligibility/scope decision and resulting examination obligations in the owning Markdown record.")
        observation = current["entry"]
        loaded = self._loaded()
        result, _ = self.inventory_profiles(value, observation, resources_receipt(self.workspace, loaded))
        self._write("source-inventory.yaml", inventory.refreshed(value, result))
        return {"operation": "lifecycle.inventory.refresh", "enumeration_complete": result["enumeration_complete"],
                "diagnostics": result["diagnostics"], "files": len(result["files"]), "boundaries": len(result["boundaries"]),
                "enumeration_basis": result["enumeration_basis"]}

    def expand_inventory(self, value, observation, resources, group=None, *, observed=None):
        # Entry records the live branch. Inventory belongs to the modeled target
        # and remains reproducible if a reviewer attaches another name to it.
        source_basis = ({"repository": observation["repository"], "branch": self.workspace.binding.get("branch"),
                         "commit": observation["observed_commit"], "clean": True} if observation["outcome"] == "pass"
                        else {"repository": observation["repository"], "invocation": observation["invocation"]})
        return inventory.expand(value, repository=self.workspace.source, scope=self.workspace.binding["scope"],
            model=self.workspace.root, source_basis=source_basis, resources=resources, tooling=self.workspace.tooling,
            group=group, _observed=observed)

    def inventory_profiles(self, value, observation, resources):
        """Qualify all group overrides against one shared enumeration receipt."""
        observed = inventory.observe(value, repository=self.workspace.source, scope=self.workspace.binding["scope"],
                                     model=self.workspace.root, tooling=self.workspace.tooling, committed=observation["outcome"] == "pass")
        common = self.expand_inventory(value, observation, resources, observed=observed)
        result = {}
        for group in GROUPS:
            expanded = (self.expand_inventory(value, observation, resources, group, observed=observed)
                        if any(group in r["groups"] for r in value.get("group_selection", [])) else deepcopy(common))
            result[group] = expanded
        common["enumeration_complete"] = common["enumeration_complete"] and all(
            expanded["enumeration_complete"] for expanded in result.values())
        common["diagnostics"] = list({tuple(sorted(d.items())): d
            for expanded in (common, *result.values()) for d in expanded["diagnostics"]}.values())
        common["enumeration_verified"] = inventory.verified(value, common)
        for expanded in result.values():
            expanded["enumeration_verified"] = common["enumeration_verified"]
        return common, result

    def fail(self, attempt, *, action, code="lifecycle.interrupted"):
        self._owner(attempt)
        if not action.strip():
            raise ToolError("lifecycle.recovery-action-required", "Name remaining work or the next bounded action.")
        return self._failed(code=code, detail=action, action=action)

    def _failed(self, *, code, detail, action=None):
        """Record why work stopped without replacing its saved recovery action."""
        candidate = deepcopy(self.state)
        current = candidate["attempt"]
        if action is not None:
            current["action"] = action
        current["outcome"] = "failed"
        candidate["last_invocation"] = {"operation": current["operation"], "outcome": "failed",
            "diagnostics": [{"code": code, "detail": detail}]}
        self._publish_state(candidate)
        return {"operation": "lifecycle.fail", "attempt": current["id"], "outcome": "failed", "action": current["action"]}

    def abandon(self, attempt, *, reason):
        current = self._owner(attempt)
        record = physical_member(self.workspace.root, current["record"])
        if not reason.strip() or not record.is_file() or reason not in read_text(record):
            raise ToolError("lifecycle.abandonment-record-required", "Preserve outstanding obligations and the rebuild consequence in the owning Markdown record first.")
        candidate = deepcopy(self.state)
        current = candidate["attempt"]
        current.update(outcome="abandoned", action=reason)
        candidate["last_invocation"] = {"operation": current["operation"], "outcome": "abandoned", "diagnostics": []}
        self._publish_state(candidate)
        return {"operation": "lifecycle.abandon", "outcome": "abandoned", "action": "Rebuild explicitly; partial files remain unqualified."}

    def validate(self, attempt):
        current = self._owner(attempt)
        loaded = self._loaded()
        if current["scope"] != self.workspace.binding["scope"]:
            raise ToolError("lifecycle.scope-decision-required", "Resume the owning attempt to publish its approved source coverage before validation.")
        if current.get("target_commit") != self.workspace.binding.get("target_commit"):
            raise ToolError("lifecycle.target-mismatch", "The candidate target differs from the owning attempt.")
        basis = self.basis(loaded)
        if basis["resources"] != current["checkpoint"]["resources"]:
            raise ToolError("lifecycle.update-required", "Governing resources changed during this attempt; explicitly update/rebuild before completion.")
        release = software_release()
        source_check = self._source_check(current)
        model_check = self._model_check(current, basis, loaded, release)
        record_check = self._record_check(current, basis)
        if basis != self.basis():
            record_check["diagnostics"].append({"code": "lifecycle.validation-drift", "detail": "Captured inputs changed during checks; repeat against a stable candidate."})
            record_check.update(outcome="fail", coverage="partial")
        value = {"schema": schema_id("model-lifecycle-validation"), "attempt": attempt, "basis": basis,
                 "software_release": release, "checks": {"source": source_check, "model": model_check, "records": record_check}}
        if passing(value["checks"], categories=("model",)) and basis == self.basis():
            try:
                remember_validation(self.workspace, "model-check", model_check_record(value))
            except InputError as error:
                if error.code != "lifecycle.local-authority-unavailable":
                    raise
                model_check["diagnostics"].append({"code": error.code, "detail": str(error), "severity": "warning"})
        self._write("validation.yaml", value, "model-lifecycle-validation")
        candidate = deepcopy(self.state)
        candidate["attempt"]["validation_digest"] = sha256(read_bytes(self.workspace.root / "validation.yaml")).hexdigest()
        outcome = validation_outcome(value["checks"], current["entry"])
        candidate["last_invocation"] = {"operation": current["operation"], "outcome": "failed" if outcome == "fail" else "in-progress", "diagnostics": []}
        self._publish_state(candidate)
        return value, current["entry"]

    def _source_check(self, current):
        source_check = {"outcome": "pass", "coverage": "complete", "skipped": [], "diagnostics": []}
        completion = current["entry"]
        if current["operation"] in GROUPS:
            source_check["limits"] = ["The checkout was observed at group entry."]
        if completion["outcome"] != "pass":
            source_check.update(outcome="incomplete", coverage="partial", skipped=["committed-source"],
                                diagnostics=completion["diagnostics"])
        return source_check

    def _model_check(self, current, basis, loaded, release, *, fresh=False):
        """Reuse only a passing model check bound to this attempt, release and captured inputs."""
        previous = None
        target = physical_member(self.workspace.root, "validation.yaml")
        if not fresh and target.is_file() and current.get("validation_digest"):
            raw = read_bytes(target)
            if sha256(raw).hexdigest() == current["validation_digest"]:
                previous = check_schema(self.workspace, "model-lifecycle-validation", load_yaml_bytes(raw))
        if (previous and previous["software_release"] == release and previous["attempt"] == current["id"] and previous["basis"]["candidate"] == basis["candidate"]
                and previous["basis"]["resources"] == basis["resources"] and passing(previous["checks"], categories=("model",))):
            try:
                if locally_validated(self.workspace, "model-check", model_check_record(previous)):
                    return previous["checks"]["model"]
            except InputError as error:
                if error.code != "lifecycle.local-authority-unavailable":
                    raise
        try:
            report = build_loaded_sources(loaded, tooling_root=self.workspace.tooling).validation_result
            model_check = {"outcome": report["outcome"], "coverage": report["coverage"],
                "skipped": sorted({name + ":" + entry for name in ("source", "graph")
                    for entry in report.get("execution", {}).get(name, {}).get("blocked", [])}),
                "diagnostics": [{"code": d["code"], "detail": d["message"], "severity": d["severity"],
                    **({"path": d["location"]["path"]} if d.get("location", {}).get("path") else {})}
                    for d in report["diagnostics"]]}
        except (InputError, RuntimeError, OSError) as exc:
            model_check = {"outcome": "fail", "coverage": "partial", "skipped": ["model-validation"],
                "diagnostics": [{"code": getattr(exc, "code", "lifecycle.validation-unavailable"), "detail": str(exc)}]}
        return model_check

    def _record_check(self, current, basis, *, extra_records=()):
        """Aggregate record faults; unusable inventory prevents dependent record checks."""
        try:
            value = load_yaml(physical_member(self.workspace.root, "source-inventory.yaml"))
            # Share common enumeration; only actual profile exceptions require another expansion.
            _, expansions = self.inventory_profiles(value, current["entry"], basis["resources"])
            record_check = records.check(self.workspace, self.state, expansions, operation=current["operation"], extra_records=extra_records)
        except (InputError, ToolError, OSError, ValueError, YamlLoadError) as exc:
            code = "invalid-yaml" if isinstance(exc, YamlLoadError) else getattr(exc, "code", "lifecycle.record-unavailable")
            record_check = {"outcome": "fail", "coverage": "partial", "skipped": ["record-prerequisites"],
                "diagnostics": [{"code": code, "detail": exc.detail if isinstance(exc, ToolError) else str(exc)}]}
        return record_check

    def finish(self, attempt, *, decision):
        current = self._owner(attempt)
        check_schema(self.workspace, "model-lifecycle-common", decision, definition="decision")
        if decision["producer"] != current["producer"] or decision["method"] != current["method"]:
            raise ToolError("lifecycle.producer-mismatch", "The completion decision must identify the owning executor and method.")
        if current["entry"]["outcome"] == "pass":
            purposes = ("qualification", "baseline") if current["operation"] in {"reconciliation", "maintenance"} else ("qualification",)
            prepare_validation(self.workspace, *purposes)
        value, completion = self.validate(attempt)
        current = self.state["attempt"]
        checks = value["checks"]
        source_pass = passing(checks, categories=("source",))
        operation = current["operation"]
        if operation not in GROUPS:
            checkout = observe_checkout(self.workspace.source)
            try:
                self._check_continuity(current["entry"].get("checkout"), checkout, operation)
                completion = self._observe(current.get("target_commit"), local="target_commit" not in current,
                                           attempt=attempt, checkout=checkout)
            except (ToolError, InputError) as exc:
                return self._refuse(operation, exc)
            if current["entry"].get("model_storage") != completion.get("model_storage"):
                return self._failed(detail="Model storage changed during this operation.", code="lifecycle.binding-drift")
        try:
            self._check_completion_decision(current, checks, decision)
            if operation == "reconciliation":
                self._check_reconciliation(current, value, source_pass)
            elif operation == "maintenance":
                self._check_maintenance(current)
            elif operation == "review":
                self._check_review(current, decision)
        except ToolError as exc:
            return self._failed(code=exc.code, detail=exc.detail)
        if source_pass:
            value["current_qualification"] = self._qualification(current, value, completion)
        self._write("validation.yaml", value, "model-lifecycle-validation")
        validation_raw = read_bytes(self.workspace.root / "validation.yaml")
        receipt = {"basis": value["basis"], "entry": current["entry"], **({"completion": completion} if operation not in GROUPS else {}),
                   "checks": checks, "validation_digest": sha256(validation_raw).hexdigest()}
        candidate = self._completed_state(receipt, value, completion, decision, source_pass=source_pass)
        if self.basis() != value["basis"]:
            raise ToolError("lifecycle.completion-drift", "Inputs changed after validation; the attempt remains unqualified; re-examine the changed inputs before retrying.")
        prior_baseline = self.state.get("last_success")
        if source_pass:
            remember_validation(self.workspace, "qualification", qualification_record(
                candidate, validation_raw))
            if candidate.get("last_success") != prior_baseline:
                remember_validation(self.workspace, "baseline", candidate["last_success"])
        # A failed private publication must leave the attempt resumable. A
        # receipt for this candidate cannot qualify the still-incomplete state.
        self._publish_state(candidate)
        return {"operation": "lifecycle.finish", "attempt": attempt, "outcome": "complete",
                "baseline": candidate.get("last_success", {}).get("source_revision")}

    def _check_completion_decision(self, current, checks, decision):
        checked = validation_outcome(checks, current["entry"])
        if checked == "fail" or decision["outcome"] != "complete" or decision["self_review"] != "pass":
            causes = []
            if checked == "fail":
                failed = [name for name in checks if not passing(checks, categories=(name,))
                          and not (name == "source" and accepted_source_limitation(checks, current["entry"]))]
                causes.append("Required checks block completion: " + ", ".join(failed)
                              + ". Read validation.yaml for diagnostics and skipped checks.")
            if decision["outcome"] != "complete":
                causes.append("The requested completion outcome is " + decision["outcome"] + ".")
            if decision["self_review"] != "pass":
                causes.append("The semantic self-review is " + decision["self_review"] + ".")
            raise ToolError("lifecycle.completion-blocked", " ".join(causes))

    def _check_reconciliation(self, current, value, source_pass):
        if "last_success" not in self.state:
            for group in current["groups"]:
                phase = self.state["phases"].get(group)
                if (not phase or phase["decision"]["outcome"] != "complete" or phase["scope"] != current["scope"]
                        or phase["receipt"]["basis"]["resources"] != value["basis"]["resources"]
                        or source_pass and (phase["receipt"]["entry"].get("observed_commit") != current.get("target_commit")
                               or phase["receipt"]["entry"]["outcome"] != "pass")
                        or not passing(phase["receipt"]["checks"], categories=("model", "records"))):
                    raise ToolError("lifecycle.phase-prerequisite", f"Establish a source-bound, complete {group} receipt before reconciliation establishes a baseline.")
                if sha256(read_bytes(self.workspace.root / phase["record"])).hexdigest() != phase["record_digest"]:
                    raise ToolError("lifecycle.phase-record-drift", f"Recheck changed {group} records before reconciliation.")

    def _check_maintenance(self, current):
        records.check_scope_examination(self.workspace.root / current["record"], current)
        current_policy = load_yaml(self.workspace.root / "source-inventory.yaml")
        if inventory.digest(inventory.policy(current_policy)) != current["maintenance_basis"]["policy"]:
            raise ToolError("lifecycle.policy-plan-mismatch", "Restore the planned policy or rebuild the completion obligation explicitly.")

    def _check_review(self, current, decision):
        prior = self.state["phases"].get("review")
        expected = prior["decision"].get("review_identity") if prior else None
        if decision.get("supersedes") != expected or not decision.get("review_identity") or not decision["producer"].get("independence"):
            raise ToolError("lifecycle.review-basis-invalid", "Supply review identity, independence basis, and explicit supersession of the prior review.")
        review.check(read_text(self.workspace.root / "review.md"), current, decision, expected)
        authors = {author for name, phase in self.state["phases"].items() if name != "review" for author in phase["authors"]}
        if "last_success" in self.state:
            authors.update(self.state["last_success"]["authors"])
        if decision["producer"]["id"] in authors:
            raise ToolError("lifecycle.review-not-independent", "Use an independent reviewer; the current identity contributed to construction, reconciliation or maintenance.")

    def _qualification(self, current, value, completion):
        return {"corpus": self.workspace.context["corpus"], "attempt": current["id"],
            "status": "complete", "outcome": "pass", "coverage": "complete",
            "source_revision": {"repository": self.workspace.binding["repository"], "commit": current["target_commit"]},
            "model_storage": completion["model_storage"], "software_release": value["software_release"], "basis": value["basis"],
            "scope": sorted(p["id"] for p in self.workspace.context.get("perspective", [])),
            "entry": current["entry"], **({"completion": completion} if current["operation"] not in GROUPS else {})}

    def _completed_state(self, receipt, value, completion, decision, *, source_pass):
        operation = self.state["attempt"]["operation"]
        # Completion becomes live only after its final basis check and state write.
        candidate = deepcopy(self.state)
        current = candidate["attempt"]
        current.update(outcome="complete", completion=receipt, checkpoint=value["basis"], action=decision["action"])
        current.pop("validation_digest", None)
        current.pop("prior_review", None)
        if operation in PHASES:
            candidate["phases"][operation] = {"authors": current["authors"], "decision": decision, "scope": current["scope"], "record": current["record"],
                                               "groups": current["groups"],
                                               "receipt": receipt, "applicability": "current",
                                               "record_digest": sha256(read_bytes(self.workspace.root / current["record"])).hexdigest()}
        if source_pass and (operation == "maintenance" or operation == "reconciliation" and "last_success" not in candidate and set(current["groups"]) == set(GROUPS)):
            candidate["last_success"] = self._completed_baseline(candidate, receipt, value, completion, decision)
        candidate["last_invocation"] = {"operation": operation, "outcome": "complete", "diagnostics": []}
        return candidate

    def _completed_baseline(self, candidate, receipt, value, completion, decision):
        current = candidate["attempt"]
        operation = current["operation"]
        baseline_receipt = deepcopy(receipt)
        baseline_receipt["basis"]["records"] = records_receipt(self.workspace,
            paths=[p for p in receipt["basis"]["records"]["paths"] if p != "review.md"])
        # Keep contributors conservatively until an explicit reconstruction;
        # replacing the latest maintenance decision cannot erase prior authors.
        authors = set(candidate.get("last_success", {}).get("authors", []))
        authors.update(author for name, phase in candidate["phases"].items() if name != "review" for author in phase["authors"])
        authors.update(current["authors"])
        baseline = {"authors": sorted(authors), "source_revision": value["current_qualification"]["source_revision"],
            "branch": completion["branch"], "scope": current["scope"], "receipt": baseline_receipt, "decision": decision,
            "coverage": [candidate["phases"][g]["record"] for g in GROUPS] + ["reconciliation.md"]
                + (["maintenance.md"] if operation == "maintenance" else [])}
        baseline["software_release"] = value["software_release"]
        return baseline
