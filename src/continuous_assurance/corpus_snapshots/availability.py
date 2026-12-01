"""Combine scoped compilation and executed checks into browsing availability."""

from dataclasses import asdict, dataclass, replace

from ..diagnostics import ordered_diagnostics
from ..integrity_engine import evaluate_graph, validation_result
from ..integrity_engine.models import PhaseResult


@dataclass(frozen=True)
class ScopeAvailability:
    perspective: str
    scope: dict
    compilation: str
    coverage: str
    validation: str
    available: bool
    dependencies: tuple[str, ...]
    blocked_dependencies: tuple[str, ...]
    diagnostics: tuple[dict, ...]
    source: dict
    graph: dict

    def to_payload(self):
        payload = asdict(self)
        for name in ("dependencies", "blocked_dependencies", "diagnostics"):
            payload[name] = list(payload[name])
        return payload


def _closure(identity, scopes):
    found, pending = set(), [identity]
    while pending:
        item = pending.pop()
        if item in found:
            continue
        found.add(item)
        if item in scopes:
            pending.extend(d["target"] for d in scopes[item]["depends_on"])
    return found


def _graph_scope(graph, perspectives, index):
    """Retain declared owners and outgoing references for validation, not querying.

    Context records remain shared; area contracts follow the scope dependency
    closure. The internal check inputs name that subset while the build retains
    the complete capture. An outgoing reference is retained
    even when its target lies outside the scope so a missing prerequisite fails
    validation instead of silently disappearing from the candidate.
    """
    areas = {identity for identity, owners in index.area_owners.items() if owners & perspectives}
    keep = {n["id"] for n in graph["nodes"]
            if n["node_kind"] not in {"perspective", "facet", "aspect", "semantic-area"}
            or n["id"] in perspectives or n["id"] in areas}
    for kind in ("facet", "aspect"):
        # Freeze this level's owners before admitting children. Invalid ownership
        # chains must not make retention depend on the graph's record order.
        keep.update({n["id"] for n in graph["nodes"] if n["node_kind"] == kind and n["owner"] in keep})
    # The caller has checked compiler coverage for the full dependency closure.
    return {
        **graph, "complete": True,
        "inputs": {**graph["inputs"],
                   "areas": [area for area in graph["inputs"]["areas"] if area["id"] in areas]},
        "registries": [record for record in graph["registries"]
                       if index.owners({"location": record["location"]}) & perspectives],
        "nodes": [n for n in graph["nodes"] if n["id"] in keep],
        "claims": [c for c in graph["claims"] if index.owners(c) & perspectives],
        "structural_edges": [e for e in graph["structural_edges"] if e["source"] in keep],
        "content_references": [r for r in graph["content_references"] if r["source"] in keep],
    }


def scope_availability(compiled, source, graph, policies, report, *, tooling_root):
    """Require positive phase coverage; missing or blocked evidence cannot pass.

    Successful global validation covers every declared scope. A complete global
    evaluation also covers an identical dependency scope, including its failure.
    Other complete scopes require evaluation over the captured records and plan.
    No source is acquired again and no Markdown is parsed or compiled again.
    """
    index = compiled.scope_index
    scopes = {s.perspective: s for s in compiled.scopes}
    results = {}
    source_findings_by_owner = index.partition(source.diagnostics)
    graph_findings_by_owner = index.partition(graph.diagnostics)
    policy_findings_by_owner = index.partition(policies.diagnostics)
    compilation_findings_by_owner = index.partition(compiled.diagnostics)
    area_checks = {
        name: "area:" + bundle.owner
        for bundle in policies.bundles if bundle.owner != "corpus"
        for binding in bundle.bindings
        for name in (*binding.prerequisite_codes, binding.entrypoint)
    }
    for identity in sorted(index.perspectives):
        compiled_scope = scopes.get(identity)
        closure = _closure(identity, index.perspectives)
        files = tuple(sorted({f for p in closure if p in scopes for f in scopes[p].files}))
        scope = {"perspectives": sorted(closure), "files": [f.binding() for f in files]}
        compilation = ("unavailable" if compiled.graph_facts is None else
                       "complete" if compiled_scope and compiled_scope.complete else "partial")

        # Every call completes before this iteration changes its area closure.
        def required_check(name):
            owner = name if name.startswith("area:") else area_checks.get(name)  # noqa: B023
            return owner is None or bool(index.area_owners.get(owner, set()) & closure)  # noqa: B023

        source_blocked = {name for name in source.blocked if required_check(name)}
        if all(p in scopes and scopes[p].source_complete for p in closure):
            source_blocked.discard("source-completeness")
            source_blocked.discard("source-loading")
        complete = all(p in scopes and scopes[p].complete for p in closure)
        if complete:
            source_blocked.discard("source-declarations")
        source_findings = source_findings_by_owner.for_owners(closure)
        scoped_source = replace(source, scope=scope, diagnostics=source_findings,
                                blocked=tuple(sorted(source_blocked)))
        if report["outcome"] == "pass" or (
            compiled.graph_facts and compiled.graph_facts["complete"] and scope == graph.scope
        ):
            scoped_graph = replace(graph, scope=scope,
                                   blocked=tuple(name for name in graph.blocked if required_check(name)),
                                   diagnostics=graph_findings_by_owner.for_owners(closure))
        elif complete:
            candidate = _graph_scope(compiled.graph_facts, closure, index)
            scoped_source = replace(scoped_source, inputs=candidate["inputs"])
            scoped_graph = evaluate_graph(
                candidate,
                replace(
                    policies, corpus_files=files, inputs=candidate["inputs"],
                    bundles=tuple(bundle for bundle in policies.bundles
                                  if bundle.owner == "corpus" or required_check("area:" + bundle.owner)),
                    diagnostics=policy_findings_by_owner.for_owners(closure),
                    blocked=tuple((phase, name) for phase, name in policies.blocked if name != "source-loading" and required_check(name)),
                ), scope=scope, tooling_root=tooling_root,
            )
        else:
            scoped_graph = PhaseResult(
                "graph", graph.inputs, scope,
                graph_findings_by_owner.for_owners(closure),
                (), ("scope-compilation",),
            )
        evidence = validation_result(
            scoped_source, scoped_graph, compilation_complete=complete,
            diagnostics=compilation_findings_by_owner.for_owners(closure),
        )
        results[identity] = ScopeAvailability(
            identity, scope, compilation, evidence["coverage"], evidence["outcome"],
            compilation == "complete" and evidence["outcome"] == "pass",
            tuple(sorted({d["target"] for d in index.perspectives[identity]["depends_on"]})), (),
            tuple(ordered_diagnostics(evidence["diagnostics"])),
            {"completed": list(scoped_source.completed), "blocked": list(scoped_source.blocked)},
            {"completed": list(scoped_graph.completed), "blocked": list(scoped_graph.blocked)},
        )
    # Propagate unavailable dependencies to a fixed point, retaining the direct
    # blockers at each Perspective instead of hiding the entire modeled system.
    while True:
        changed = False
        for identity, item in list(results.items()):
            blocked = tuple(sorted(d for d in item.dependencies if d not in results or not results[d].available))
            available = item.available and not blocked
            if blocked != item.blocked_dependencies or available != item.available:
                results[identity] = replace(item, available=available, blocked_dependencies=blocked)
                changed = True
        if not changed:
            return tuple(results[p] for p in sorted(results))
