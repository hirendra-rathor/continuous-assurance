"""Exercise compact lifecycle authority with real Git, captures, and schemas.

Integration fixtures substitute model conformance; the Job Runner qualification
suite owns real OPA and semantic fixture coverage. Failure injection checks partial
setup and record publication. These tests isolate write ordering, source observations,
refusal, checkpoint drift, and retained receipts. CLI cases also check option
applicability and bounded validation summaries and diagnostic pages.
"""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import subprocess

import pytest
import yaml

from agent_tools.construction.context import TOOLING
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from agent_tools.model_lifecycle import lifecycle, inventory
from agent_tools.errors import ToolError
from continuous_assurance.repository_files import InputError
from continuous_assurance.model_lifecycle.receipts import resource_key
from tools.yaml_loader import load_yaml, YamlLoadError


from tests.lifecycle_test_support import git, write, HANDOFF
from continuous_assurance.model_workspace import associate_model


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    root = tmp_path / "source"
    root.mkdir()
    (root / "main.py").write_text("print('fixture')\n")
    git(root, "init", "-qb", "main")
    git(root, "add", ".")
    git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source")
    commit = git(root, "rev-parse", "HEAD")
    model = tmp_path / "assurance-model"
    reference = load_yaml(TOOLING / "modelers/compact/modeler.yaml")
    write(model / "model/corpus-context.yaml", {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/corpus-context", "layout_version": "0.8.0", "corpus": "corpus:fixture",
        "namespace": "fixture", "system": "fixture:system", "modeler": {k: reference[k] for k in ("id", "revision")},
        "modeled_system": [{"id": "fixture:system", "title": "Fixture", "repositories": ["repo:fixture"]}]})
    write(model / "model/source.yaml", {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/model-source",
        "repository": [{"id": "repo:fixture", "name": "fixture", "title": "Fixture"}],
        "binding": {"repository": "repo:fixture", "branch": "main", "scope": ".", "target_commit": commit}})
    policy = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [
        {"directories": ["."], "kind": "regular-file", "category": "production-source",
         "classification_basis": "Fixture source", "selection": "included", "selection_reason": "Bounded fixture"}]}
    monkeypatch.setattr(lifecycle, "build_loaded_sources", lambda *a, **k: SimpleNamespace(validation_result={
        "outcome": "pass", "coverage": "complete", "diagnostics": [], "execution": {}}))
    associate_model(root, model, tooling_root=TOOLING)
    return SimpleNamespace(source=root, root=model, commit=commit, policy=policy)


def begin(model, group="state-and-subsystem", **options):
    tool = Lifecycle(model.source, exclusive=True, model_directory=model.root)
    result = tool.begin(group, producer={"id": "author"}, method={"id": "compact/" + group}, **options)
    return tool, result["attempt"]


def complete(model, group="state-and-subsystem"):
    tool, attempt = begin(model, group)
    target = model.root / tool.state["attempt"]["record"]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(HANDOFF)
    tool.refresh_inventory(attempt, model.policy)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Continue downstream.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    assert result["outcome"] == "complete", load_yaml(model.root / "validation.yaml")
    return tool, attempt


@pytest.mark.parametrize("operation,content", [
    ("inventory-refresh", ""), ("maintenance-plan", "# empty policy\n"),
    ("begin", "- not-a-policy\n"), ("inventory-refresh", "false\n"),
    ("inventory-refresh", "{}\n"), ("inventory-refresh", "[]\n"),
])
def test_invalid_policy_files_never_fall_back_to_saved_policy(workspace, capsys, operation, content):
    import json
    from agent_tools.cli import main

    tool, attempt = begin(workspace)
    tool.refresh_inventory(attempt, workspace.policy)
    paths = [workspace.root / name for name in ("state.yaml", "source-inventory.yaml")]
    before = [path.read_bytes() for path in paths]
    policy = workspace.source.parent / "invalid-policy.yaml"
    policy.write_text(content)
    args = ["lifecycle", operation, "--source-root", str(workspace.source), "--policy", str(policy)]
    if operation != "maintenance-plan":
        args.append("--exclusive")
    if operation == "inventory-refresh":
        args.extend(["--attempt", attempt])
    elif operation == "begin":
        args.extend(["--operation", "maintenance", "--producer", "author"])
    assert main(args) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err)["error"]["code"] == "invalid-shared-inventory"
    assert [path.read_bytes() for path in paths] == before


def test_refresh_validates_policy_shape_before_reading_fields(workspace):
    tool, attempt = begin(workspace)
    with pytest.raises(ToolError) as failure:
        tool.refresh_inventory(attempt, ["not a mapping"])
    assert failure.value.code == "invalid-shared-inventory"
    assert not (workspace.root / "source-inventory.yaml").exists()


def test_initial_construction_keeps_binding_after_partial_setup_write(tmp_path, monkeypatch):
    from agent_tools.model_lifecycle import construction

    source, model = tmp_path / "source", tmp_path / "model"
    source.mkdir()
    model.mkdir()

    def partial_write(*args, **kwargs):
        (model / "model").mkdir()
        (model / "model/source.yaml").write_text("retained partial setup\n")
        raise InputError("corpus.workspace-write-failed", "Repair access and retry preparation.")

    monkeypatch.setattr(construction, "prepare_workspace", partial_write)
    with pytest.raises(InputError) as failure:
        construction.begin_construction(source, producer="author", exclusive=True, source_scope=".",
            modeler="compact", corpus_id="corpus:fixture", namespace="fixture", system_id="fixture:system",
            repository_id="repo:fixture", tooling_root=TOOLING, model_directory=model)
    assert failure.value.code == "corpus.workspace-write-failed"
    assert not (source / ".assurance").exists()
    assert (model / "model/source.yaml").read_text() == "retained partial setup\n"


@pytest.mark.parametrize("action", ["", " \t"])
def test_fail_rejects_blank_recovery_action_before_mutation(workspace, action):
    tool, attempt = begin(workspace)
    before = deepcopy(tool.state)
    saved = (workspace.root / "state.yaml").read_bytes()
    with pytest.raises(ToolError) as failure:
        tool.fail(attempt, action=action)
    assert failure.value.code == "lifecycle.recovery-action-required"
    assert tool.state == before and (workspace.root / "state.yaml").read_bytes() == saved


def test_reference_rejects_nonportable_author_path_before_writing(workspace):
    from agent_tools.model_lifecycle import references

    tool, attempt = begin(workspace)
    with pytest.raises(InputError) as failure:
        references.update(tool, attempt, path="./main.py")
    assert failure.value.code == "corpus.input-path-invalid"
    assert not (workspace.root / "model/source-references.yaml").exists()


@pytest.mark.parametrize("operation", ["validate", "finish"])
@pytest.mark.parametrize("content,code", [("schema: [unclosed\n", "invalid-yaml"), ("{}\n", "invalid-shared-inventory")])
def test_malformed_inventory_is_an_aggregated_record_prerequisite_failure(workspace, operation, content, code):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    (workspace.root / "source-inventory.yaml").write_text(content)
    if operation == "validate":
        tool.validate(attempt)
    else:
        result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Continue.",
            "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
        assert result["outcome"] == "failed"
    checks = load_yaml(workspace.root / "validation.yaml")["checks"]
    assert checks["source"]["outcome"] == checks["model"]["outcome"] == "pass"
    assert checks["records"]["outcome"] == "fail" and checks["records"]["skipped"] == ["record-prerequisites"]
    assert [d["code"] for d in checks["records"]["diagnostics"]] == [code]
    assert all(not d["detail"].startswith(code + ":") for d in checks["records"]["diagnostics"])


def test_completion_retains_phase_receipt_when_next_attempt_refreshes_validation(workspace):
    tool, _ = complete(workspace)
    receipt = deepcopy(tool.state["phases"]["state-and-subsystem"])
    next_tool, _ = complete(workspace, "architecture")
    assert next_tool.state["phases"]["state-and-subsystem"] == receipt
    assert "last_success" not in next_tool.state
    assert not (workspace.root / "validation").exists()


def test_duplicate_area_declarations_report_the_entries_to_repair(workspace):
    _, attempt = begin(workspace)
    path = workspace.root / "model/corpus-context.yaml"
    context = load_yaml(path)
    original = context["perspective"][0]
    duplicate = {**deepcopy(original), "id": original["id"] + "-duplicate"}
    context["perspective"].append(duplicate)
    write(path, context)

    with pytest.raises(ToolError) as failure:
        begin(workspace, resume=attempt)

    assert failure.value.code == "lifecycle.duplicate-perspective"
    assert failure.value.detail == (
        f"Declare one Perspective for {original['semantic_area']}; "
        f"found {original['id']}, {duplicate['id']}. "
        "Correct model/corpus-context.yaml before resuming."
    )
    assert load_yaml(path) == context

    context["perspective"].pop()
    write(path, context)
    _, resumed = begin(workspace, resume=attempt)
    assert resumed == attempt


def test_refused_operation_preserves_unfinished_owner_and_checkpoint(workspace):
    tool, attempt = begin(workspace)
    before = deepcopy(tool.state)
    with pytest.raises(ToolError, match="Resume") as refused:
        tool.begin("review", producer={"id": "reviewer"}, method={"id": "compact/review"})
    current = load_yaml(workspace.root / "state.yaml")
    assert current["attempt"] == before["attempt"]
    assert current["phases"] == before["phases"]
    assert current["last_invocation"]["outcome"] == "refused"
    assert current["last_invocation"]["diagnostics"] == [{"code": refused.value.code, "detail": refused.value.detail}]
    resumed, identity = begin(workspace, resume=attempt)
    assert identity == attempt and resumed.state["attempt"]["outcome"] == "in-progress"


def test_abandonment_retains_obligations_and_requires_rebuild(workspace):
    tool, attempt = begin(workspace)
    before = (workspace.root / "state.yaml").read_bytes()
    reason = "Rebuild explicitly; job-state discovery and examination remain unfinished."
    with pytest.raises(ToolError, match="lifecycle.abandonment-record-required"):
        tool.abandon(attempt, reason=reason)
    assert (workspace.root / "state.yaml").read_bytes() == before
    tool.write_semantic_record(attempt, HANDOFF + "\n" + reason + "\n")
    tool.abandon(attempt, reason=reason)
    retained = load_yaml(workspace.root / "state.yaml")
    assert retained["attempt"]["outcome"] == "abandoned"
    assert retained["attempt"]["action"] == reason
    assert retained["attempt"]["checkpoint"] == tool.state["attempt"]["checkpoint"]
    with pytest.raises(ToolError, match="lifecycle.rebuild-required"):
        begin(workspace)
    assert load_yaml(workspace.root / "state.yaml")["attempt"] == retained["attempt"]
    assert not (workspace.root / "validation.yaml").exists()


def test_no_write_without_exclusion_or_durable_invalidation(workspace, monkeypatch):
    with pytest.raises(ToolError, match="exclusive"):
        Lifecycle(workspace.source).begin("state-and-subsystem", producer={"id": "a"}, method={"id": "m"})
    assert not (workspace.root / "state.yaml").exists()
    original = (workspace.root / "model/source.yaml").read_bytes()
    monkeypatch.setattr(lifecycle, "write_record", lambda *a, **k: (_ for _ in ()).throw(OSError("disk failed")))
    with pytest.raises(OSError, match="disk failed"):
        begin(workspace)
    assert (workspace.root / "model/source.yaml").read_bytes() == original
    assert not (workspace.root / "state.yaml").exists()


def test_resume_requires_reexamination_after_semantic_write(workspace):
    tool, attempt = begin(workspace)
    path = workspace.root / tool.state["attempt"]["record"]
    path.parent.mkdir(parents=True)
    path.write_text(HANDOFF)
    resumed, _ = begin(workspace, resume=attempt)
    assert "Re-examine" in resumed.state["attempt"]["action"]
    decision = "Re-examine the incomplete traversal and keep pending questions."
    path.write_text(HANDOFF + "\n" + decision)
    resumed, _ = begin(workspace, resume=attempt, recovery=decision)
    assert resumed.state["attempt"]["action"] == decision


def test_rejected_resume_preserves_the_retained_attempt_object(workspace, monkeypatch):
    tool, attempt = begin(workspace)
    retained = tool.state["attempt"]
    before = deepcopy(retained)
    options = {"producer": {"id": "next-author"}, "method": retained["method"],
               "resume": attempt, "recovery": "Continue the retained work."}
    with monkeypatch.context() as fault:
        def reject_binding(*args):
            assert retained == before
            raise ToolError("lifecycle.binding-drift", "Injected binding refusal.")
        fault.setattr(tool, "_updated_source", reject_binding)
        with pytest.raises(ToolError, match="lifecycle.binding-drift"):
            tool.begin("state-and-subsystem", **options)
    assert retained == before
    assert tool.state == load_yaml(workspace.root / "state.yaml")
    assert tool.state["attempt"] == before
    assert tool.begin("state-and-subsystem", **options)["attempt"] == attempt
    assert tool.state["attempt"]["authors"] == ["author", "next-author"]
    assert retained == before


@pytest.mark.parametrize("boundary", ["invalidation", "checkpoint"])
def test_begin_write_failure_retains_only_published_state(workspace, monkeypatch, boundary):
    tool = Lifecycle(workspace.source, exclusive=True)
    before = deepcopy(tool.state)
    original = tool._write
    writes = []
    with monkeypatch.context() as fault:
        def interrupt(path, value, schema=None):
            if path == "state.yaml" and value["last_invocation"]["outcome"] == "in-progress":
                writes.append(deepcopy(value))
                assert tool.state == (before if len(writes) == 1 else writes[0])
                if len(writes) == (1 if boundary == "invalidation" else 2):
                    raise OSError("injected state interruption")
            return original(path, value, schema)
        fault.setattr(tool, "_write", interrupt)
        with pytest.raises(OSError, match="injected state interruption"):
            tool.begin("state-and-subsystem", producer={"id": "author"},
                       method={"id": "compact/state-and-subsystem"})
    assert tool.state == load_yaml(workspace.root / "state.yaml")
    assert tool.state["last_invocation"]["outcome"] == "refused"
    if boundary == "invalidation":
        assert "attempt" not in tool.state
        assert not load_yaml(workspace.root / "model/corpus-context.yaml").get("perspective")
        resume = None
    else:
        assert tool.state["attempt"] == writes[0]["attempt"]
        resume = tool.state["attempt"]["id"]
    result = tool.begin("state-and-subsystem", producer={"id": "author"},
                        method={"id": "compact/state-and-subsystem"}, resume=resume)
    assert result["outcome"] == "in-progress"
    assert tool.state["attempt"]["checkpoint"] == tool.basis()


def test_validation_state_write_failure_leaves_the_same_object_retryable(workspace, monkeypatch):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    before = deepcopy(tool.state)
    original = tool._write
    with monkeypatch.context() as fault:
        def interrupt(path, value, schema=None):
            if path == "state.yaml":
                raise OSError("injected validation state interruption")
            return original(path, value, schema)
        fault.setattr(tool, "_write", interrupt)
        with pytest.raises(OSError, match="injected validation state interruption"):
            tool.validate(attempt)
    assert tool.state == before == load_yaml(workspace.root / "state.yaml")
    value, _ = tool.validate(attempt)
    assert value["checks"]["records"]["outcome"] == "pass"
    assert tool.state == load_yaml(workspace.root / "state.yaml")


@pytest.mark.parametrize("transition", ["checkpoint", "abandon"])
def test_failed_transition_cannot_escape_through_a_later_publication(workspace, monkeypatch, transition):
    tool, attempt = begin(workspace)
    reason = "Retain the unfinished examination and rebuild explicitly."
    text = HANDOFF + "\n" + reason + "\n"
    tool.write_semantic_record(attempt, text)
    before = deepcopy(tool.state)
    retained = tool.state["attempt"]
    assert tool.basis() != before["attempt"]["checkpoint"]
    original = tool._write
    with monkeypatch.context() as fault:
        def interrupt(path, value, schema=None):
            if path == "state.yaml":
                raise OSError("injected transition write failure")
            return original(path, value, schema)
        fault.setattr(tool, "_write", interrupt)
        with pytest.raises(OSError, match="injected transition write failure"):
            if transition == "abandon":
                tool.abandon(attempt, reason=reason)
            else:
                tool.checkpoint(attempt, action="Checkpoint the new examination.")
    assert tool.state == before == load_yaml(workspace.root / "state.yaml")
    with pytest.raises(ToolError, match="lifecycle.unfinished-operation"):
        tool.begin("architecture", producer={"id": "author"},
                   method={"id": "compact/architecture"}, resume=attempt)
    assert tool.state["attempt"] == before["attempt"]
    assert tool.state == load_yaml(workspace.root / "state.yaml")
    recovery = "Retry the interrupted state write."
    tool.fail(attempt, action=recovery)
    assert tool.state["attempt"]["checkpoint"] == before["attempt"]["checkpoint"]
    tool.begin("state-and-subsystem", producer={"id": "author"},
               method={"id": "compact/state-and-subsystem"}, resume=attempt)
    assert tool.state["attempt"]["action"] == recovery + " Re-examine edits made since the last saved progress."
    assert retained == before["attempt"]
    if transition == "abandon":
        assert tool.abandon(attempt, reason=reason)["outcome"] == "abandoned"
    else:
        tool.checkpoint(attempt, action="Checkpoint the new examination.")
        assert tool.state["attempt"]["checkpoint"] == tool.basis()
    assert tool.state == load_yaml(workspace.root / "state.yaml")


@pytest.mark.parametrize("change", ["catalogue", "record", "resources"])
def test_completion_drift_keeps_memory_and_disk_unqualified_for_retry(workspace, monkeypatch, change):
    tool, attempt = begin(workspace)
    target = workspace.root / tool.state["attempt"]["record"]
    target.parent.mkdir(parents=True)
    target.write_text(HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    changed = target if change == "record" else workspace.root / "model/source-references.yaml"
    original_bytes = changed.read_bytes() if changed.exists() else None
    original = tool._write
    decision = {"outcome": "complete", "self_review": "pass", "action": "Done.",
                "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]}
    with monkeypatch.context() as fault:
        def mutate(path, value, schema=None):
            original(path, value, schema)
            if path == "validation.yaml" and "current_qualification" in value:
                if change == "resources":
                    fault.setattr(lifecycle, "resources_receipt", lambda *args: "f" * 64)
                else:
                    changed.write_text(changed.read_text() + "\nChanged" if changed.exists() else "changed: true\n")
        fault.setattr(tool, "_write", mutate)
        with pytest.raises((ToolError, InputError)):
            tool.finish(attempt, decision=decision)
    disk = load_yaml(workspace.root / "state.yaml")
    assert disk["attempt"]["outcome"] == "in-progress"
    assert tool.state == disk
    if change != "resources":
        if original_bytes is None:
            changed.unlink()
        else:
            changed.write_bytes(original_bytes)
    assert tool.finish(attempt, decision=decision)["outcome"] == "complete"


def test_compact_authority_rejects_changed_candidate_and_missing_current_validation(workspace):
    from continuous_assurance.model_lifecycle.authority import verify_current
    tool, _ = complete(workspace)
    q, _, _, _ = verify_current(tool.workspace, tool._loaded())
    assert q["source_revision"]["commit"] == workspace.commit
    (workspace.root / "model/new.md").write_text("Changed candidate\n")
    with pytest.raises(InputError, match="differ"):
        verify_current(tool.workspace, tool._loaded())
    (workspace.root / "model/new.md").unlink()
    (workspace.root / "validation.yaml").unlink()
    with pytest.raises(InputError):
        verify_current(tool.workspace, tool._loaded())


@pytest.mark.parametrize("damage", ["skipped", "partial", "attempt", "digest", "target", "source-check", "scope", "resource-layout", "resource-modeler", "resource-area"])
def test_compact_authority_checks_associations_beyond_schema(workspace, damage):
    from hashlib import sha256
    from continuous_assurance.model_lifecycle.authority import verify_current
    tool, _ = complete(workspace)
    state = tool.state
    value = load_yaml(workspace.root / "validation.yaml")
    if damage == "skipped":
        value["checks"]["model"]["skipped"] = ["required-policy"]
    elif damage == "partial":
        value["checks"]["records"]["coverage"] = "partial"
    elif damage == "attempt":
        value["current_qualification"]["attempt"] = "another"
    elif damage == "target":
        value["current_qualification"]["source_revision"]["commit"] = "a" * 40
    elif damage == "source-check":
        value["current_qualification"]["entry"]["observed_commit"] = "a" * 40
    elif damage == "resource-modeler":
        value["current_qualification"]["basis"]["resources"]["modeler"]["revision"] += 1
    elif damage == "resource-area":
        value["current_qualification"]["basis"]["resources"]["areas"].clear()
    elif damage == "resource-layout":
        value["current_qualification"]["basis"]["resources"] = "a" * 64
    elif damage == "scope":
        value["current_qualification"]["scope"] = ["fixture:other"]
    write(workspace.root / "validation.yaml", value)
    state["attempt"]["completion"]["checks"] = value["checks"]
    state["attempt"]["completion"]["validation_digest"] = "0" * 64 if damage == "digest" else sha256((workspace.root / "validation.yaml").read_bytes()).hexdigest()
    write(workspace.root / "state.yaml", state)
    with pytest.raises(InputError) as refused:
        verify_current(tool.workspace, tool._loaded())
    if damage.startswith("resource-"):
        assert refused.value.code == "lifecycle.invalid-record"


def test_changed_llm_can_resume_without_changing_contract_selection(workspace):
    tool, attempt = begin(workspace)
    original = tool.state["attempt"]["checkpoint"]
    tool = Lifecycle(workspace.source, exclusive=True)
    result = tool.begin("state-and-subsystem", producer={"id": "new-executor", "llm": {"provider": "other", "model": "new"}},
        method={"id": "compact/state-and-subsystem"}, resume=attempt)
    assert result["attempt"] == attempt and tool.state["attempt"]["checkpoint"] == original


def test_branch_and_repository_mismatch_do_not_begin_candidate_edits(workspace):
    before = (workspace.root / "model/source.yaml").read_bytes()
    git(workspace.source, "checkout", "-qb", "different")
    with pytest.raises(InputError, match="branch"):
        begin(workspace)
    assert (workspace.root / "model/source.yaml").read_bytes() == before
    assert "attempt" not in load_yaml(workspace.root / "state.yaml")
    git(workspace.source, "checkout", "main")
    source = load_yaml(workspace.root / "model/source.yaml")
    source["repository"][0]["url"] = "https://github.com/fixture/expected"
    write(workspace.root / "model/source.yaml", source)
    git(workspace.source, "remote", "add", "origin", "https://github.com/fixture/different")
    with pytest.raises(InputError) as refused:
        begin(workspace)
    assert refused.value.code == "corpus.workspace-repository-mismatch"
    assert "attempt" not in load_yaml(workspace.root / "state.yaml")


def test_changed_completed_handoff_requires_reestablishment(workspace):
    complete(workspace)
    record = workspace.root / "construction/state-and-subsystem/handoff.md"
    record.write_text(record.read_text() + "\nChanged semantic account.\n")
    with pytest.raises(ToolError, match="Re-establish"):
        begin(workspace, "architecture")

@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"])
def test_review_conclusions_preserve_origins_and_require_explicit_supersession(tmp_path, ending):
    from hashlib import sha256
    from agent_tools.model_lifecycle import review
    columns = "| " + " | ".join(review.COLUMNS) + " |\n| " + " | ".join("---" for _ in review.COLUMNS) + " |\n"
    old = {k: v for k, v in zip(review.COLUMNS, ("C1", "A", "a" * 64, ".", "b" * 64, "separate context", "current", "Checked support."))}
    row = {**old, "Disposition": "reused", "Current judgment": "Unaffected support and dependencies rechecked by B."}
    attempt = {"prior_review": [old], "checkpoint": {"candidate": "c" * 64, "resources": "b" * 64}, "scope": ".", "groups": ["state-and-subsystem"]}
    decision = {"review_identity": "review-B", "producer": {"id": "B", "independence": "separate context"}}
    from types import SimpleNamespace
    prior = tmp_path / "review.md"
    prior.write_bytes((columns + "| " + " | ".join(old[k] for k in review.COLUMNS) + " |\n").replace("\n", ending).encode())
    tool = SimpleNamespace(workspace=SimpleNamespace(root=tmp_path), state={"phases": {
        "review": {"record_digest": sha256(prior.read_bytes()).hexdigest()}}})
    assert Lifecycle._prior_review(tool, "review") == [old]
    def text(value, supersedes="review-A"):
        return ("Review identity: review-B\nSupersedes: " + supersedes + "\n" + columns + "| " + " | ".join(value[k] for k in review.COLUMNS) + " |\n").replace("\n", ending)
    review.check(text(row), attempt, decision, "review-A")
    with pytest.raises(ToolError, match="Preserve"):
        review.check(text({**row, "Origin reviewer": "B"}), attempt, decision, "review-A")
    with pytest.raises(ToolError, match="Supersedes"):
        review.check(text(row, "other"), attempt, decision, "review-A")


def test_narrow_reconciliation_cannot_establish_whole_repository_baseline(workspace):
    from continuous_assurance.model_lifecycle.workspace import GROUPS
    for group in GROUPS:
        complete(workspace, group)
    tool = Lifecycle(workspace.source, exclusive=True)
    attempt = tool.begin("reconciliation", producer={"id": "author"}, method={"id": "compact/reconciliation"}, groups=["state-and-subsystem"])["attempt"]
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Reconcile the remaining groups before maintenance.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    assert result["outcome"] == "complete" and "last_success" not in tool.state


@pytest.mark.parametrize("boundary", ["validation", "final-state", "blocked-state"])
def test_write_failure_cannot_publish_partial_completion(workspace, monkeypatch, boundary):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    tool.checkpoint(attempt, action="Checks and final publication remain.")
    before = load_yaml(workspace.root / "state.yaml")
    original = tool._write
    def write_or_fail(path, value, schema=None):
        blocked = boundary == "blocked-state" and path == "state.yaml" and value.get("attempt", {}).get("outcome") == "failed"
        if blocked or boundary == "validation" and path == "validation.yaml" or boundary == "final-state" and path == "state.yaml" and value.get("attempt", {}).get("outcome") == "complete":
            raise OSError("injected write interruption")
        return original(path, value, schema)
    monkeypatch.setattr(tool, "_write", write_or_fail)
    with pytest.raises(OSError, match="interruption"):
        tool.finish(attempt, decision={"outcome": "complete", "self_review": "fail" if boundary == "blocked-state" else "pass", "action": "Continue.",
            "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    disk = load_yaml(workspace.root / "state.yaml")
    assert disk["attempt"]["outcome"] == "in-progress" and disk["attempt"]["checkpoint"] == before["attempt"]["checkpoint"]
    assert disk["phases"] == before["phases"]
    assert tool.state == disk
    # A new executor uses the retained owner and does not need the crashed process.
    resumed, resumed_id = begin(workspace, resume=attempt)
    assert resumed_id == attempt


def test_interrupted_staging_remains_ignored_and_is_never_removed_by_another_write(workspace):
    from agent_tools.model_lifecycle import references

    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    stage = workspace.root / "construction/state-and-subsystem/.#model-lifecycle-"
    stage.write_text("Interrupted unpublished bytes")
    tool.write_semantic_record(attempt, HANDOFF)
    assert stage.read_text() == "Interrupted unpublished bytes"
    assert (stage.parent / "handoff.md").read_text() == HANDOFF

    basis = tool.basis()
    metadata_stage = workspace.root / "model/.#model-lifecycle-"
    metadata_stage.write_text("Interrupted metadata replacement")
    assert tool.basis() == basis
    references.update(tool, attempt, path="main.py")
    assert metadata_stage.read_text() == "Interrupted metadata replacement"


@pytest.mark.parametrize("name,operation", [("state", "progress"), ("validation", "diagnostics")])
def test_lifecycle_queries_reject_another_record_schema(workspace, capsys, name, operation):
    import json
    from agent_tools.__main__ import main
    from tools.schema_uris import schema_id

    complete(workspace)
    path = workspace.root / f"{name}.yaml"
    record = load_yaml(path)
    record["schema"] = schema_id("source-inventory", package="agent-tools")
    write(path, record)
    before = path.read_bytes()
    assert main(["lifecycle", operation, "--source-root", str(workspace.source)]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "lifecycle.invalid-record"
    assert path.read_bytes() == before


def test_cli_uses_fixed_owners_and_bounded_queries(workspace, capsys):
    import json
    from agent_tools.__main__ import main
    source = workspace.source
    roots = ["--source-root", str(source)]
    shared = [*roots, "--exclusive"]
    assert main(["lifecycle", "begin", *shared, "--operation", "state-and-subsystem", "--producer", "cli-fixture"]) == 0
    attempt = json.loads(capsys.readouterr().out)["attempt"]
    assert main(["lifecycle", "progress", "--source-root", str(source)]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["operation"] == "lifecycle.progress"
    assert status["resume_attempt"] == attempt
    content = source.parent / "handoff.md"
    content.write_text(HANDOFF)
    policy = source.parent / "policy.yaml"
    write(policy, workspace.policy)
    for args in (
        ["record-write", "--content", str(content)],
        ["inventory-refresh", "--policy", str(policy)],
        ["reference", "--path", "main.py"],
        ["checkpoint", "--action", "Run complete checks."],
        ["validate"],
        ["finish", "--self-review", "pass", "--action", "Continue downstream."],
    ):
        assert main(["lifecycle", *args, *shared, "--attempt", attempt]) == 0
        assert json.loads(capsys.readouterr().out)["operation"].startswith("lifecycle.")
    assert main(["lifecycle", "inventory-query", *roots, "--limit", "1", "--max-bytes", "2048"]) == 0
    raw = capsys.readouterr().out
    assert len(raw.encode()) <= 2048 and len(json.loads(raw)["entries"]) == 1
    assert main(["lifecycle", "diagnostics", *roots]) == 0
    assert json.loads(capsys.readouterr().out)["entries"] == []
    assert not (workspace.root / "validation").exists()


def test_selected_area_change_requires_explicit_update_before_new_edits(workspace):
    complete(workspace)
    path = workspace.root / "model/corpus-context.yaml"
    value = load_yaml(path)
    value["perspective"][0]["version"] = "9.0.0"
    write(path, value)
    before = path.read_bytes()
    with pytest.raises(ToolError, match="Area release"):
        begin(workspace, "architecture")
    assert path.read_bytes() == before
    state = load_yaml(workspace.root / "state.yaml")
    assert state["last_invocation"]["outcome"] == "refused"
    assert state["attempt"]["operation"] == "state-and-subsystem"


def test_local_inventory_pages_keep_the_completed_attempt_but_reject_source_drift(workspace, capsys, monkeypatch):
    import json
    from agent_tools.__main__ import main

    path = workspace.root / "model/source.yaml"
    source = load_yaml(path)
    del source["binding"]["target_commit"]
    write(path, source)
    (workspace.source / "second.py").write_text("another()\n")
    tool, attempt = begin(workspace, local=True, accept_dirty=True)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    assert tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Local construction complete.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})["outcome"] == "complete"
    assert "current_qualification" not in load_yaml(workspace.root / "validation.yaml")
    args = ["lifecycle", "inventory-query", "--source-root", str(workspace.source), "--limit", "1"]
    def no_full_basis(*args, **kwargs):
        pytest.fail("Inventory queries must not capture model or semantic-record receipts.")
    monkeypatch.setattr(Lifecycle, "basis", no_full_basis)
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["enumeration_verified"] and first["next_cursor"]
    assert main([*args, "--cursor", first["next_cursor"]]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["complete"] and second["enumeration_verified"]
    assert [first["entries"][0]["path"], second["entries"][0]["path"]] == ["main.py", "second.py"]
    (workspace.source / "third.py").write_text("changed()\n")
    assert main([*args, "--cursor", first["next_cursor"]]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "invalid-cursor"


def test_directory_sync_failure_prevents_candidate_edits(workspace, monkeypatch):
    import stat
    from continuous_assurance import repository_files as paths
    old = {p.name: p.read_bytes() for p in (workspace.root / "model").iterdir()}
    fsync = paths.os.fsync
    def fail_directory(fd):
        if stat.S_ISDIR(paths.os.fstat(fd).st_mode):
            raise OSError("directory sync failed")
        fsync(fd)
    monkeypatch.setattr(paths.os, "fsync", fail_directory)
    with pytest.raises(OSError, match="directory sync"):
        begin(workspace)
    assert {p.name: p.read_bytes() for p in (workspace.root / "model").iterdir()} == old
    assert "attempt" not in load_yaml(workspace.root / "state.yaml")


@pytest.mark.parametrize("category,damage", [("model", "error"), ("records", "error"), ("source", "skipped")])
def test_completion_uses_runtime_pass_requirements(workspace, monkeypatch, category, damage):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    original = tool.validate
    def checked(identity):
        value, completion = original(identity)
        if damage == "error":
            value["checks"][category]["diagnostics"].append({"code": "test-error", "detail": "Required check failed."})
        else:
            value["checks"][category]["skipped"].append("required-source-check")
        return value, completion
    monkeypatch.setattr(tool, "validate", checked)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Repair checks.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    assert result["outcome"] == "failed"
    assert "current_qualification" not in load_yaml(workspace.root / "validation.yaml")


def test_baseline_retains_earlier_maintenance_authors_for_review(workspace, monkeypatch):
    # This lifecycle case substitutes graph planning, which the real-runtime suite
    # covers; it exercises real state schemas, producer checks and record receipts.
    from agent_tools.model_lifecycle import maintenance, review
    from continuous_assurance.model_lifecycle.workspace import GROUPS
    from continuous_assurance.model_workspace.checkout import observe_checkout
    source_path = workspace.root / "model/source.yaml"
    declaration = load_yaml(source_path)
    declaration["binding"]["construction_source"] = observe_checkout(workspace.source)
    write(source_path, declaration)
    for group in (*GROUPS, "reconciliation"):
        complete(workspace, group)
    dirty = workspace.source / "outside-scope.txt"
    dirty.write_text("uncommitted")
    with pytest.raises(InputError) as refused:
        begin(workspace, "review")
    assert refused.value.code == "corpus.source-dirty"
    dirty.unlink()
    def planned(tool, target, *, policy=None, additions=None, loaded=None, basis=None, observation=None):
        assert observation["observed_commit"] == target
        return {"scope": tool.workspace.binding["scope"], "basis": {"baseline": target, "target": target, "candidate": basis["candidate"],
            "resources": resource_key(basis["resources"]), "old_policy": inventory.digest(inventory.policy(workspace.policy)),
            "policy": inventory.digest(inventory.policy(workspace.policy))}}
    monkeypatch.setattr(maintenance, "plan", planned)
    for producer in ("maintainer-A", "maintainer-B", "maintainer-B"):
        tool = Lifecycle(workspace.source, exclusive=True)
        attempt = tool.begin("maintenance", producer={"id": producer}, method={"id": "compact/maintenance"})["attempt"]
        tool.write_semantic_record(attempt, HANDOFF)
        tool.refresh_inventory(attempt, workspace.policy)
        result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Done.",
            "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
        assert result["outcome"] == "complete"
    assert tool.state["last_success"]["authors"] == ["author", "maintainer-A", "maintainer-B"]
    source_before_review = source_path.read_bytes()
    inventory_before_review = (workspace.root / "source-inventory.yaml").read_bytes()
    import os
    os.utime(workspace.source / "main.py", ns=(1, 1))
    git(workspace.source, "checkout", "-qb", "assessment")
    tool = Lifecycle(workspace.source, exclusive=True)
    method = {"id": "compact/review"}
    for producer in ("maintainer-A", "independent-C"):
        options = {} if producer == "maintainer-A" else {"resume": attempt, "recovery": "Recheck independently."}
        result = tool.begin("review", producer={"id": producer, "independence": "separate review context"}, method=method, **options)
        attempt = result["attempt"]
        basis = result["review_basis"]
        cells = ["Aggregate", producer, basis["candidate"], basis["scope"], basis["resources"], basis["independence"], "current", "Bounded assessment"]
        content = HANDOFF + "\nReview identity: review-current\nSupersedes: none\nRecheck independently.\n"
        content += "| " + " | ".join(review.COLUMNS) + " |\n| " + " | ".join(["---"] * 8) + " |\n"
        content += "| " + " | ".join(cells) + " |\n"
        tool.write_semantic_record(attempt, content)
        tool.refresh_inventory(attempt, workspace.policy)
        outcome = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Review complete.",
            "producer": tool.state["attempt"]["producer"], "method": method, "review_identity": "review-current"})
        if producer == "maintainer-A":
            assert outcome["outcome"] == "failed"
            assert tool.state["last_invocation"]["diagnostics"][0]["code"] == "lifecycle.review-not-independent"
        else:
            assert outcome["outcome"] == "complete"
    assert source_path.read_bytes() == source_before_review
    assert (workspace.root / "source-inventory.yaml").read_bytes() == inventory_before_review
    expected = tool.state["last_success"]["receipt"]["basis"]
    assert tool.basis(paths=expected["records"]["paths"]) == expected


@pytest.mark.parametrize("name,alias", [("main.py", "MAIN.py"), ("cafe\u0301.py", "caf\u00e9.py")])
def test_source_anchors_and_handoff_links_normalize_filesystem_spelling(workspace, name, alias):
    from agent_tools.model_lifecycle import references, records

    root = workspace.source
    (root / name).write_text("source()\n")
    if not (root / alias).exists():
        pytest.skip("Requires filesystem spelling aliases")
    git(root, "config", "core.precomposeUnicode", "true")
    git(root, "add", name)
    git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source spelling")
    declaration = load_yaml(workspace.root / "model/source.yaml")
    declaration["binding"]["target_commit"] = git(root, "rev-parse", "HEAD")
    write(workspace.root / "model/source.yaml", declaration)
    tool, attempt = begin(workspace)
    first = references.update(tool, attempt, path=name, start=1, end=1)
    anchors = load_yaml(workspace.root / "model/source-references.yaml")["source_reference"]
    assert anchors[0]["path"] == ("main.py" if name == "main.py" else "caf\u00e9.py")
    assert references.update(tool, attempt, path=alias, start=1, end=1) == first
    tool.write_semantic_record(attempt, HANDOFF + f"\n[Evidence]({alias}#L1)\n")
    tool.refresh_inventory(attempt, workspace.policy)
    policy = load_yaml(workspace.root / "source-inventory.yaml")
    _, groups = tool.inventory_profiles(policy, tool._observe(declaration["binding"]["target_commit"]), tool.basis()["resources"])
    result = records.check(tool.workspace, tool.state, groups, operation="state-and-subsystem")
    assert result["outcome"] == "pass", result


def test_committed_reference_writer_rejects_ignored_untracked_source(workspace):
    from agent_tools.model_lifecycle.references import update

    (workspace.source / ".git/info/exclude").write_text("ignored.py\n")
    (workspace.source / "ignored.py").write_text("Not committed\n")
    tool, attempt = begin(workspace)
    with pytest.raises(ToolError) as rejected:
        update(tool, attempt, path="ignored.py")
    assert rejected.value.code == "uncommitted-source-evidence"
    assert not (workspace.root / "model/source-references.yaml").exists()


def test_software_release_alone_preserves_qualification_and_continuation(workspace, monkeypatch):
    from continuous_assurance.model_lifecycle.authority import verify_current
    from continuous_assurance import repository_files
    tool, _ = complete(workspace)
    original = verify_current(tool.workspace, tool._loaded())[0]
    monkeypatch.setattr(repository_files.metadata, "version", lambda name: "9.9.9")
    assert verify_current(tool.workspace, tool._loaded())[0] == original
    _, attempt = begin(workspace, "architecture")
    assert attempt


def test_new_validation_release_executes_its_check_before_claiming_a_result(workspace, monkeypatch):
    tool, attempt = begin(workspace)
    old, _ = tool.validate(attempt)
    assert old["checks"]["model"]["outcome"] == "pass"
    monkeypatch.setattr(lifecycle, "software_release", lambda: "9.9.9")
    monkeypatch.setattr(lifecycle, "build_loaded_sources", lambda *args, **kwargs: SimpleNamespace(
        validation_result={"outcome": "fail", "coverage": "complete",
                           "diagnostics": [{"code": "corpus.invalid", "message": "Corrected check", "severity": "error"}]}))
    new, _ = tool.validate(attempt)
    assert new["software_release"] == "9.9.9"
    assert new["checks"]["model"]["outcome"] == "fail"


def test_external_modeler_keeps_content_evidence_under_the_same_revision(workspace, tmp_path, monkeypatch):
    import shutil
    from continuous_assurance.model_lifecycle import receipts
    monkeypatch.setattr(receipts, "wheel_resource_root", lambda: TOOLING)
    local = tmp_path / "modeler"
    shutil.copytree(TOOLING / "modelers/compact", local)
    tool = Lifecycle(workspace.source, modeler_root=local)
    loaded = tool._loaded()
    before = receipts.resources_receipt(tool.workspace, loaded)
    assert set(before) == {"corpus_layout", "modeler", "areas", "local_modeler"}
    method = next((local / "methodology").rglob("*.md"))
    method.write_text(method.read_text() + "\nChanged local instructions.\n")
    after = receipts.resources_receipt(tool.workspace, loaded)
    assert before["local_modeler"] != after["local_modeler"]
    assert before["modeler"] == after["modeler"]


@pytest.mark.parametrize("changed", [
    "contracts/continuous-assurance/corpus-layout-release-resources.yaml",
    "product/design/architecture-specification.md",
])
def test_local_tooling_rechecks_selected_layout_and_registry_bytes(workspace, tmp_path, monkeypatch, changed):
    from dataclasses import replace
    import shutil
    from continuous_assurance.model_lifecycle import receipts
    monkeypatch.setattr(receipts, "wheel_resource_root", lambda: TOOLING)
    tool = Lifecycle(workspace.source)
    loaded = tool._loaded()
    local = tmp_path / "tooling"
    shutil.copytree(TOOLING / "contracts", local / "contracts")
    shutil.copytree(TOOLING / "modelers/shared", local / "modelers/shared")
    (local / "product/design").mkdir(parents=True)
    shutil.copy2(TOOLING / "product/design/architecture-specification.md", local / "product/design")
    selected = replace(tool.workspace, tooling=local)
    before = receipts.resources_receipt(selected, loaded)
    assert set(before) == {"corpus_layout", "modeler", "areas", "local_tooling"}
    layout = local / changed
    layout.write_text(layout.read_text() + "\n# Local definition changed\n")
    assert receipts.resources_receipt(selected, loaded)["local_tooling"] != before["local_tooling"]


@pytest.mark.parametrize("declared,remote", [
    ("https://github.com/fixture/source", "git@github-work:fixture/source.git"),
    ("https://github.com/fixture/source.git/", "git@github.com:fixture/source.git"),
    ("https://github.com/fixture/source", "git@github.com:/fixture/source.git"),
    ("urn:example:source", "https://github.com/fixture/source"),
])
def test_remote_identity_compares_only_available_canonical_urls(workspace, declared, remote):
    source = load_yaml(workspace.root / "model/source.yaml")
    source["repository"][0]["url"] = declared
    write(workspace.root / "model/source.yaml", source)
    git(workspace.source, "remote", "add", "origin", remote)
    tool, _ = begin(workspace)
    assert tool.state["attempt"]["entry"]["outcome"] == "pass"


def test_record_write_uses_utf8_under_ascii_locale(workspace, tmp_path):
    import os
    import subprocess
    import sys
    tool, attempt = begin(workspace)
    content = tmp_path / "handoff.md"
    text = HANDOFF + "\nUnicode: café 日本語\n"
    content.write_text(text, encoding="utf-8")
    command = [sys.executable, "-m", "agent_tools", "lifecycle", "record-write", "--source-root", str(workspace.source),
               "--exclusive", "--attempt", attempt, "--content", str(content)]
    result = subprocess.run(command, capture_output=True, env={**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"})
    assert result.returncode == 0, result.stderr
    assert (workspace.root / tool.state["attempt"]["record"]).read_text(encoding="utf-8") == text
    content.write_bytes(b"invalid \xff")
    result = subprocess.run(command, capture_output=True)
    assert result.returncode != 0 and b"non-utf8-text" in result.stdout + result.stderr
    assert (workspace.root / tool.state["attempt"]["record"]).read_text(encoding="utf-8") == text


def test_record_write_refuses_transient_input_through_model_alias(workspace, capsys):
    from agent_tools.__main__ import main

    alias = workspace.root.with_name(workspace.root.name.swapcase())
    if not alias.exists() or not alias.samefile(workspace.root):
        pytest.skip("Requires case-insensitive filesystem")
    tool, attempt = begin(workspace)
    content = workspace.root / "model/draft.md"
    content.write_text(HANDOFF)
    assert main(["lifecycle", "record-write", "--source-root", str(workspace.source),
                 "--exclusive", "--attempt", attempt, "--content", str(alias / "model/draft.md")]) == 2
    assert "lifecycle.transient-input-required" in capsys.readouterr().err
    assert content.read_text() == HANDOFF
    assert not (workspace.root / tool.state["attempt"]["record"]).exists()


def test_resumed_phase_preserves_earlier_executor_identity(workspace):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    tool.checkpoint(attempt, action="Finish the bounded examination.")
    tool = Lifecycle(workspace.source, exclusive=True)
    tool.begin("state-and-subsystem", producer={"id": "second-author"},
               method={"id": "compact/state-and-subsystem"}, resume=attempt)
    tool.refresh_inventory(attempt, workspace.policy)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Done.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    assert result["outcome"] == "complete"
    assert tool.state["phases"]["state-and-subsystem"]["authors"] == ["author", "second-author"]


@pytest.mark.parametrize("boundary", ["entry", "completion"])
@pytest.mark.parametrize("defect,code", [
    ("assume-unchanged", "corpus.source-index-flags"),
    ("skip-worktree", "corpus.source-index-flags"),
    ("filter=example", "corpus.source-transformation"),
    ("ident", "corpus.source-transformation"),
    ("working-tree-encoding=UTF-8", "corpus.source-transformation"),
    ("crlf", "corpus.source-line-endings"),
])
def test_current_boundaries_refuse_hidden_or_transformed_source(workspace, boundary, defect, code):
    if boundary == "completion":
        complete(workspace)
        tool, attempt = begin(workspace, "reconciliation")
        tool.write_semantic_record(attempt, HANDOFF)
        tool.refresh_inventory(attempt, workspace.policy)
    if defect in {"assume-unchanged", "skip-worktree"}:
        git(workspace.source, "update-index", "--" + defect, "main.py")
        (workspace.source / "main.py").write_text("hidden change\n")
    else:
        attributes = "text eol=crlf" if defect == "crlf" else defect
        (workspace.source / ".git/info/attributes").write_text(f"main.py {attributes}\n")
        if defect == "crlf":
            (workspace.source / "main.py").unlink()
            git(workspace.source, "checkout", "--", "main.py")
    if boundary == "entry":
        with pytest.raises(InputError) as refused:
            begin(workspace)
        assert refused.value.code == code
        assert not (workspace.root / "construction/state-and-subsystem/handoff.md").exists()
    else:
        with pytest.raises(InputError) as refused:
            tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Reconciled.",
                "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
        assert refused.value.code == code
        assert tool.state["attempt"]["outcome"] == "in-progress"
    assert not (workspace.root / "validation").exists()


def test_source_admission_and_inventory_disable_fsmonitor_hooks(workspace):
    marker = workspace.source / ".git/hook-called"
    hook = workspace.source / ".git/fake-monitor"
    hook.write_text(f"#!/bin/sh\ntouch '{marker}'\nprintf '\\0'\n")
    hook.chmod(0o755)
    git(workspace.source, "config", "core.fsmonitor", str(hook))
    git(workspace.source, "config", "core.untrackedCache", "true")
    tool, attempt = begin(workspace)
    tool.refresh_inventory(attempt, workspace.policy)
    assert not marker.exists()


def test_committed_inventory_excludes_ignored_evidence_and_hidden_directories(workspace, monkeypatch):
    root = workspace.source
    (root / "other/.assurance").mkdir(parents=True)
    (root / "other/.assurance/real.py").write_text("value = 2\n")
    (root / ".gitignore").write_text("ignored.txt\nvendor/\n")
    git(root, "add", "other", ".gitignore")
    git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source boundaries")
    source = load_yaml(workspace.root / "model/source.yaml")
    source["binding"]["target_commit"] = git(root, "rev-parse", "HEAD")
    write(workspace.root / "model/source.yaml", source)
    (root / "ignored.txt").write_text("not committed\n")
    (root / "vendor/.git").mkdir(parents=True)
    (root / "vendor/hidden.py").write_text("not inspected\n")
    tool, attempt = begin(workspace)
    tool.refresh_inventory(attempt, workspace.policy)
    policy = load_yaml(workspace.root / "source-inventory.yaml")
    calls = []
    original = inventory.run_git
    def record(*args, **kwargs):
        calls.append(args[2])
        return original(*args, **kwargs)
    monkeypatch.setattr(inventory, "run_git", record)
    observation = tool._observe(source["binding"]["target_commit"])
    _, groups = tool.inventory_profiles(policy, observation, tool.basis()["resources"])
    assert calls == ["ls-files"]
    files = {entry["path"]: entry for entry in groups["state-and-subsystem"]["files"]}
    assert files["ignored.txt"]["selection"] == "excluded"
    assert "other/.assurance/real.py" not in files
    assert "vendor/hidden.py" not in files
    assert {b["path"] for b in groups["state-and-subsystem"]["boundaries"]} >= {"vendor", ".git", "other/.assurance"}
    exact = {**policy["file_groups"][0], "paths": ["ignored.txt"]}
    del exact["directories"]
    policy["file_groups"].append(exact)
    rejected = tool.expand_inventory(policy, observation, tool.basis()["resources"])
    assert "uncommitted-source-inclusion" in {d["code"] for d in rejected["diagnostics"]}
    assert not rejected["enumeration_complete"]


@pytest.mark.parametrize("context", ["null\n", "not a mapping\n", "[unfinished\n"])
def test_malformed_context_refuses_new_candidate_writes(workspace, context):
    path = workspace.root / "model/corpus-context.yaml"
    path.write_text(context)
    before = {p.relative_to(workspace.root): p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}
    with pytest.raises((InputError, ToolError, YamlLoadError)):
        begin(workspace)
    assert before == {p.relative_to(workspace.root): p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}


def test_current_admission_checks_head_after_status(workspace, monkeypatch):
    from continuous_assurance.model_workspace import checkout

    original = checkout.run_git
    def move_commit(*args, **kwargs):
        result = original(*args, **kwargs)
        if args[2] == "status":
            git(workspace.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "--allow-empty", "-qm", "Concurrent source movement")
        return result
    monkeypatch.setattr(checkout, "run_git", move_commit)
    with pytest.raises(InputError) as refused:
        begin(workspace)
    assert refused.value.code == "corpus.source-revision-invalid"
    assert "HEAD does not match" in str(refused.value)


@pytest.mark.parametrize("mode", ["attached", "detached", "dirty", "unborn", "non-git"])
def test_full_directory_construction_and_boundary_count(workspace, monkeypatch, mode, capsys):
    import shutil
    from continuous_assurance.model_workspace import checkout
    from continuous_assurance.model_lifecycle.workspace import GROUPS
    from continuous_assurance.model_lifecycle.progress import progress
    from agent_tools.model_lifecycle.maintenance import plan

    source = workspace.source
    binding = load_yaml(workspace.root / "model/source.yaml")
    binding["binding"].pop("target_commit")
    if mode == "detached":
        git(source, "checkout", "--detach", workspace.commit)
        binding["binding"].pop("branch")
    elif mode == "dirty":
        (source / "main.py").write_text("dirty source\n")
    elif mode in {"unborn", "non-git"}:
        shutil.rmtree(source / ".git")
        if mode == "unborn":
            git(source, "init", "-qb", "main")
        else:
            binding["binding"].pop("branch")
    observed = checkout.observe_checkout(source)
    if observed.get("dirty"):
        with pytest.raises(InputError) as refusal:
            checkout.admit_source(observed)
        assert refusal.value.code == "lifecycle.dirty-consent-required"
    origin = checkout.admit_source(observed, accept_dirty=True)
    binding["binding"]["construction_source"] = origin
    write(workspace.root / "model/source.yaml", binding)
    checks = []
    status = checkout.checkout_status
    def count(*args):
        checks.append(1)
        return status(*args)
    monkeypatch.setattr(checkout, "checkout_status", count)
    for group in (*GROUPS, "reconciliation"):
        tool, attempt = begin(workspace, group)
        assert progress(tool.state)["state"] == "incomplete"
        tool.write_semantic_record(attempt, HANDOFF)
        tool.refresh_inventory(attempt, workspace.policy)
        tool.checkpoint(attempt, action="Complete the current group.")
        if group == GROUPS[0] and mode in {"dirty", "non-git"}:
            import json
            from agent_tools.__main__ import main
            assert main(["lifecycle", "validate", "--source-root", str(source), "--model-directory", str(workspace.root),
                         "--exclusive", "--attempt", attempt]) == 0
            assert json.loads(capsys.readouterr().out)["outcome"] == "pass-with-source-limitation"
        result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass",
            "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"], "action": "Complete."})
        assert result["outcome"] == "complete", load_yaml(workspace.root / "validation.yaml")
        assert ("completion" in tool.state["attempt"]["completion"]) == (group == "reconciliation")
    state = progress(tool.state)
    assert state["state"] == "complete"
    assert len(checks) == (0 if mode == "non-git" else 6)
    if mode in {"attached", "detached"}:
        assert state["baseline"] == workspace.commit
    else:
        assert "baseline" not in state
        with pytest.raises(ToolError) as refusal:
            plan(tool, workspace.commit)
        assert refusal.value.code == "lifecycle.baseline-missing"


def test_separate_first_entry_requests_consent_if_prepared_clean_files_changed(workspace):
    from continuous_assurance.model_workspace.checkout import observe_checkout

    path = workspace.root / "model/source.yaml"
    source = load_yaml(path)
    source["binding"].pop("target_commit")
    source["binding"]["construction_source"] = observe_checkout(workspace.source)
    write(path, source)
    (workspace.source / "main.py").write_text("uncommitted edits\n")
    with pytest.raises(InputError) as refused:
        begin(workspace)
    assert refused.value.code == "lifecycle.dirty-consent-required"
    assert not (workspace.root / "state.yaml").exists() and load_yaml(path) == source
    tool, _ = begin(workspace, accept_dirty=True)
    accepted = {**observe_checkout(workspace.source), "dirty_consent": True}
    assert load_yaml(path)["binding"]["construction_source"] == accepted
    assert tool.state["attempt"]["entry"]["checkout"] == accepted
    assert "target_commit" not in tool.workspace.binding


def test_interrupted_source_change_requires_rebuild_even_after_restoration(workspace):
    from continuous_assurance.model_lifecycle.progress import progress

    tool, attempt = begin(workspace)
    assert progress(tool.state)["resume_attempt"] == attempt
    with pytest.raises(ToolError) as refused:
        begin(workspace, "maintenance")
    assert refused.value.code == "lifecycle.unfinished-operation"
    source = workspace.source / "main.py"
    original = source.read_bytes()
    source.write_text("source change\n")
    with pytest.raises(ToolError) as changed:
        begin(workspace, resume=attempt)
    assert changed.value.code == "lifecycle.source-changed"
    source.write_bytes(original)
    with pytest.raises(ToolError) as refused:
        begin(workspace, resume=attempt)
    assert refused.value.code == "lifecycle.rebuild-required"
    state = progress(load_yaml(workspace.root / "state.yaml"))
    assert state["state"] == "rebuild-required" and state["phase"] == "state-and-subsystem"


@pytest.mark.parametrize("category", ["other", "production-source"])
def test_refresh_and_queries_share_completeness_for_group_overrides(workspace, capsys, category):
    import json
    from agent_tools.cli import main

    (workspace.source / "README.md").write_text("Classified explicitly for this fixture\n")
    git(workspace.source, "add", "README.md")
    git(workspace.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Add notes")
    source = load_yaml(workspace.root / "model/source.yaml")
    source["binding"]["target_commit"] = git(workspace.source, "rev-parse", "HEAD")
    write(workspace.root / "model/source.yaml", source)
    policy = deepcopy(workspace.policy)
    policy["file_groups"].append({"paths": ["README.md"], "kind": "regular-file", "category": category,
        "classification_basis": "Explicit fixture classification", "selection": "excluded", "selection_reason": "Excluded by common policy"})
    policy["group_selection"] = [{"groups": ["architecture"], "paths": ["README.md"], "selection": "included",
                                  "selection_reason": "Architecture requires this evidence"}]
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    refreshed = tool.refresh_inventory(attempt, policy)
    complete = category == "production-source"
    assert refreshed["enumeration_complete"] is complete
    assert load_yaml(workspace.root / "source-inventory.yaml")["enumeration_complete"] is complete
    assert {e["code"] for e in refreshed["diagnostics"]} == (set() if complete else {"ineligible-inclusion"})
    for group in (None, "architecture", "state-and-subsystem"):
        args = ["lifecycle", "inventory-query", "--source-root", str(workspace.source), "--view", "summary"]
        if group:
            args.extend(["--group", group])
        assert main(args) == 0
        output = capsys.readouterr()
        assert not output.err
        result = json.loads(output.out)
        assert result["enumeration_verified"]
        assert result["enumeration_complete"] is (complete or group == "state-and-subsystem")
    checked, _ = tool.validate(attempt)
    record_check = checked["checks"]["records"]
    assert record_check["outcome"] == ("pass" if complete else "fail")
    assert "inventory-basis-stale" not in {e["code"] for e in record_check["diagnostics"]}
    if not complete:
        assert any(e["code"] == "inventory-incomplete" and "architecture" in e["detail"] for e in record_check["diagnostics"])


@pytest.mark.parametrize("cause,expected", [
    ("validation", "Required checks block completion: records"),
    ("decision", "requested completion outcome is incomplete"),
    ("self-review", "semantic self-review is fail"),
])
def test_blocked_finish_keeps_checkpoint_action_and_records_cause(workspace, cause, expected):
    from continuous_assurance.model_lifecycle.progress import progress

    complete(workspace)
    tool, attempt = begin(workspace, "architecture")
    content = HANDOFF.replace("## Validation", "## Missing validation") if cause == "validation" else HANDOFF
    tool.write_semantic_record(attempt, content)
    tool.refresh_inventory(attempt, workspace.policy)
    recovery = "Examine cancellation and preserve the pending recovery question."
    tool.checkpoint(attempt, action=recovery)
    phases = deepcopy(tool.state["phases"])
    decision = {"outcome": "incomplete" if cause == "decision" else "complete",
                "self_review": "fail" if cause == "self-review" else "pass", "action": "Continue with the next authorized group.",
                "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]}
    result = tool.finish(attempt, decision=decision)
    assert result["outcome"] == "failed" and result["action"] == recovery
    assert tool.state == load_yaml(workspace.root / "state.yaml")
    assert tool.state["phases"] == phases
    assert progress(tool.state)["next_action"] == recovery
    diagnostic = tool.state["last_invocation"]["diagnostics"][0]
    assert diagnostic["code"] == "lifecycle.completion-blocked" and expected in diagnostic["detail"]
    resumed, _ = begin(workspace, "architecture", resume=attempt)
    assert progress(resumed.state)["next_action"] == recovery
    updated = "Retain cancellation work and repair its validation account."
    resumed.fail(attempt, action=updated)
    assert progress(resumed.state)["next_action"] == updated
    assert resumed.state["last_invocation"]["diagnostics"] == [{"code": "lifecycle.interrupted", "detail": updated}]


def test_checkpoint_captures_candidate_and_records_before_resume(workspace):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    context_path = workspace.root / "model/corpus-context.yaml"
    context = load_yaml(context_path)
    context["modeled_system"][0]["title"] = "Checkpointed fixture title"
    write(context_path, context)
    recovery = "Examine cancellation next."
    tool.checkpoint(attempt, action=recovery)
    assert tool.state["attempt"]["checkpoint"] == tool.basis()
    resumed, _ = begin(workspace, resume=attempt)
    assert resumed.state["attempt"]["action"] == recovery
    resumed.write_semantic_record(attempt, HANDOFF + "\nAn edit after the saved checkpoint.\n")
    later, _ = begin(workspace, resume=attempt)
    assert later.state["attempt"]["action"] == recovery + " Re-examine edits made since the last saved progress."


def test_checkpoint_refuses_changed_modeler_resources_before_saving_progress(workspace, tmp_path):
    import shutil

    local = tmp_path / "modeler"
    shutil.copytree(TOOLING / "modelers/compact", local)
    tool = Lifecycle(workspace.source, exclusive=True, modeler_root=local)
    producer, method = {"id": "author"}, {"id": "compact/state-and-subsystem"}
    attempt = tool.begin("state-and-subsystem", producer=producer, method=method)["attempt"]
    tool.write_semantic_record(attempt, HANDOFF)
    tool.checkpoint(attempt, action="Preserve the pending modeling question.")
    before = deepcopy(tool.state)
    saved = (workspace.root / "state.yaml").read_bytes()
    instruction = next((local / "methodology").rglob("*.md"))
    instruction.write_text(instruction.read_text() + "\nChanged local instructions.\n")

    # Each CLI invocation reloads the attempt; checkpoint must not absorb the
    # changed resources and thereby make later resume or validation accept them.
    current = Lifecycle(workspace.source, exclusive=True, modeler_root=local)
    with pytest.raises(ToolError) as refused:
        current.checkpoint(attempt, action="Continue under the changed method.")
    assert refused.value.code == "lifecycle.update-required"
    assert current.state == before and (workspace.root / "state.yaml").read_bytes() == saved
    for operation in ("resume", "validate"):
        current = Lifecycle(workspace.source, exclusive=True, modeler_root=local)
        with pytest.raises(ToolError) as refused:
            if operation == "resume":
                current.begin("state-and-subsystem", producer=producer, method=method, resume=attempt)
            else:
                current.validate(attempt)
        assert refused.value.code == "lifecycle.update-required"
        assert current.state["attempt"] == before["attempt"]


@pytest.mark.parametrize("refusal", ["binding-drift", "phase-prerequisite", "phase-record-drift"])
def test_reconciliation_refusals_preserve_recovery_action(workspace, monkeypatch, refusal):
    complete(workspace)
    tool, attempt = begin(workspace, "reconciliation")
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    recovery = "Finish the bounded reconciliation and keep its pending questions."
    tool.checkpoint(attempt, action=recovery)
    if refusal == "binding-drift":
        original = tool._observe
        def changed_storage(*args, **kwargs):
            return {**original(*args, **kwargs), "model_storage": "changed after checks"}
        monkeypatch.setattr(tool, "_observe", changed_storage)
    else:
        original = tool.validate
        def changed_phase(identity):
            result = original(identity)
            phase = tool.state["phases"]["state-and-subsystem"]
            if refusal == "phase-prerequisite":
                phase["decision"]["outcome"] = "incomplete"
            else:
                path = workspace.root / phase["record"]
                path.write_text(path.read_text() + "\nChanged after checks.\n")
            return result
        monkeypatch.setattr(tool, "validate", changed_phase)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Begin independent review.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]})
    assert result["outcome"] == "failed" and result["action"] == recovery
    assert tool.state["attempt"]["action"] == recovery
    assert tool.state["last_invocation"]["diagnostics"][0]["code"] == "lifecycle." + refusal


@pytest.mark.parametrize("action", ["Review a\x85b.py next.", "Review café and 東京; retain \u2028 exactly."])
def test_checkpoint_round_trips_unicode_recovery_actions(workspace, action):
    tool, attempt = begin(workspace)
    tool.checkpoint(attempt, action=action)
    assert load_yaml(workspace.root / "state.yaml")["attempt"]["action"] == action
    assert Lifecycle(workspace.source).state["attempt"]["action"] == action


def test_lifecycle_rejects_an_attempt_outcome_that_no_operation_produces(workspace):
    begin(workspace)
    path = workspace.root / "state.yaml"
    state = load_yaml(path)
    state["attempt"]["outcome"] = "blocked"
    write(path, state)
    before = path.read_bytes()
    with pytest.raises(ToolError) as failure:
        Lifecycle(workspace.source)
    assert failure.value.code == "lifecycle.invalid-record"
    assert path.read_bytes() == before


@pytest.mark.parametrize("options,code", [
    ({"policy": "policy"}, "lifecycle.policy-not-applicable"),
    ({"recovery": "Restore the retained source."}, "lifecycle.recovery-requires-resume"),
])
def test_begin_rejects_inapplicable_controls_before_mutation(workspace, options, code):
    tool = Lifecycle(workspace.source, exclusive=True)
    before = deepcopy(tool.state)
    files = {path.relative_to(workspace.root): path.read_bytes()
             for path in workspace.root.rglob("*") if path.is_file()}
    options = {key: workspace.policy if value == "policy" else value for key, value in options.items()}
    with pytest.raises(ToolError) as failure:
        tool.begin("state-and-subsystem", producer={"id": "author"}, method={"id": "compact"}, **options)
    assert failure.value.code == code
    assert tool.state == before
    assert {path.relative_to(workspace.root): path.read_bytes()
            for path in workspace.root.rglob("*") if path.is_file()} == files


def test_validation_rejects_an_invalid_response_budget_before_writing(workspace, capsys):
    import json
    from agent_tools.cli import main

    _, attempt = begin(workspace)
    state = (workspace.root / "state.yaml").read_bytes()
    assert main(["lifecycle", "validate", "--source-root", str(workspace.source), "--attempt", attempt,
                 "--exclusive", "--max-bytes", "0"]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "invalid-budget"
    assert (workspace.root / "state.yaml").read_bytes() == state
    assert not (workspace.root / "validation.yaml").exists()


def test_validation_summary_and_diagnostic_pages_bound_skipped_and_diagnostic_pages(workspace, capsys, monkeypatch):
    import json
    from agent_tools.cli import main

    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    skipped = ["source:remote-evidence-" + str(index) for index in range(60)]
    diagnostics = [{"code": "unsupported-immutable-source-verification", "detail": item, "severity": "warning"}
                   for item in skipped]
    monkeypatch.setattr(lifecycle.records, "check", lambda *a, **k: {
        "outcome": "incomplete", "coverage": "partial", "skipped": list(skipped), "diagnostics": list(diagnostics)})
    roots = ["--source-root", str(workspace.source)]
    assert main(["lifecycle", "validate", *roots, "--attempt", attempt, "--exclusive", "--max-bytes", "1024"]) == 2
    output = capsys.readouterr()
    assert not output.err and len(output.out.encode()) <= 1024
    summary = json.loads(output.out)
    expected = {"outcome": "incomplete", "coverage": "partial", "diagnostic_count": len(diagnostics), "skipped_count": len(skipped)}
    assert summary["checks"]["records"] == expected
    arguments = ["lifecycle", "diagnostics", *roots, "--limit", "10000", "--max-bytes", "12000"]
    entries, cursor, first_cursor = [], None, None
    pages = 0
    for _ in range(len(diagnostics) + len(skipped)):
        assert main([*arguments, *(["--cursor", cursor] if cursor else [])]) == 0
        output = capsys.readouterr()
        assert not output.err and len(output.out.encode()) <= 12000
        page = json.loads(output.out)
        assert page["checks"]["records"] == expected and page["total"] == len(diagnostics) + len(skipped)
        entries.extend(page["entries"])
        pages += 1
        if page["complete"]:
            assert page["next_cursor"] is None
            break
        cursor = page["next_cursor"]
        first_cursor = first_cursor or cursor
    else:
        pytest.fail("The diagnostic pages did not finish")
    assert pages > 1
    assert [entry for entry in entries if entry["kind"] == "diagnostic"] == [
        {**diagnostic, "check": "records", "kind": "diagnostic"} for diagnostic in diagnostics]
    assert [entry["item"] for entry in entries if entry["kind"] == "skipped"] == skipped
    report = load_yaml(workspace.root / "validation.yaml")
    report["checks"]["records"]["skipped"][-1] = "source:changed-after-first-page"
    write(workspace.root / "validation.yaml", report)
    assert main([*arguments, "--cursor", first_cursor]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "invalid-cursor"


def test_working_files_completion_reports_only_blocking_checks(workspace):
    source_path = workspace.root / "model/source.yaml"
    source = load_yaml(source_path)
    del source["binding"]["target_commit"]
    write(source_path, source)
    tool, attempt = begin(workspace, local=True)
    tool.write_semantic_record(attempt, HANDOFF.replace("## Validation", "## Missing validation"))
    tool.refresh_inventory(attempt, workspace.policy)
    recovery = "Repair the handoff validation account."
    tool.checkpoint(attempt, action=recovery)
    decision = {"outcome": "complete", "self_review": "pass", "action": "Continue downstream.",
                "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]}
    result = tool.finish(attempt, decision=decision)
    assert result["outcome"] == "failed" and result["action"] == recovery
    diagnostic = tool.state["last_invocation"]["diagnostics"][0]
    assert diagnostic == {"code": "lifecycle.completion-blocked", "detail":
        "Required checks block completion: records. Read validation.yaml for diagnostics and skipped checks."}
    checks = load_yaml(workspace.root / "validation.yaml")["checks"]
    assert checks["source"]["outcome"] == "incomplete" and checks["source"]["skipped"] == ["committed-source"]
    tool.write_semantic_record(attempt, HANDOFF)
    assert tool.finish(attempt, decision=decision)["outcome"] == "complete"
    assert "current_qualification" not in load_yaml(workspace.root / "validation.yaml")


def test_unverified_cached_check_cannot_skip_model_validation(workspace, monkeypatch):
    from continuous_assurance.model_lifecycle import local_validation

    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    value, _ = tool.validate(attempt)
    assert value["checks"]["model"]["outcome"] == "pass"
    receipt = local_validation._path(tool.workspace, "model-check", create=False)
    receipt.unlink()
    monkeypatch.setattr(lifecycle, "build_loaded_sources", lambda *a, **k: SimpleNamespace(validation_result={
        "outcome": "fail", "coverage": "complete", "diagnostics": [{"code": "fixture.policy-failed", "message": "Actual failure", "severity": "error"}], "execution": {}}))
    value, _ = tool.validate(attempt)
    assert value["checks"]["model"]["outcome"] == "fail"
    assert not receipt.exists()


def test_explicit_verification_establishes_provenance_without_model_writes(workspace):
    from agent_tools.model_lifecycle.local_verification import verify
    from continuous_assurance.model_lifecycle import local_validation
    from continuous_assurance.model_lifecycle.authority import verify_recorded

    tool, _ = complete(workspace)
    local_validation._path(tool.workspace, "qualification", create=False).unlink()
    before = {p: p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}
    with pytest.raises(InputError) as refused:
        verify_recorded(tool.workspace, tool._loaded())
    assert refused.value.code == "lifecycle.local-validation-unverified"
    assert verify(tool)["verification"] == "locally-verified"
    verify_recorded(tool.workspace, tool._loaded())
    assert before == {p: p.read_bytes() for p in before}


@pytest.mark.parametrize("failed_check", ["model", "records"])
def test_failed_explicit_verification_cannot_create_local_authority(workspace, monkeypatch, failed_check):
    from agent_tools.model_lifecycle.local_verification import verify
    from continuous_assurance.model_lifecycle import local_validation

    tool, _ = complete(workspace)
    receipt = local_validation._path(tool.workspace, "qualification", create=False)
    receipt.unlink()
    failure = {"outcome": "fail", "coverage": "complete", "skipped": [],
               "diagnostics": [{"code": "fixture.failed-check", "detail": "The imported claim is false."}]}
    monkeypatch.setattr(tool, "_model_check" if failed_check == "model" else "_record_check", lambda *a, **k: failure)
    with pytest.raises(ToolError) as refused:
        verify(tool)
    assert refused.value.code == "lifecycle.local-validation-failed"
    assert "fixture.failed-check" in refused.value.detail
    assert not receipt.exists()


def test_baseline_claim_needs_its_own_local_provenance(workspace):
    from agent_tools.model_lifecycle.maintenance import _planning_baseline
    from continuous_assurance.model_lifecycle.workspace import GROUPS

    for group in (*GROUPS, "reconciliation"):
        tool, _ = complete(workspace, group)
    assert _planning_baseline(tool) == tool.state["last_success"]
    tool.state["last_success"]["authors"].append("forged-author")
    with pytest.raises(InputError) as refused:
        _planning_baseline(tool)
    assert refused.value.code == "lifecycle.local-validation-unverified"


def test_explicit_verification_requires_exclusive_access_without_model_writes(workspace, capsys):
    import json
    from agent_tools.cli import main
    from continuous_assurance.model_lifecycle import local_validation

    tool, _ = complete(workspace)
    receipt = local_validation._path(tool.workspace, "qualification", create=False)
    receipt.unlink()
    before = {p: p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}
    assert main(["lifecycle", "verify-local", "--source-root", str(workspace.source)]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err)["error"]["code"] == "lifecycle.exclusive-access-required"
    assert not receipt.exists()
    assert before == {p: p.read_bytes() for p in before}


def test_explicit_verification_binds_the_complete_baseline_to_current_source(workspace):
    from agent_tools.model_lifecycle.local_verification import verify
    from agent_tools.model_lifecycle.maintenance import _planning_baseline
    from continuous_assurance.model_lifecycle import local_validation
    from continuous_assurance.model_lifecycle.receipts import records_receipt
    from continuous_assurance.model_lifecycle.workspace import GROUPS

    for group in (*GROUPS, "reconciliation"):
        tool, _ = complete(workspace, group)
    original = deepcopy(tool.state)
    for purpose in ("qualification", "baseline"):
        local_validation._path(tool.workspace, purpose, create=False).unlink()
    assert verify(tool)["baseline_verified"] is True
    assert _planning_baseline(tool) == original["last_success"]

    # Reuse the completed fixture; each fault starts from identical model records.
    for fault in ("commit", "repository", "record-set", "coverage", "missing-phase", "narrow-reconciliation", "observation"):
        state = deepcopy(original)
        baseline = state["last_success"]
        if fault in {"commit", "repository"}:
            baseline["source_revision"][fault] = "f" * 40 if fault == "commit" else "repo:other"
        elif fault == "record-set":
            paths = [p for p in baseline["receipt"]["basis"]["records"]["paths"] if p != "source-inventory.yaml"]
            baseline["receipt"]["basis"]["records"] = records_receipt(tool.workspace, paths=paths)
        elif fault == "coverage":
            baseline["coverage"].remove("construction/domain/handoff.md")
        elif fault == "missing-phase":
            del state["phases"]["domain"]
        elif fault == "narrow-reconciliation":
            state["phases"]["reconciliation"]["groups"] = [GROUPS[0]]
        else:
            baseline["receipt"]["completion"]["observed_commit"] = "f" * 40
        write(workspace.root / "state.yaml", state)
        tool = Lifecycle(workspace.source, exclusive=True)
        for purpose in ("qualification", "baseline"):
            local_validation._path(tool.workspace, purpose, create=False).unlink(missing_ok=True)
        before = {p: p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}
        assert verify(tool)["baseline_verified"] is False, fault
        with pytest.raises(InputError) as refused:
            _planning_baseline(tool)
        assert refused.value.code == "lifecycle.local-validation-unverified", fault
        assert before == {p: p.read_bytes() for p in before}, fault


def test_explicit_baseline_records_receive_fresh_content_checks(workspace):
    tool, _ = complete(workspace)
    path = workspace.root / "maintenance.md"
    path.write_text(HANDOFF)
    assert tool._record_check(tool.state["attempt"], tool.basis(), extra_records=("maintenance.md",))["outcome"] == "pass"
    path.write_text("# Invalid retained maintenance record\n")
    result = tool._record_check(tool.state["attempt"], tool.basis(), extra_records=("maintenance.md",))
    assert result["outcome"] == "fail"
    assert any(d["code"] == "invalid-handoff-sections" and d["path"] == "maintenance.md"
               for d in result["diagnostics"])


@pytest.mark.parametrize("failure", ["unsafe-store", "receipt-write"])
def test_unavailable_model_check_cache_runs_checks_and_reports_warning(workspace, monkeypatch, request, failure):
    from continuous_assurance.model_lifecycle import local_validation

    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    tool.validate(attempt)
    calls = []
    def checked(*args, **kwargs):
        calls.append(True)
        return SimpleNamespace(validation_result={"outcome": "pass", "coverage": "complete", "diagnostics": [], "execution": {}})
    monkeypatch.setattr(lifecycle, "build_loaded_sources", checked)
    if failure == "unsafe-store":
        directory = local_validation._path(tool.workspace, "model-check", create=False).parent
        request.addfinalizer(lambda: directory.chmod(0o700))
        directory.chmod(0o755)
    else:
        local_validation._path(tool.workspace, "model-check", create=False).unlink()
        def denied(*args, **kwargs):
            raise OSError("injected private publication failure")
        monkeypatch.setattr(local_validation, "atomic_write", denied)
    value, _ = tool.validate(attempt)
    assert calls == [True]
    assert value["checks"]["model"]["outcome"] == "pass"
    warning, = value["checks"]["model"]["diagnostics"]
    assert (warning["code"], warning["severity"]) == ("lifecycle.local-authority-unavailable", "warning")
    assert tool.state == load_yaml(workspace.root / "state.yaml")
    assert tool.state["attempt"]["outcome"] == "in-progress"


@pytest.mark.parametrize("failure", ["unsafe-store", "receipt-write"])
def test_private_authority_failure_cannot_publish_completion(workspace, monkeypatch, failure):
    tool, attempt = begin(workspace)
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, workspace.policy)
    decision = {"outcome": "complete", "self_review": "pass", "action": "Continue downstream.",
                "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"]}
    before = {p: p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}
    with monkeypatch.context() as fault:
        if failure == "unsafe-store":
            from tests.lifecycle_test_support import private_receipts
            private_receipts(fault, workspace.root / "private-state")
        else:
            remember = lifecycle.remember_validation
            def interrupted(workspace, purpose, value):
                if purpose == "qualification":
                    raise InputError("lifecycle.local-authority-unavailable", "injected private publication failure")
                return remember(workspace, purpose, value)
            fault.setattr(lifecycle, "remember_validation", interrupted)
        with pytest.raises(InputError) as refused:
            tool.finish(attempt, decision=decision)
        assert refused.value.code == "lifecycle.local-authority-unavailable"
        if failure == "unsafe-store":
            assert before == {p: p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}
        assert tool.state == load_yaml(workspace.root / "state.yaml")
        assert tool.state["attempt"]["outcome"] == "in-progress"
        assert not tool.state.get("phases")
    assert tool.finish(attempt, decision=decision)["outcome"] == "complete"
    from continuous_assurance.model_lifecycle.authority import verify_recorded
    verify_recorded(tool.workspace, tool._loaded())


def test_first_construction_accepts_the_selected_directory_spelling_alias(tmp_path):
    from agent_tools.model_lifecycle.construction import begin_construction

    source, model = tmp_path / "source", tmp_path / "ExternalModel"
    source.mkdir()
    (source / "main.py").write_text("pass\n")
    model.mkdir()
    alias = model.with_name("externalmodel")
    if not alias.exists() or not alias.samefile(model):
        pytest.skip("Filesystem does not alias case spellings")
    result = begin_construction(source, producer="author", exclusive=True, source_scope=".",
        modeler="compact", corpus_id="corpus:fixture", namespace="fixture", system_id="fixture:system",
        repository_id="repo:fixture", tooling_root=TOOLING, model_directory=alias,
        )
    assert result["started"]["attempt"]
    assert (model / "state.yaml").exists()


def test_adding_to_a_directory_binding_preserves_its_earlier_coverage():
    from continuous_assurance.model_workspace.scope import areas, extend, roots

    storage = {"responsibility": "Store volumes", "paths": ["storage"]}
    scope, added = extend("runtime", {"areas": [storage]})
    assert added == [storage] and roots(scope) == ("runtime", "storage")
    assert areas("runtime")[0] in scope["areas"]
    expanded, added = extend(scope, {"areas": [{"responsibility": "Store volumes", "paths": ["tests/storage"]}]})
    assert added == [{"responsibility": "Store volumes", "paths": ["tests/storage"]}]
    assert roots(expanded) == ("runtime", "storage", "tests/storage")
    assert extend(expanded, {"areas": [storage]}) == (expanded, [])
