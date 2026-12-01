"""Project consumer navigation and snapshot context before result copying.

Connections retain their semantic records. Discovery omits structured content;
lookup and explicit full discovery preserve the complete selected knowledge.
"""

from continuous_assurance.contract_validation.schema_uris import schema_id

DESCRIPTION_SCHEMA = schema_id("snapshot-description")
NAVIGATION_FIELDS = ("id", "node_kind", "owner", "facet_kind", "aspect_kind", "heading", "location")


def node_summary(node):
    value = {key: node[key] for key in NAVIGATION_FIELDS if key in node}
    title = node["content"].get("title")
    value["label"] = (node.get("heading", {}).get("text")
                      or (title if isinstance(title, str) else None) or node["id"])
    return value


def describe_snapshot(snapshot, index):
    inputs = snapshot.inputs
    scopes = []
    for identity, availability in sorted(index.availability.items()):
        scope = {key: availability[key] for key in
                 ("perspective", "available", "dependencies", "blocked_dependencies", "diagnostics")}
        # Unavailable preparation may lack a usable declaration. Its identity
        # and reasons still describe missing scope; do not invent its axes.
        node = index.nodes.get(identity)
        if node is not None:
            content = node["content"]
            if "system" in content and "semantic_area" in content:
                scope.update(system=content["system"], area=content["semantic_area"])
                scope["repositories"] = sorted(index.scope_axes(identity)["repository"])
        scopes.append(scope)
    return {"schema": DESCRIPTION_SCHEMA,
            "snapshot_id": snapshot.id, "build_id": snapshot.build_id,
            "provenance": {**({"modeler": {key: inputs["modeler"][key] for key in ("id", "revision")}}
                              if "modeler" in inputs else {}),
                           "repositories": inputs["repositories"],
                           "contexts": inputs.get("contexts", []),
                           "areas": [{"id": area["id"], "version": area["version"]}
                                     for area in inputs["areas"]]},
            "perspectives": scopes}
