"""Qualify lifecycle admission, baseline analysis, and evidence with the Compact modeler.

Integration cases use the shipped Parcel Desk model, real policies, and disposable
Git source. Job Runner's workflow-level test separately owns discovery and phase
boundary acceptance; these cases do not simulate semantic authoring. Design Explorer and MCP own their application admission suites and share the producer
fixture with these lifecycle checks. Receipt-limit cases use minimal files and real
readers without policy execution. Named-scope cases also exercise clone-wide model
selection, interrupted expansion, and recovery from a linked worktree.
"""
from copy import deepcopy
from pathlib import Path
import shutil

import pytest

from tools.yaml_loader import load_yaml
from agent_tools.construction.context import TOOLING
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from agent_tools.model_lifecycle.maintenance import plan
from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.corpus_snapshots.validation import validate_snapshot
from continuous_assurance.repository_files import InputError
from continuous_assurance.model_lifecycle.workspace import GROUPS
from tests.lifecycle_test_support import HANDOFF, write, git, finish_group
from tests.lifecycle_test_support import ready_model as ready_model


@pytest.mark.parametrize("declared,remote", [
    ("https://github.com/fixture/source.git/", "git@github.com:fixture/source.git"),
    ("https://github.com/fixture/source", "git@github.com:/fixture/source.git"),
])
def test_recorded_reader_accepts_equivalent_repository_urls(ready_model, declared, remote):
    model = ready_model
    path = model.root / "model/source.yaml"
    source = load_yaml(path)
    source["repository"][0]["url"] = declared
    write(path, source)
    git(model.source, "remote", "add", "origin", remote)
    finish_group(model, "state-and-subsystem")
    assert read_workspace(WorkspaceSelection.load(model.source, tooling_root=TOOLING)).snapshot is not None


def test_recorded_snapshot_reports_unusable_source_capture_without_decoding_it(ready_model, monkeypatch):
    from continuous_assurance.corpus_snapshots import validation

    model = ready_model
    finish_group(model, "state-and-subsystem")
    result = read_workspace(WorkspaceSelection.load(model.source, tooling_root=TOOLING))
    assert result.qualification["method"] == "recorded-model-lifecycle"
    assert validate_snapshot(result.snapshot.to_payload(), tooling_root=TOOLING) == []
    decode = validation.load_yaml_bytes

    def usable_bytes(content):
        assert isinstance(content, bytes), "An unusable capture must not reach the YAML reader"
        return decode(content)

    monkeypatch.setattr(validation, "load_yaml_bytes", usable_bytes)
    for hazard in ("missing", "malformed"):
        payload = result.snapshot.to_payload()
        index = next(i for i, item in enumerate(payload["content"])
                     if item["source"]["path"] == "model/source.yaml")
        if hazard == "missing":
            payload["content"].pop(index)
        else:
            payload["content"][index]["bytes"] = "not base64"
        faults = validate_snapshot(payload, tooling_root=TOOLING)
        assert any(item["code"] == "corpus.snapshot-input-invalid"
                   and item.get("pointer", "").startswith("/content") for item in faults), (hazard, faults)
        assert any(item.get("pointer") == "/qualification/validation" for item in faults), (hazard, faults)


@pytest.mark.parametrize("checkout_change", [
    "metadata", "ignored-created", "ignored-removed", "proposal-cache",
    "submodule-removed", "submodule-initialized",
])
def test_baseline_plan_finds_changed_file_evidence_and_new_membership(ready_model, checkout_change):
    import os
    from agent_tools.model_lifecycle import review

    model = ready_model
    (model.source / ".git/info/exclude").write_text("ignored.py\n__pycache__/\n.pytest_cache/\ndeps/\n")
    model.policy["prune"] = [{"directories": ["deps"], "reason": "Dependency cache"}]
    target_policy = deepcopy(model.policy)
    ignored = ["ignored.py", "__pycache__/desk.pyc", ".pytest_cache/result", "deps/cache"]
    if checkout_change == "proposal-cache":
        from agent_tools.inventory_proposals import proposal
        cache = model.source / "__pycache__/desk.cpython-312.pyc"
        cache.parent.mkdir()
        cache.write_bytes(b"Interpreter cache")
        model.policy = proposal(Lifecycle(model.source))
    elif checkout_change.startswith("submodule-"):
        from tests.lifecycle_test_support import commit_submodule
        commit_submodule(model.source, model.source.parent / "library")
        declaration = load_yaml(model.root / "model/source.yaml")
        declaration["binding"]["target_commit"] = git(model.source, "rev-parse", "HEAD")
        write(model.root / "model/source.yaml", declaration)
        if checkout_change == "submodule-initialized":
            git(model.source, "submodule", "deinit", "--force", "--all")
    if checkout_change == "ignored-removed":
        for name in ignored:
            path = model.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Local cache\n")
    for group in (*GROUPS, "reconciliation"):
        tool = finish_group(model, group)
    baseline = deepcopy(tool.state["last_success"])
    inventory_bytes = (model.root / "source-inventory.yaml").read_bytes()
    os.utime(model.source / "desk.py", ns=(1, 1))
    if checkout_change == "ignored-created":
        for name in ignored:
            path = model.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Local cache\n")
    elif checkout_change == "ignored-removed":
        (model.source / "ignored.py").unlink()
        for name in ("__pycache__", ".pytest_cache", "deps"):
            shutil.rmtree(model.source / name)
    elif checkout_change == "proposal-cache":
        shutil.rmtree(model.source / "__pycache__")
    elif checkout_change == "submodule-removed":
        git(model.source, "submodule", "deinit", "--force", "--all")
    elif checkout_change == "submodule-initialized":
        git(model.source, "-c", "protocol.file.allow=always", "submodule", "update", "--init")
    started = tool.begin("review", producer={"id": "independent", "independence": "Separate test context"},
                         method={"id": "compact/review"})
    attempt, basis = started["attempt"], started["review_basis"]
    cells = ["Aggregate", "independent", basis["candidate"], basis["scope"], basis["resources"],
             basis["independence"], "current", "Bounded assessment"]
    content = HANDOFF + "\nReview identity: metadata-review\nSupersedes: none\n"
    content += "| " + " | ".join(review.COLUMNS) + " |\n| " + " | ".join(["---"] * 8) + " |\n"
    content += "| " + " | ".join(cells) + " |\n"
    tool.write_semantic_record(attempt, content)
    validation, _ = tool.validate(attempt)
    assert "inventory-basis-stale" not in {d["code"] for check in validation["checks"].values() for d in check.get("diagnostics", [])}
    tool.refresh_inventory(attempt, model.policy)
    result = tool.finish(attempt, decision={"outcome": "complete", "self_review": "pass", "action": "Review complete.",
        "producer": tool.state["attempt"]["producer"], "method": tool.state["attempt"]["method"],
        "review_identity": "metadata-review"})
    assert result["outcome"] == "complete", load_yaml(model.root / "validation.yaml")
    assert (model.root / "source-inventory.yaml").read_bytes() == inventory_bytes
    assert plan(Lifecycle(model.source))["analysis_complete"]
    # The committed fixture binding identifies the baseline without a construction checkout.
    assert "construction_source" not in tool.workspace.binding
    git(model.source, "checkout", "--detach")
    (model.source / "ignored.py").write_text("ignored local content\n")
    (model.source / "new.py").write_text("def added(): return 1\n")
    (model.source / "desk.py").write_text((model.source / "desk.py").read_text() + "\n# New source subject\n")
    git(model.source, "add", "desk.py", "new.py")
    git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Changed source")
    target = git(model.source, "rev-parse", "HEAD")
    # The proposal names B's files exactly; T's policy also accounts for new.py.
    impact = plan(Lifecycle(model.source), policy=target_policy)
    assert impact["basis"]["target"] == target
    assert impact["analysis_complete"]
    entries = {e["path"]: e for e in impact["entries"]}
    assert "ignored.py" not in entries
    assert entries["desk.py"]["consumers"]
    assert "new.py" in entries and entries["new.py"]["membership"]
    assert entries["new.py"]["discovery_required"]
    maintenance = Lifecycle(model.source, exclusive=True)
    attempt = maintenance.begin("maintenance", producer={"id": "maintainer"}, method={"id": "compact/maintenance"},
                                target=target, policy=target_policy)["attempt"]
    assert maintenance.workspace.binding == {"repository": baseline["source_revision"]["repository"],
                                              "scope": ".", "target_commit": target}
    assert maintenance.state["attempt"]["entry"]["branch"] is None
    assert maintenance.state["last_success"] == baseline
    with pytest.raises(InputError):
        read_workspace(WorkspaceSelection.load(model.source, tooling_root=TOOLING))
    (model.root / "maintenance.md").write_text(HANDOFF + "\nCurrent amendment: discovery of new.py is pending.\n")
    maintenance.checkpoint(attempt, action="Examine the new subject and changed consumers before completion.")
    maintenance.fail(attempt, action="Retain the new subject obligation for the next executor.")
    assert load_yaml(model.root / "state.yaml")["last_success"] == baseline


@pytest.mark.parametrize("policy_case,code", [
    ("changed", "lifecycle.policy-plan-mismatch"), ("invalid", "invalid-shared-inventory"),
])
def test_maintenance_resume_checks_a_supplied_policy_before_admission(ready_model, policy_case, code):
    from agent_tools.errors import ToolError

    model = ready_model
    for group in (*GROUPS, "reconciliation"):
        finish_group(model, group)
    tool = Lifecycle(model.source, exclusive=True)
    options = {"producer": {"id": "author"}, "method": {"id": "compact/maintenance"}}
    attempt = tool.begin("maintenance", policy=model.policy, **options)["attempt"]
    before = deepcopy(tool.state)
    policy = deepcopy(model.policy) if policy_case == "changed" else {}
    if policy_case == "changed":
        policy["file_groups"][0]["selection_reason"] = "A different maintenance policy."
    with pytest.raises(ToolError, match=code):
        tool.begin("maintenance", resume=attempt, policy=policy, **options)
    assert tool.state["attempt"] == before["attempt"]
    assert tool.state["last_success"] == before["last_success"]
    assert tool.state == load_yaml(model.root / "state.yaml")
    for supplied in ({"policy": model.policy}, {}):
        assert tool.begin("maintenance", resume=attempt, **supplied, **options)["outcome"] == "in-progress"
        assert tool.state["attempt"]["maintenance_basis"] == before["attempt"]["maintenance_basis"]


def test_maintenance_plan_rechecks_baseline_without_publishing_partial_results(ready_model, monkeypatch):
    from agent_tools.errors import ToolError

    model = ready_model
    for group in (*GROUPS, "reconciliation"):
        finish_group(model, group)
    tool = Lifecycle(model.source)
    before_state = deepcopy(tool.state)
    before_files = {p.relative_to(model.root): p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    capture = tool.basis
    for boundary in (1, 2):
        calls = []
        with monkeypatch.context() as fault:
            def changed(*args, **kwargs):
                basis = capture(*args, **kwargs)
                calls.append(basis)
                if len(calls) == boundary:
                    return {**basis, "candidate": "f" * 64}
                return basis
            fault.setattr(tool, "basis", changed)
            with pytest.raises(ToolError, match="lifecycle.baseline-drift"):
                plan(tool)
        assert len(calls) == boundary
        assert tool.state == before_state
        assert {p.relative_to(model.root): p.read_bytes() for p in model.root.rglob("*") if p.is_file()} == before_files
    assert plan(tool)["entries"] == []


def test_maintenance_begin_rechecks_records_after_reusing_its_entry_capture(ready_model, monkeypatch):
    from agent_tools.errors import ToolError
    from agent_tools.model_lifecycle import maintenance

    model = ready_model
    for group in (*GROUPS, "reconciliation"):
        finish_group(model, group)
    tool = Lifecycle(model.source, exclusive=True)
    before = deepcopy(tool.state)
    files = {p.relative_to(model.root): p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    record = model.root / before["phases"][GROUPS[0]]["record"]
    saved = record.read_bytes()
    options = {"producer": {"id": "author"}, "method": {"id": "compact/maintenance"}}
    with monkeypatch.context() as fault:
        def change_before_planning(tool, target, **captured):
            assert captured["basis"] and captured["loaded"] and captured["observation"]
            record.write_bytes(saved + b"\nChanged after maintenance entry capture.\n")
            return plan(tool, target, **captured)
        fault.setattr(maintenance, "plan", change_before_planning)
        with pytest.raises(ToolError, match="lifecycle.baseline-drift"):
            tool.begin("maintenance", **options)
    assert tool.state["attempt"] == before["attempt"]
    assert tool.state["phases"] == before["phases"]
    assert tool.state["last_success"] == before["last_success"]
    assert tool.state["last_invocation"]["outcome"] == "refused"
    assert tool.state == load_yaml(model.root / "state.yaml")
    record.write_bytes(saved)
    after = {p.relative_to(model.root): p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    assert {p: data for p, data in after.items() if p != Path("state.yaml")} == {
        p: data for p, data in files.items() if p != Path("state.yaml")}
    assert tool.begin("maintenance", **options)["outcome"] == "in-progress"


@pytest.mark.parametrize("spelling", ["case", "unicode"])
def test_git_spelling_survives_proposal_reference_and_maintenance(ready_model, spelling):
    from agent_tools.inventory_proposals import proposal

    model = ready_model
    if spelling == "case":
        disk_name, git_name = "Desk.py", "desk.py"
        if not (model.source / disk_name).exists():
            pytest.skip("Requires case-insensitive filesystem")
        (model.source / "desk.py").rename(model.source / disk_name)
    else:
        disk_name, git_name = "cafe\u0301.py", "caf\u00e9.py"
        (model.source / "desk.py").rename(model.source / disk_name)
        if not (model.source / git_name).exists():
            pytest.skip("Requires normalization-insensitive filesystem")
        git(model.source, "config", "core.precomposeUnicode", "true")
        git(model.source, "add", "-A", "--", "desk.py", disk_name)
        git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Unicode source")
        declaration = load_yaml(model.root / "model/source.yaml")
        declaration["binding"]["target_commit"] = git(model.source, "rev-parse", "HEAD")
        write(model.root / "model/source.yaml", declaration)
    model.policy = proposal(Lifecycle(model.source))
    assert {p for group in model.policy["file_groups"] for p in group["paths"]} == {git_name}
    for group in (*GROUPS, "reconciliation"):
        finish_group(model, group, reference_path=disk_name if group == GROUPS[0] else None)
    references = load_yaml(model.root / "model/source-references.yaml")["source_reference"]
    assert {ref["path"] for ref in references} == {git_name}
    source = model.source / disk_name
    source.write_text(source.read_text() + "\n# Changed source\n")
    git(model.source, "add", git_name)
    git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Change aliased source")
    impact = plan(Lifecycle(model.source))
    assert impact["analysis_complete"]
    entries = {entry["path"]: entry for entry in impact["entries"]}
    assert entries[git_name]["consumers"]
    assert set(entries) == {git_name}


def test_committed_reference_validation_rejects_a_persisted_spelling_alias(ready_model):
    model = ready_model
    if not (model.source / "Desk.py").exists():
        pytest.skip("Requires case-insensitive filesystem")
    path = model.root / "model/source-references.yaml"
    references = load_yaml(path)
    for reference in references["source_reference"]:
        reference["path"] = "Desk.py"
    write(path, references)
    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.begin("state-and-subsystem", producer={"id": "author"},
                         method={"id": "compact/state-and-subsystem"})["attempt"]
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, model.policy)
    validation, _ = tool.validate(attempt)
    assert "source-spelling-mismatch" in {d["code"] for d in validation["checks"]["records"]["diagnostics"]}


def test_failed_replacement_keeps_previous_snapshot_and_compact_evidence(ready_model):
    from continuous_assurance.corpus_runtime import SnapshotStore, SnapshotLoadError
    model = ready_model
    finish_group(model, "state-and-subsystem")
    class RecordedStore(SnapshotStore):
        def _build_candidate(self, source, key, on_stage):
            return read_workspace(source, on_stage=on_stage)
    store = RecordedStore(workspace=WorkspaceSelection.load(model.source, tooling_root=TOOLING), tooling_root=TOOLING)
    first = store.load()
    evidence = first.to_payload()
    (model.root / "validation.yaml").write_text("broken: receipt\n")
    with pytest.raises(SnapshotLoadError):
        store.reload()
    assert store.load() is first and store.load().to_payload() == evidence


@pytest.mark.parametrize("damage", ["rename", "delete", "shorten", "symlink"])
def test_source_citation_damage_is_actionable_without_silent_retargeting(ready_model, damage):
    from agent_tools.model_lifecycle import records
    model = ready_model
    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.begin("state-and-subsystem", producer={"id": "author"}, method={"id": "compact/state-and-subsystem"})["attempt"]
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, model.policy)
    original = load_yaml(model.root / "model/source-references.yaml")
    path = model.source / "desk.py"
    if damage == "rename":
        path.rename(model.source / "renamed.py")
    elif damage == "delete":
        path.unlink()
    elif damage == "shorten":
        path.write_text("short\n")
    else:
        path.rename(model.source / "original.py")
        path.symlink_to("original.py")
    observation = {"outcome": "unavailable", "repository": "repo:fixture", "invocation": attempt}
    expansions = {g: tool.expand_inventory(model.policy, observation, tool.basis()["resources"], g) for g in GROUPS}
    checked = records.check(tool.workspace, tool.state, expansions, operation="state-and-subsystem")
    assert checked["outcome"] == "fail"
    assert len([d for d in checked["diagnostics"] if d.get("path", "").startswith("model/")]) > 1
    assert load_yaml(model.root / "model/source-references.yaml") == original


def test_group_specific_citation_eligibility_and_unsupported_external_evidence(ready_model):
    from agent_tools.model_lifecycle import records
    model = ready_model
    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.begin("state-and-subsystem", producer={"id": "author"}, method={"id": "compact/state-and-subsystem"})["attempt"]
    tool.write_semantic_record(attempt, HANDOFF)
    model.policy["file_groups"][0]["category"] = "test-source"
    model.policy["group_selection"] = [{"groups": ["architecture"], "directories": ["."],
        "selection": "excluded", "selection_reason": "Explicit Architecture source profile excludes these checks"}]
    tool.refresh_inventory(attempt, model.policy)
    value = load_yaml(model.root / "source-inventory.yaml")
    expansions = {g: tool.expand_inventory(value, tool._observe(model.commit), tool.basis()["resources"], g) for g in GROUPS}
    checked = records.check(tool.workspace, tool.state, expansions, operation="state-and-subsystem")
    source_errors = [d for d in checked["diagnostics"] if d.get("path", "").startswith("model/")]
    assert source_errors and all("architecture/" in d["path"] for d in source_errors)
    model.policy.pop("group_selection")
    decision = "Restore the common source profile and recheck Architecture support."
    tool.write_semantic_record(attempt, HANDOFF + "\n" + decision)
    tool.refresh_inventory(attempt, model.policy, decision=decision)
    catalogue = load_yaml(model.root / "model/source-references.yaml")
    ref = catalogue["source_reference"][0]
    for key in ("source", "repository", "path", "lines"):
        ref.pop(key, None)
    ref.update(uri="https://example.invalid/external/blob/" + "a" * 40 + "/source.py#L1-L2", revision="a" * 40)
    write(model.root / "model/source-references.yaml", catalogue)
    tool._loaded()
    value = load_yaml(model.root / "source-inventory.yaml")
    expansions = {g: tool.expand_inventory(value, tool._observe(model.commit), tool.basis()["resources"], g) for g in GROUPS}
    checked = records.check(tool.workspace, tool.state, expansions, operation="state-and-subsystem")
    assert checked["coverage"] == "partial" and any(s.startswith("source:") for s in checked["skipped"])


def test_collection_keeps_unfinished_consumers_and_removes_only_unused_anchors(ready_model):
    from agent_tools.model_lifecycle import references
    model = ready_model
    finish_group(model, "state-and-subsystem")
    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.begin("architecture", producer={"id": "author"}, method={"id": "compact/architecture"})["attempt"]
    tool.write_semantic_record(attempt, HANDOFF + "\nUnfinished support: parcel-desk:reserved\n")
    for identity in ("parcel-desk:unused", "parcel-desk:reserved"):
        references.update(tool, attempt, path="desk.py", identity=identity)
    tool.refresh_inventory(attempt, model.policy)
    result = references.update(tool, attempt, collect=True)
    assert result["removed"] == ["parcel-desk:unused"]
    retained = {r["id"] for r in load_yaml(model.root / "model/source-references.yaml")["source_reference"]}
    assert "parcel-desk:reserved" in retained and "parcel-desk:book" in retained


@pytest.mark.parametrize(("start", "end", "identity", "expected"), [
    (None, None, None, "parcel-desk:evidence/ref-3073cd8594456053"),
    (1, 2, None, "parcel-desk:evidence/ref-8e5017af08f3992e"),
    (2, 2, None, "parcel-desk:evidence/fa99c940b715115f"),
    (1, 2, "parcel-desk:chosen-evidence", "parcel-desk:chosen-evidence"),
], ids=["digit-leading-file", "digit-leading-range", "letter-leading-range", "explicit-identity"])
def test_evidence_ids_accept_whole_files_and_ranges_without_churning_valid_ids(
    ready_model, start, end, identity, expected,
):
    from agent_tools.model_lifecycle import references
    model = ready_model
    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.begin("state-and-subsystem", producer={"id": "author"},
        method={"id": "compact/state-and-subsystem"})["attempt"]
    before = load_yaml(model.root / "model/source-references.yaml")["source_reference"]
    for _ in range(2):
        result = references.update(tool, attempt, path="desk.py", start=start, end=end, identity=identity)
        assert result["source_reference"] == expected
    anchors = load_yaml(model.root / "model/source-references.yaml")["source_reference"]
    assert len(anchors) == len(before) + 1
    assert all(anchor in anchors for anchor in before)
    anchor = next(anchor for anchor in anchors if anchor["id"] == expected)
    assert anchor["path"] == "desk.py"
    assert anchor.get("lines") == ({"start": start, "end": end} if start is not None else None)


def test_committed_inventory_batches_siblings_without_entering_pruned_trees(tmp_path):
    from agent_tools.git_changes import Comparison
    from agent_tools.model_lifecycle.maintenance import committed_entries
    source = tmp_path / "repository"
    source.mkdir()
    git(source, "init", "-qb", "main")
    for n in range(12):
        directory = source / f"src/part-{n}"
        directory.mkdir(parents=True)
        (directory / "code.py").write_text("source\n")
    (source / "src/vendor/nested").mkdir(parents=True)
    (source / "src/vendor/nested/ignored.py").write_text("vendor\n")
    (source / "src/.factory/nested").mkdir(parents=True)
    (source / "src/.factory/nested/ignored.py").write_text("hidden\n")
    (source / "src/.editorconfig").write_text("root = true\n")
    git(source, "add", ".")
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source")
    commit = git(source, "rev-parse", "HEAD")
    comparison = Comparison.bind(repository_path=source, repository="repo:fixture", baseline=commit, target=commit, root="src")
    original = comparison.git.read
    calls = []
    def counted(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)
    comparison.git.read = counted
    entries = committed_entries(comparison, {"prune": [{"directories": ["src/vendor"], "reason": "Dependency"}]})
    assert len(calls) == 2
    assert all("src/vendor/" not in call for call in calls)
    assert all("src/.factory/" not in call for call in calls)
    assert {e["path"] for e in entries} == {"vendor", ".factory", ".editorconfig", *(f"part-{n}/code.py" for n in range(12))}
    assert next(e for e in entries if e["path"] == "vendor")["boundary"] == "pruned"
    comparison.root = "src/.factory/nested"
    calls.clear()
    assert committed_entries(comparison, {}) == [{"path": ".", "kind": "directory", "boundary": "pruned",
        "detail": "Hidden directory; excluded from source inventory."}]
    assert not calls


@pytest.mark.parametrize("name", ["corpus-context.yaml", "source.yaml", "source-references.yaml", "model"])
def test_lifecycle_metadata_readers_agree_about_symlinks(ready_model, name):
    from continuous_assurance.model_lifecycle import LifecycleWorkspace
    from continuous_assurance.model_workspace import prepare_workspace

    model = ready_model
    context = load_yaml(model.root / "model/corpus-context.yaml")
    source = load_yaml(model.root / "model/source.yaml")
    selected = WorkspaceSelection.load(model.source, tooling_root=TOOLING)
    path = model.root / "model" if name == "model" else model.root / "model" / name
    target = path.with_name("original-" + name)
    path.rename(target)
    path.symlink_to(target.name, target_is_directory=name == "model")
    consumers = (
        lambda: WorkspaceSelection.load(model.source, tooling_root=TOOLING),
        lambda: LifecycleWorkspace.load(model.source, tooling=TOOLING),
        lambda: prepare_workspace(model.source, source_scope=".", modeler="compact", tooling_root=TOOLING,
                                  corpus_id=context["corpus"], namespace=context["namespace"], system_id=context["system"],
                                  repository_id=source["binding"]["repository"]),
        lambda: read_workspace(selected),
    )
    for consume in consumers:
        with pytest.raises(InputError) as refused:
            consume()
        assert refused.value.code == "lifecycle.metadata-symlink"
        assert "symlink" in str(refused.value) and "Rebuild" not in str(refused.value)
    inspected = read_workspace(selected, inspection=True)
    assert inspected.snapshot is None
    assert "lifecycle.metadata-symlink" in {d["code"] for d in inspected.loading_diagnostics}
    assert path.is_symlink()


@pytest.mark.parametrize("fault", ["dangling-link", "unreadable-directory"])
def test_lifecycle_receipt_traversal_failures_are_coded(ready_model, monkeypatch, fault):
    import os

    model = ready_model
    finish_group(model, "state-and-subsystem")
    selected = WorkspaceSelection.load(model.source, tooling_root=TOOLING)
    if fault == "dangling-link":
        (model.root / "model/scratch.txt").symlink_to("missing.txt")
    else:
        blocked = model.root / "model/scratch"
        blocked.mkdir()
        scan = os.scandir
        def denied(path):
            if (os.path.samestat(os.fstat(path), blocked.stat()) if isinstance(path, int) else Path(path) == blocked):
                raise PermissionError("unreadable model directory")
            return scan(path)
        monkeypatch.setattr(os, "scandir", denied)
    with pytest.raises(InputError) as refused:
        read_workspace(selected)
    assert refused.value.code == "lifecycle.capture-incomplete"
    inspected = read_workspace(selected, inspection=True)
    assert "lifecycle.capture-incomplete" in {d["code"] for d in inspected.loading_diagnostics}


@pytest.mark.parametrize("inspection", [False, True])
@pytest.mark.parametrize("boundary", ["entry", "completion"])
def test_lifecycle_selection_changes_use_admission_diagnostics(ready_model, monkeypatch, inspection, boundary):
    from continuous_assurance.corpus_runtime import lifecycle as reader

    model = ready_model
    if boundary == "completion":
        finish_group(model, "state-and-subsystem")
    selected = WorkspaceSelection.load(model.source, tooling_root=TOOLING)
    def change():
        path = model.root / "model/corpus-context.yaml"
        context = load_yaml(path)
        write(path, {**context, "corpus": "corpus:changed"})
    if boundary == "entry":
        change()
    else:
        verify = reader.verify_unchanged
        def changed(*args, **kwargs):
            verify(*args, **kwargs)
            change()
        monkeypatch.setattr(reader, "verify_unchanged", changed)
    if inspection:
        result = read_workspace(selected, inspection=True)
        assert result.snapshot is None
        assert "corpus.input-selection-invalid" in {d["code"] for d in result.loading_diagnostics}
    else:
        with pytest.raises(InputError) as refused:
            read_workspace(selected)
        assert refused.value.code == "corpus.input-selection-invalid"


def test_real_local_verification_rechecks_a_completed_import_without_rewriting_it(ready_model, tmp_path, monkeypatch):
    import json
    import subprocess
    import sys

    model = ready_model
    finish_group(model, "state-and-subsystem")
    from continuous_assurance.model_workspace import associate_model
    profile = tmp_path / "fresh-operator"
    profile.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(profile))
    associate_model(model.source, model.root, tooling_root=TOOLING)
    selection = WorkspaceSelection.load(model.source, tooling_root=TOOLING)
    with pytest.raises(InputError) as refused:
        read_workspace(selection)
    assert refused.value.code == "lifecycle.local-validation-unverified"
    before = {p: p.read_bytes() for p in model.root.rglob("*") if p.is_file()}
    verified = subprocess.run([sys.executable, "-I", "-m", "continuous_assurance", "modeler", "lifecycle",
        "verify-local", "--source-root", str(model.source), "--exclusive"], capture_output=True, text=True, timeout=60)
    assert verified.returncode == 0, verified.stderr
    result = json.loads(verified.stdout)
    assert result["outcome"] == "pass" and result["model_records_changed"] is False
    assert read_workspace(selection).qualification is not None
    assert before == {p: p.read_bytes() for p in before}


def test_receipts_include_nonmarkdown_bytes_and_share_limits_across_roots(tmp_path):
    from continuous_assurance.model_lifecycle.receipt_capture import tree_captures
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits, InputError

    for name in ('one', 'two'):
        root = tmp_path / name
        root.mkdir()
        (root / 'opaque.bin').write_bytes(b'1234')
    budget = CaptureBudget(CaptureLimits(file_bytes=4, total_bytes=7, members=20))
    assert tree_captures(tmp_path / 'one', 'r:one', budget=budget)[0].content == b'1234'
    with pytest.raises(InputError, match='byte limit') as fault:
        tree_captures(tmp_path / 'two', 'r:two', budget=budget)
    assert fault.value.code == 'lifecycle.capture-incomplete'
    with (tmp_path / 'one/opaque.bin').open('wb') as stream:
        stream.truncate(512 * 1024 * 1024)
    with pytest.raises(InputError, match='byte limit') as fault:
        tree_captures(tmp_path / 'one', 'r:one')
    assert fault.value.code == 'lifecycle.capture-incomplete'


@pytest.mark.parametrize("git_source", [False, True], ids=["explicit-non-git", "personal-clone"])
def test_focused_preparation_and_inventory_skip_unselected_siblings(tmp_path, capsys, monkeypatch, git_source):
    import json
    from agent_tools import files
    from agent_tools.errors import ToolError
    from agent_tools.inventory_proposals import proposal
    from agent_tools.model_lifecycle import references
    from continuous_assurance.cli import main

    source = tmp_path / "example"
    for path in ("src/runtime/start.py", "tests/start_test.py", "src/scheduler/queue.py", "tests/queue_test.py"):
        member = source / path
        member.parent.mkdir(parents=True, exist_ok=True)
        member.write_text("def run(): pass\n")
    coverage = {"areas": [{"responsibility": "Start containers", "paths": ["src/runtime", "tests/start_test.py"]}]}
    declaration = tmp_path / "scope.yaml"
    arguments = ["modeler", "workspace", "prepare", "--source-directory", str(source), "--scope-file", str(declaration),
                 "--modeler", "compact", "--corpus-id", "corpus:example", "--namespace", "example", "--system-id",
                 "example:system", "--repository-id", "repo:example", "--begin-construction", "author", "--exclusive"]
    (source / "linked").symlink_to(source / "src/runtime", target_is_directory=True)
    if git_source:
        git(source, "init", "-qb", "main")
        git(source, "add", ".")
        git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Source")
    else:
        arguments.extend(["--model-directory", str(tmp_path / "explicit-model")])
    for invalid in ({"areas": [{"responsibility": "Broken", "paths": ["linked/start.py"]}]}, {"areas": []}, {"areas": [{"responsibility": "Broken", "paths": ["src/missing"]}]},
                    {"areas": [{"responsibility": "Broken", "paths": [".assurance"]}]},
                    {"areas": coverage["areas"] * 2}):
        write(declaration, invalid)
        assert main(arguments, tooling_root=TOOLING) == 1
        assert json.loads(capsys.readouterr().out)["diagnostics"][0]["code"] == "corpus.modeling-scope-invalid"
        assert not (source / ".assurance").exists()
    write(declaration, coverage)
    assert main(arguments, tooling_root=TOOLING) == 0
    ready = json.loads(capsys.readouterr().out)
    assert ready["source"]["root"] == coverage
    from continuous_assurance.contract_validation.schemas import validate_payload
    assert not validate_payload(TOOLING, "workspace-preparation", ready)
    assert not (source / ".assurance").exists()
    tool = Lifecycle(source, exclusive=True, model_directory=None if git_source else Path(ready["model_root"]))
    assert tool.workspace.binding["scope"] == tool.state["attempt"]["scope"] == coverage
    with pytest.raises(ToolError, match="lifecycle.scope-decision-required"):
        tool.begin("architecture", producer={"id": "author"}, method={"id": "compact/architecture"}, additions=coverage)
    traversed = []
    directory_entries = files._directory_entries

    def observe_directory(path, descriptor):
        traversed.append(path.relative_to(source).as_posix())
        yield from directory_entries(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", observe_directory)
    draft = proposal(tool)
    assert {p for rule in draft["file_groups"] for p in rule["paths"]} == {"src/runtime/start.py", "tests/start_test.py"}
    assert traversed == ["src/runtime"]
    with pytest.raises(ToolError, match="source-outside-boundary"):
        references.update(tool, ready["started"]["attempt"], path="src/scheduler/queue.py")
    assert references.update(tool, ready["started"]["attempt"], path="tests/start_test.py")["source_reference"]


@pytest.mark.parametrize("selection,excluded", [("Storage", False), ("ignored", False), ("storage", True)])
def test_maintenance_rejects_uncommitted_or_ineligible_additions_before_ownership(ready_model, selection, excluded):
    from agent_tools.errors import ToolError

    model = ready_model
    (model.source / "storage").mkdir()
    (model.source / "storage/save.py").write_text("def save(): pass\n")
    (model.source / "ignored").mkdir()
    (model.source / "ignored/cache.py").write_text("cache = True\n")
    (model.source / ".git/info/exclude").write_text("ignored/\n")
    git(model.source, "add", "storage")
    git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Storage")
    source_record = model.root / "model/source.yaml"
    source = load_yaml(source_record)
    source["binding"].update(scope={"areas": [{"responsibility": "Receive parcels", "paths": ["desk.py"]}]},
                             target_commit=git(model.source, "rev-parse", "HEAD"))
    write(source_record, source)
    for group in (*GROUPS, "reconciliation"):
        finish_group(model, group)
    tool = Lifecycle(model.source, exclusive=True)
    additions = {"areas": [{"responsibility": "Store parcels", "paths": [selection]}]}
    policy = deepcopy(model.policy)
    if excluded:
        policy["prune"] = [{"directories": ["storage"], "reason": "Operator excluded storage"}]
    before = source_record.read_bytes()
    prior = deepcopy(tool.state)
    for operation in (lambda: plan(tool, additions=additions, policy=policy),
                      lambda: tool.begin("maintenance", producer={"id": "author"}, method={"id": "compact/maintenance"},
                                         additions=additions, policy=policy)):
        with pytest.raises((InputError, ToolError)) as failure:
            operation()
        assert failure.value.code == "corpus.modeling-scope-invalid"
        assert source_record.read_bytes() == before
        assert tool.state["attempt"] == prior["attempt"]
        assert tool.state["last_success"] == prior["last_success"]


def test_named_maintenance_changes_treat_brackets_as_literal_paths(tmp_path):
    from agent_tools.git_changes import Comparison
    from agent_tools.model_lifecycle.maintenance import _source_changes, committed_entries

    git(tmp_path, "init", "-qb", "main")
    for directory in ("app/[slug]", "app/s"):
        path = tmp_path / directory / "page.py"
        path.parent.mkdir(parents=True)
        path.write_text("initial\n")
    git(tmp_path, "add", "app")
    identity = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    git(tmp_path, *identity, "commit", "-qm", "Initial")
    baseline = git(tmp_path, "rev-parse", "HEAD")
    for path in tmp_path.glob("app/*/page.py"):
        path.write_text("changed\n")
    git(tmp_path, *identity, "commit", "-am", "Changed")
    target = git(tmp_path, "rev-parse", "HEAD")
    scope = {"areas": [{"responsibility": "Serve pages", "paths": ["app/[slug]"]}]}
    comparison = Comparison.bind(repository_path=tmp_path, repository="repo:fixture", baseline=baseline, target=target)
    assert set(_source_changes(comparison, target, scope)) == {"app/[slug]/page.py"}
    assert [entry["path"] for entry in committed_entries(comparison, {}, commit=target, scope=scope)] == ["app/[slug]/page.py"]


def test_maintenance_adds_same_revision_responsibilities_and_preserves_baseline(ready_model, tmp_path, capsys, monkeypatch):
    import json
    from agent_tools.errors import ToolError
    from agent_tools.model_lifecycle.local_verification import verify
    from continuous_assurance.cli import main
    from continuous_assurance.model_workspace.scope import extend

    model = ready_model
    source_record = model.root / "model/source.yaml"
    initial = {"areas": [{"responsibility": "Receive parcels", "paths": ["desk.py"]}]}
    additions = {"areas": [{"responsibility": "Store parcels", "paths": ["desk.py", "storage"]}]}
    combined, _ = extend(initial, additions)
    for path in ("storage/save.py", "scheduler/queue.py"):
        member = model.source / path
        member.parent.mkdir()
        member.write_text("def run(): pass\n")
    identity = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    git(model.source, "add", "storage", "scheduler")
    git(model.source, *identity, "commit", "-qm", "Add fixture components")
    source = load_yaml(source_record)
    source["binding"].update(scope=initial, target_commit=git(model.source, "rev-parse", "HEAD"))
    write(source_record, source)
    for group in (*GROUPS, "reconciliation"):
        finish_group(model, group)
    baseline = load_yaml(model.root / "state.yaml")["last_success"]
    assert baseline["scope"] == initial
    # Maintenance and recovery use another worktree of the same clone. The
    # expanded model and durable attempt must remain visible from both roots.
    main_source = model.source
    feature = tmp_path / "maintenance-worktree"
    git(main_source, "worktree", "add", "-qb", "scope-expansion", str(feature))
    model.source = feature
    from continuous_assurance.model_workspace.registry import selected
    assert selected(main_source).model == selected(feature).model == model.root
    assert selected(main_source).clone_id == selected(feature).clone_id
    # Sharing the model does not transfer private validation authority between
    # worktrees. Verify the unchanged baseline in the invoking worktree first.
    with pytest.raises(InputError) as unverified:
        plan(Lifecycle(feature))
    assert unverified.value.code == "lifecycle.local-validation-unverified"
    assert verify(Lifecycle(feature, exclusive=True))["baseline_verified"]
    declaration = tmp_path / "addition.yaml"
    write(declaration, additions)
    policy_file = tmp_path / "policy.yaml"
    proposed_policy = deepcopy(model.policy)
    proposed_policy["file_groups"][0].pop("directories")
    proposed_policy["file_groups"][0]["paths"] = ["desk.py", "storage/save.py"]
    write(policy_file, proposed_policy)
    prefix = ["modeler", "lifecycle"]
    common = ["--source-root", str(model.source)]
    cursor_args, rows, consumer_counts = [], {}, {}
    while True:
        assert main([*prefix, "maintenance-plan", *common, "--add-scope", str(declaration), "--policy", str(policy_file), *cursor_args], tooling_root=TOOLING) == 0
        impact = json.loads(capsys.readouterr().out)
        assert impact["basis"]["baseline"] == impact["basis"]["target"]
        assert impact["scope"] == combined
        for entry in impact["entries"]:
            path = entry["path"]
            assert entry.get("consumer_offset", 0) == consumer_counts.get(path, 0)
            consumer_counts[path] = consumer_counts.get(path, 0) + len(entry["consumers"])
            rows[path] = entry
        if impact["complete"]:
            break
        cursor_args = ["--cursor", impact["next_cursor"]]
    assert cursor_args
    assert set(rows) == {"desk.py", "storage/save.py"}
    assert rows["desk.py"]["scope_additions"] == ["Store parcels"] and not rows["desk.py"]["changes"]
    assert rows["storage/save.py"]["membership"]
    begin_args = [*prefix, "begin", *common, "--operation", "maintenance", "--producer", "maintainer", "--exclusive", "--policy", str(policy_file)]
    write_record = Lifecycle._write

    def interrupt_binding(tool, path, value, schema=None):
        if path == "model/source.yaml":
            raise OSError("Interrupted before publishing the candidate binding.")
        return write_record(tool, path, value, schema)

    with monkeypatch.context() as interrupted:
        interrupted.setattr(Lifecycle, "_write", interrupt_binding)
        assert main([*begin_args, "--add-scope", str(declaration)], tooling_root=TOOLING) == 2
        assert json.loads(capsys.readouterr().err)["error"]["code"] == "io-error"
    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.state["attempt"]["id"]
    assert tool.workspace.binding["scope"] == initial and tool.state["attempt"]["scope"] == combined
    with pytest.raises(ToolError, match="lifecycle.scope-decision-required"):
        tool.validate(attempt)
    original_source = source_record.read_bytes()
    altered = load_yaml(source_record)
    altered["binding"]["scope"] = "."
    write(source_record, altered)
    assert main([*begin_args, "--resume", attempt], tooling_root=TOOLING) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "lifecycle.binding-drift"
    source_record.write_bytes(original_source)
    publish_state = Lifecycle._publish_state

    def interrupt_checkpoint(tool, state):
        if state["attempt"]["checkpoint"]["candidate"] != tool.state["attempt"]["checkpoint"]["candidate"]:
            raise OSError("Interrupted after binding publication before the checkpoint.")
        return publish_state(tool, state)

    with monkeypatch.context() as interrupted:
        interrupted.setattr(Lifecycle, "_publish_state", interrupt_checkpoint)
        assert main([*begin_args, "--resume", attempt], tooling_root=TOOLING) == 2
        assert json.loads(capsys.readouterr().err)["error"]["code"] == "io-error"
    tool = Lifecycle(model.source, exclusive=True)
    assert tool.workspace.binding["scope"] == combined
    assert main([*begin_args, "--resume", attempt], tooling_root=TOOLING) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "lifecycle.checkpoint-drift"
    recovery = "Verified the expanded binding. Inspect storage and shared desk behavior before completion."
    tool.write_semantic_record(attempt, HANDOFF + "\n" + recovery + "\n")
    assert main([*begin_args, "--resume", attempt, "--recovery", recovery], tooling_root=TOOLING) == 0
    assert json.loads(capsys.readouterr().out)["attempt"] == attempt
    tool = Lifecycle(model.source, exclusive=True)
    assert tool.workspace.binding["scope"] == combined
    assert tool.state["last_success"] == baseline
    assert main([*prefix, "progress", *common], tooling_root=TOOLING) == 0
    progress = json.loads(capsys.readouterr().out)
    assert progress["qualified_scope"] == initial and progress["pending_scope"] == combined
    options = {"producer": {"id": "maintainer"}, "method": {"id": "compact/maintenance"}}
    tool.write_semantic_record(attempt, HANDOFF + "\nStore parcels is pending.\n")
    with pytest.raises(ToolError, match="lifecycle.scope-examination-missing"):
        tool._check_maintenance(tool.state["attempt"])
    tool.checkpoint(attempt, action="Inspect storage and shared desk behavior.")
    tool.fail(attempt, action="Continue the same examination.")
    with pytest.raises(ToolError, match="lifecycle.scope-decision-required"):
        tool.begin("maintenance", resume=attempt, additions=initial, **options)
    tool.begin("maintenance", resume=attempt, **options)
    policy_decision = "Include the approved storage paths and examine their responsibilities."
    tool.write_semantic_record(attempt, HANDOFF + "\n" + policy_decision + "\n")
    tool.refresh_inventory(attempt, proposed_policy, decision=policy_decision)
    with pytest.raises(ToolError, match="lifecycle.scope-examination-missing"):
        tool._check_maintenance(tool.state["attempt"])
    examination = "### Scope additions\n\n| Attempt | Responsibility | Path | Status |\n| --- | --- | --- | --- |\n"
    examination += f"| {attempt} | Store parcels | desk.py | examined |\n| {attempt} | Store parcels | storage | examined |\n"
    tool.write_semantic_record(attempt, HANDOFF.replace("## Validation", examination + "\n## Validation")
                               + "\nStore parcels was examined in storage/save.py and desk.py.\n")
    decision = {"outcome": "complete", "self_review": "pass", "action": "Keep the expanded coverage.", **options}
    assert tool.finish(attempt, decision=decision)["outcome"] == "complete"
    assert tool.state["last_success"]["scope"] == combined and verify(tool)["baseline_verified"]
    main_tool = Lifecycle(main_source)
    assert main_tool.workspace.binding["scope"] == combined
    assert main_tool.state["last_success"] == tool.state["last_success"]
    assert not (main_source / ".assurance").exists() and not (feature / ".assurance").exists()
    repeated = plan(Lifecycle(model.source), additions=additions)
    assert not repeated["entries"] and "scope_additions" not in repeated["basis"]
    (model.source / "scheduler/queue.py").write_text("def queue(): pass\n")
    git(model.source, "add", "scheduler")
    git(model.source, *identity, "commit", "-qm", "Scheduler-only change")
    assert plan(Lifecycle(model.source))["entries"] == []
