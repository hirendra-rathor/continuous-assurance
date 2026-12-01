"""Present captured model evidence with its fixed workspace context."""

from copy import deepcopy

from .navigation import semantic_area_sort_key


def build_evidence(result):
    """Keep current preparation distinct from its recorded validation basis."""
    report = deepcopy(result.validation_result)
    areas = {member["id"]: member["semantic_area"]
             for context in report["inputs"].get("contexts", [])
             for member in context["perspectives"]}
    def presentation_order(identity):
        return semantic_area_sort_key(areas.get(identity, ""))

    if report["perspectives"]:
        report["perspectives"].sort(key=lambda item: presentation_order(item["perspective"]))
    else:
        report["scope"]["perspectives"].sort(key=presentation_order)
    return {
        "build_id": result.id, "snapshot_id": result.snapshot.id if result.snapshot is not None else None,
        "loading": result.loading, "compilation": result.compilation, "validation": report,
        "qualification": result.qualification,
        **({"reported_validation": deepcopy(result.reported_validation)} if getattr(result, "reported_validation", None) else {}),
        "availability": list(result.snapshot.availability) if result.snapshot is not None else [],
    }


def snapshot_payload(workspace, result):
    return {"kind": "continuous-assurance-snapshot-status", "workspace": workspace, **build_evidence(result)}
