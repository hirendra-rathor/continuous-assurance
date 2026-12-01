"""Project bounded core definitions into the compact MCP registry family.

The record projector is pure: it receives no snapshot, traversal, or source reader.
"""

from copy import deepcopy


def _citation(location):
    return {key: location[key] for key in ("repository", "path")}


def _endpoint(definition, side):
    endpoint = {"node_kind": definition[f"{side}_kinds"][0]}
    for refinement in ("facet_kinds", "aspect_kinds"):
        key = f"{side}_{refinement}"
        if key in definition:
            endpoint[refinement] = deepcopy(definition[key])
    return endpoint


def project_registry_record(record: dict) -> dict:
    """Keep authored meaning; cite the source only for focused definition context."""
    definition = record["definition"]
    result = {"category": "registry", "registry_category": definition["category"],
              "id": definition["id"]}
    for key in ("area", "facet_kind", "label", "description", "concern", "boundary", "outgoing_count",
                "cross_perspective", "cross_repository", "cycles", "values"):
        if key in definition:
            result[key] = deepcopy(definition[key])
    if definition["category"] == "predicate":
        if "endpoint_pairs" in definition:
            result["endpoint_pairs"] = [
                {"source": {"node_kind": pair["source_kind"]},
                 "target": {"node_kind": pair["target_kind"]},
                 **({"description": pair["description"]} if "description" in pair else {})}
                for pair in definition["endpoint_pairs"]]
        else:
            # The qualified core contract permits one classified family per side.
            result["endpoint_pairs"] = [{side: _endpoint(definition, side) for side in ("source", "target")}]
    if "field_types" in definition:
        result["fields"] = [{"name": name, "type": kind} for name, kind in definition["field_types"].items()]
    if "context" in record:
        result["context"] = deepcopy(record["context"])
        result["citation"] = _citation(definition["location"])
    return result
