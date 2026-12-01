"""Prepare query access to readable scopes without claiming a validation pass."""

from dataclasses import dataclass
from uuid import uuid4

from ..corpus_snapshots.models import CorpusSnapshot
from ..contract_validation.schema_uris import schema_id
from ..corpus_snapshots.payload import snapshot_payload
from ..corpus_snapshots.recorded import recorded_availability
from ..corpus_snapshots.validation import validate_snapshot


@dataclass(frozen=True)
class InspectionCapture:
    snapshot: CorpusSnapshot | None
    loading_diagnostics: tuple
    qualification: None = None
    id: str | None = None
    loading: str = "partial"
    compilation: str = "unavailable"
    validation_result: dict | None = None
    reported_validation: dict | None = None


def inspect_preparation(preparation, reason, *, tooling_root, reported_validation=None):
    compiled = preparation.compiled
    loaded = preparation.prepared.loaded
    diagnostics = ({"severity": "warning", "owner": "corpus", **reason}, *loaded.diagnostics, *compiled.diagnostics)
    identity = str(uuid4())
    report = {"schema": schema_id("validation-result"), "inputs": loaded.inputs,
              "scope": {"files": [s.binding() for s in loaded.corpus_files],
                        "perspectives": sorted(compiled.scope_index.perspectives)},
              "outcome": "fail" if any(d.get("severity") == "error" for d in diagnostics) else "incomplete",
              "coverage": "partial", "phases": ["compilation"], "diagnostics": list(diagnostics), "perspectives": []}
    def capture(snapshot, findings):
        return InspectionCapture(snapshot, findings, id=identity,
            loading="complete" if loaded.complete else "partial",
            compilation="unavailable" if compiled.graph_facts is None else "complete" if compiled.graph_facts["complete"] else "partial",
            validation_result=report, reported_validation=reported_validation)
    if compiled.graph_facts is None:
        return capture(None, diagnostics)
    scopes = {scope.perspective: scope for scope in compiled.scopes}
    availability = recorded_availability(compiled)
    for item in availability:
        closure = item["scope"]["perspectives"]
        item["available"] = all(p in scopes and scopes[p].complete for p in closure)
        item["diagnostics"] = [d for p in closure if p in scopes for d in scopes[p].diagnostics]
    available = {item["perspective"] for item in availability if item["available"]}
    for item in availability:
        item["blocked_dependencies"] = sorted(set(item["dependencies"]) - available)
    if not any(n["node_kind"] == "facet" and n["owner"] in available for n in compiled.graph_facts["nodes"]):
        return capture(None, diagnostics)
    payload = snapshot_payload(preparation, identity, availability)
    invalid = validate_snapshot(payload, tooling_root=tooling_root)
    return capture(None if invalid else CorpusSnapshot._capture(payload), (*diagnostics, *invalid))
