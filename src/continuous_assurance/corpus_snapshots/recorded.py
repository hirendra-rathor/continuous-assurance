"""Qualify a prepared graph using a passing producer record, without policies.

Availability follows the current compiled scopes and the whole-model roll-up.
The retained report remains evidence of its original run, not this preparation.
"""

from uuid import uuid4

from continuous_assurance.contract_validation.schema_uris import schema_id
from ..repository_files import software_release
from .availability import _closure
from .models import CorpusBuildResult
from .payload import snapshot_payload


def recorded_availability(compiled):
    """Project complete compiled scopes; admission already requires whole-model health."""
    scopes = {scope.perspective: scope for scope in compiled.scopes}
    result = []
    for identity, perspective in sorted(compiled.scope_index.perspectives.items()):
        closure = _closure(identity, compiled.scope_index.perspectives)
        files = {file for member in closure if member in scopes for file in scopes[member].files}
        result.append({
            "perspective": identity,
            "scope": {"perspectives": sorted(closure), "files": [file.binding() for file in sorted(files)]},
            "available": True,
            "dependencies": sorted({item["target"] for item in perspective["depends_on"]}),
            "blocked_dependencies": [], "diagnostics": [],
        })
    return result


def qualify_recorded_graph(preparation, health, report, model_storage, *, tooling_root, method="recorded-model-lifecycle", diagnostics=()):
    """Retain current preparation and earlier validation in separate fields.

    Unusable preparation retains its diagnostics with no snapshot, even when
    recorded validation passed. Exchange qualification checks associations and
    reading spans; it neither replays old checks nor runs new policy evaluation.
    """
    prepared, compiled = preparation.prepared, preparation.compiled
    loaded, projection = prepared.loaded, compiled.graph_facts
    identity = str(uuid4())
    qualification = {
        "method": method, "validation": health,
        "preparation": {"software_release": software_release(), "model_storage": model_storage,
                        "diagnostics": [*diagnostics, *compiled.diagnostics]},
    }
    snapshot = None
    if loaded.complete and projection is not None and projection["complete"]:
        availability = recorded_availability(compiled)
        if availability:
            snapshot = snapshot_payload(preparation, identity, availability)
            snapshot["qualification"] = qualification
    return CorpusBuildResult.from_payload({
        "schema": schema_id("corpus-build-result"),
        "id": identity, "snapshot": snapshot, "qualification": qualification,
        "loading": "complete" if loaded.complete else "partial",
        "compilation": "unavailable" if projection is None else "complete" if projection["complete"] else "partial",
        "graph_facts": projection, "validation_result": report,
        "loading_diagnostics": list(loaded.diagnostics),
    }, tooling_root=tooling_root)
