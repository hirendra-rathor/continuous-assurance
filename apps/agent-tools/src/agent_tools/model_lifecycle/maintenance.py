"""Prove a baseline before edits and page aggregate source/membership/evidence impact.

The baseline model is captured while its bytes still match the successful receipt.
B's committed inventory uses tree reads pruned before descent, never checkout.
Agents retain the resulting live work obligations in maintenance.md before edits.
"""
from pathlib import PurePosixPath

from ..paths import load_yaml
from continuous_assurance.corpus_snapshots.preparation import prepare_loaded_graph
from continuous_assurance.corpus_snapshots.recorded import qualify_recorded_graph
from continuous_assurance.model_lifecycle.authority import exchange, passing
from continuous_assurance.model_lifecycle.local_validation import require_local_validation
from continuous_assurance.graph_access import GraphAccess, GraphQuery
from continuous_assurance.graph_access.models import EvidenceFileSelection
from continuous_assurance.model_lifecycle.workspace import GROUPS, UNFINISHED_OUTCOMES
from continuous_assurance.model_workspace.scope import check_committed_locations, check_locations, child_selection, contains, directory_root, extend, git_roots, named_scope
from continuous_assurance.model_workspace.checkout import observe_checkout
from continuous_assurance.model_lifecycle import records_receipt
from continuous_assurance.model_lifecycle.receipts import resource_key
from ..errors import ToolError
from ..git_changes import Comparison
from . import inventory
from .selectors import matches


def committed_entries(comparison, policy, *, commit=None, scope=None):
    """Batch each directory frontier without reading any pruned descendant tree."""
    scope = comparison.root if scope is None else scope
    root = directory_root(scope)
    children = child_selection(scope)
    pending, entries = [root], []
    commit = commit or comparison.baseline
    while pending:
        selected, pending = pending, []
        descend = []
        for directory in selected:
            reason = (inventory.HIDDEN_DIRECTORY_REASON if inventory.hidden_directory(directory) else
                      next((r["reason"] for r in policy.get("prune", []) if matches(r, directory)), None))
            relative = str(PurePosixPath(directory).relative_to(root))
            if reason:
                entries.append({"path": relative, "kind": "directory", "boundary": "pruned", "detail": reason})
            else:
                descend.append(directory)
        # A trailing slash asks ls-tree for immediate children. Batching siblings
        # avoids one process per directory while preserving pruning before descent.
        for start in range(0, len(descend), 128):
            batch = descend[start:start + 128]
            specs = []
            for parent in batch:
                if parent in children:
                    specs.extend(str(PurePosixPath(parent) / name) for name in sorted(children[parent]))
                elif parent != ".":
                    specs.append(parent + "/")
            paths = ("--", *specs) if specs else ()
            for entry in comparison.git.read("ls-tree", "-z", "--full-tree", commit, *paths).split(b"\0"):
                if not entry:
                    continue
                metadata, raw = entry.split(b"\t", 1)
                mode, kind, identity = metadata.decode().split()
                path = raw.decode("utf-8", errors="surrogateescape")
                relative = str(PurePosixPath(path).relative_to(root))
                if PurePosixPath(path).name == ".git":
                    entries.append({"path": relative, "kind": "directory", "boundary": "excluded-name"})
                elif kind == "tree":
                    pending.append(path)
                elif kind == "commit":
                    entries.append({"path": relative, "kind": "directory", "boundary": "repository"})
                else:
                    entries.append({"path": relative, "kind": "symlink" if mode == "120000" else "regular-file",
                                    "mode": mode, "object": identity})
                if len(entries) + len(pending) > comparison.git.limits.max_records:
                    raise ToolError("lifecycle.enumeration-limit", "Committed inventory exceeds the bounded entry count; select an explicit pruning policy or increase the analysis bound.")
    return sorted(entries, key=lambda entry: entry["path"])


def plan(tool, target=None, *, policy=None, additions=None, loaded=None, basis=None, observation=None):
    """Prove B, compute bounded impact, then recheck the source and baseline before returning."""
    baseline = _planning_baseline(tool)
    loaded, expected = _capture_baseline(tool, baseline, loaded, basis)
    target, observation = _planning_target(tool, target, observation)
    scope, added = baseline["scope"], []
    if additions is not None:
        scope, added = extend(scope, named_scope(additions, tool.workspace.tooling))
        paths = [path for area in added for path in area["paths"]]
        check_locations(tool.workspace.source, paths, model=tool.workspace.root)
        check_committed_locations(tool.workspace.source, paths, target)
    comparison = Comparison.bind(repository_path=tool.workspace.source, repository=tool.workspace.binding["repository"],
        baseline=baseline["source_revision"]["commit"], target=target, root=directory_root(scope), excludes=())
    old, policy, before, after = _membership_profiles(tool, baseline, comparison, target, policy, expected, observation, scope)
    entries = _source_changes(comparison, target, scope)
    if added:
        included = {e["path"] for group in after.values() for e in group["files"] if e["selection"] == "included"}
        for area in added:
            if not any(contains(area["paths"], path) for path in included):
                raise ToolError("corpus.modeling-scope-invalid",
                                f"The added coverage for {area['responsibility']!r} has no included committed files. Select eligible source and an inclusion policy before beginning maintenance.")
        for path in sorted(included):
            responsibilities = [area["responsibility"] for area in added if contains(area["paths"], path)]
            if responsibilities:
                entries.setdefault(path, {"changes": []})["scope_additions"] = responsibilities
    for path, changes in _membership_changes(before, after).items():
        entries.setdefault(path, {"changes": []})["membership"] = changes
    graph, snapshot_id = _baseline_graph(tool, baseline, loaded, expected)
    for path, entry in sorted(entries.items()):
        entry["path"] = path
        entry["consumers"] = _evidence_consumers(graph, snapshot_id, comparison.repository, path,
                                                comparison.git.limits.max_records)
        entry["discovery_required"] = "Inspect changed content and newly eligible scope for subjects absent from the model; prior membership or evidence matches do not establish examination."
    tool._observe(target)
    if tool.basis(paths=expected["records"]["paths"]) != expected:
        raise ToolError("lifecycle.baseline-drift", "The baseline changed during planning.")
    basis = {"baseline": comparison.baseline, "target": target, "candidate": expected["candidate"], "resources": resource_key(expected["resources"]),
             "old_policy": inventory.digest(inventory.policy(old)), "policy": inventory.digest(inventory.policy(policy))}
    if added:
        basis["scope_additions"] = {"areas": added}
    return {"basis": basis, "analysis_complete": True, "scope": scope, "entries": [entries[p] for p in sorted(entries)]}


def _planning_baseline(tool, *, require_local=True):
    if tool.state.get("source_change"):
        raise ToolError("lifecycle.rebuild-required", tool.state["source_change"])
    if tool.state.get("phases", {}).get("reconciliation", {}).get("applicability") == "stale":
        raise ToolError("lifecycle.baseline-missing", "Complete reconciliation before starting maintenance.")
    baseline = tool.state.get("last_success")
    attempt = tool.state.get("attempt", {})
    if attempt.get("outcome") in UNFINISHED_OUTCOMES | {"abandoned"}:
        raise ToolError("lifecycle.unfinished-operation", "Continue the retained maintenance work obligations; a partial candidate cannot stand in for B's model.")
    if (not baseline or not passing(baseline["receipt"]["checks"])
            or baseline["decision"]["outcome"] != "complete" or baseline["decision"]["self_review"] != "pass"):
        raise ToolError("lifecycle.baseline-missing", "Establish a whole-scope passing baseline before aggregate maintenance analysis.")
    if baseline["scope"] != tool.workspace.binding["scope"]:
        raise ToolError("lifecycle.scope-decision-required", "A scope change requires explicit reconstruction of the completion obligation.")
    if require_local:
        require_local_validation(tool.workspace, "baseline", baseline)
    return baseline


def _capture_baseline(tool, baseline, loaded, basis):
    expected = baseline["receipt"]["basis"]
    loaded = loaded or tool._loaded()
    present = ({**basis, "records": records_receipt(tool.workspace, paths=expected["records"]["paths"])}
               if basis is not None else tool.basis(loaded, paths=expected["records"]["paths"]))
    if present != expected:
        raise ToolError("lifecycle.baseline-drift", "The model, records or governing resources differ from the verified baseline. Use the matching model and modeler, or explicitly rebuild before planning.")
    return loaded, expected


def _planning_target(tool, target, observation):
    if observation is None:
        checkout = observe_checkout(tool.workspace.source)
        target = target or checkout.get("commit")
        if not target:
            raise ToolError("lifecycle.source-unverified", "Maintenance requires a clean Git checkout with a committed target.")
        observation = tool._observe(target, checkout=checkout)
    return target, observation


def _membership_profiles(tool, baseline, comparison, target, policy, expected, observation, scope):
    old = load_yaml(tool.workspace.root / "source-inventory.yaml")
    inventory.validate(old, scope=baseline["scope"], tooling=tool.workspace.tooling)
    policy = old if policy is None else policy
    inventory.validate(policy, scope=scope, tooling=tool.workspace.tooling)
    observed = committed_entries(comparison, old, scope=baseline["scope"])
    old_options = {"repository": tool.workspace.source, "scope": baseline["scope"], "model": tool.workspace.root,
        "source_basis": {"repository": comparison.repository, "branch": baseline["branch"], "commit": comparison.baseline, "clean": True},
        "resources": expected["resources"], "tooling": tool.workspace.tooling, "_observed": observed}
    common = inventory.expand(old, **old_options)
    before = {g: inventory.expand(old, **old_options, group=g)
              if any(g in r["groups"] for r in old.get("group_selection", [])) else common for g in GROUPS}
    new_options = {**old_options, "scope": scope, "source_basis": {**old_options["source_basis"], "commit": target, "branch": observation["branch"]},
                   "_observed": committed_entries(comparison, policy, commit=target, scope=scope)}
    common = inventory.expand(policy, **new_options)
    after = {g: inventory.expand(policy, **new_options, group=g)
             if any(g in r["groups"] for r in policy.get("group_selection", [])) else common for g in GROUPS}
    if any(not e["enumeration_complete"] for e in (*before.values(), *after.values())):
        raise ToolError("lifecycle.inventory-incomplete", "Resolve B/T membership gaps before maintenance; unmatched or unreadable source cannot disappear from the obligation.")
    return old, policy, before, after


def _source_changes(comparison, target, scope):
    comparison.prepare_diff()
    paths = git_roots(scope)
    selected = ("--", *paths) if paths else ()
    raw = comparison.git.read("diff-tree", "--no-commit-id", *comparison.diff_args(), comparison.baseline, target, *selected)
    changes = comparison.changes(raw, comparison.baseline, target) if raw else []
    if len(changes) > comparison.git.limits.max_records:
        raise ToolError("lifecycle.change-analysis-limit", "Source changes exceed the bounded analysis; no complete plan was established.")
    if comparison.warnings():
        raise ToolError("lifecycle.change-analysis-incomplete", str(comparison.warnings()))
    entries = {}
    for change in changes:
        for side in ("before", "after"):
            if change[side] and change[side]["in_scope"]:
                entries.setdefault(change[side]["path"], {"changes": []})["changes"].append(change)
    return entries


def _membership_changes(before, after):
    entries = {}
    for group in GROUPS:
        b = {e["path"]: e["selection"] for e in before[group]["files"]}
        t = {e["path"]: e["selection"] for e in after[group]["files"]}
        for path in b.keys() | t.keys():
            if b.get(path) != t.get(path):
                entries.setdefault(path, {})[group] = {"before": b.get(path), "after": t.get(path)}
    return entries


def _baseline_graph(tool, baseline, loaded, expected):
    preparation = prepare_loaded_graph(loaded, tooling_root=tool.workspace.tooling)
    receipt = baseline["receipt"]
    q = {"corpus": tool.workspace.context["corpus"], "attempt": "baseline-analysis", "status": "complete", "outcome": "pass", "coverage": "complete",
         "source_revision": baseline["source_revision"], "model_storage": receipt["completion"]["model_storage"],
         "software_release": baseline["software_release"], "basis": expected,
         "scope": sorted(p["id"] for p in tool.workspace.context.get("perspective", [])), "entry": receipt["entry"], "completion": receipt["completion"]}
    report = exchange({"current_qualification": q, "checks": receipt["checks"]}, preparation)
    storage = {"kind": "local"} if q["model_storage"]["kind"] == "local" else {"kind": "external-git", "commit": q["model_storage"]["base_commit"], "path": q["model_storage"]["path"]}
    result = qualify_recorded_graph(preparation, q, report, storage, tooling_root=tool.workspace.tooling, method="recorded-model-lifecycle")
    if result.snapshot is None:
        raise ToolError("lifecycle.baseline-unavailable", "The verified baseline could not supply a complete graph.")
    return GraphAccess(result.snapshot, tooling_root=tool.workspace.tooling), result.snapshot.id


def _evidence_consumers(graph, snapshot_id, repository, path, limit):
    consumers = []
    cursor = None
    while True:
        found = graph.query(GraphQuery(snapshot_id, "file-evidence", source_files=(EvidenceFileSelection(repository, path),), cursor=cursor))
        payload = found.to_payload()
        if payload.get("diagnostics") or payload.get("unavailable_perspectives") or (not payload["complete"] and not payload.get("next_cursor")):
            raise ToolError("lifecycle.impact-incomplete", str(payload.get("diagnostics")))
        consumers.extend({"kind": r["consumer_kind"], "id": r["consumer_id"], "source_reference": r["source_reference"]} for r in payload["records"])
        if len(consumers) > limit:
            raise ToolError("lifecycle.impact-limit", "Evidence consumers exceed the bounded analysis; no complete plan was established.")
        cursor = payload.get("next_cursor")
        if not cursor:
            break
    return consumers
