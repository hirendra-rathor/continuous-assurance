"""Check context coverage before returning core or projected graph knowledge.

This fail-fast check relates already schema-valid collections. It verifies
selection, endpoint ownership and full content, and the definition/evidence
coverage that makes each emitted connection independently interpretable.
Callers supply the connection accessor and predicate category field for their
representation; the relationships between collections are shared.
"""


def validate_context_page(payload, *, connection, predicate_category):
    records, nodes = payload["records"], payload["nodes"]
    requested = set(payload["requested_identities"])
    selected_aspects = requested & nodes.keys()
    if selected_aspects and selected_aspects != requested:
        raise ValueError("Selected Aspects must be returned together with their context.")
    if not nodes and not records and payload["complete"]:
        raise ValueError("A completed context selection cannot omit every selected identity.")
    endpoints, definitions, evidence = set(), set(), set()
    claims = set()
    for record in records:
        value = connection(record)
        pair = {value["source"], value["target"]}
        endpoints.update(pair)
        if selected_aspects:
            if not pair & selected_aspects:
                raise ValueError("Context cannot traverse connections beyond selected Aspects.")
        elif record["category"] != "relationship-claim" or value["id"] not in requested:
            raise ValueError("Claim context can return only the selected claims.")
        if "predicate" in value:
            definitions.add(value["predicate"])
        if record["category"] == "relationship-claim":
            claims.add(value["id"])
            evidence.update(value["evidence"])
    full = endpoints | selected_aspects
    for identity in selected_aspects:
        if nodes[identity]["node_kind"] != "aspect":
            raise ValueError("Selected content must identify Aspects.")
    facets = {identity for identity in endpoints if nodes[identity]["node_kind"] == "facet"}
    full.update(identity for identity, node in nodes.items()
                if node["node_kind"] == "aspect" and node["owner"] in facets)
    required = set(full)
    for identity in full:
        node = nodes[identity]
        if "content" not in node:
            raise ValueError("Context must preserve complete endpoint content.")
        evidence.update(node.get("evidence", ()))
        if node["node_kind"] == "aspect":
            owner = node["owner"]
            if nodes[owner]["node_kind"] != "facet":
                raise ValueError("An Aspect must have a Facet owner.")
            if "owner_label" in node and node["owner_label"] != nodes[owner]["label"]:
                raise ValueError("An Aspect's owner label must agree with its owning Facet.")
            required.add(owner)
    if set(nodes) != required or any("content" in nodes[identity] for identity in required - full):
        raise ValueError("Context must contain only selected content, endpoint content and owning Facet metadata.")
    if any("id" in node and node["id"] != identity for identity, node in nodes.items()):
        raise ValueError("A context dictionary key must match its node identity.")
    if set(payload["predicates"]) != definitions or set(payload["evidence"]) != evidence:
        raise ValueError("Context definitions and evidence must cover the returned knowledge.")
    for identity, value in payload["predicates"].items():
        if value["id"] != identity or value[predicate_category] != "predicate":
            raise ValueError("Context predicate keys must identify their definitions.")
    for identity, value in payload["evidence"].items():
        if value["id"] != identity or value["node_kind"] != "source-reference" or "content" not in value:
            raise ValueError("Context evidence must retain each full Source Reference.")
    if "provenance" in payload and set(payload["provenance"]) != full | claims | evidence:
        raise ValueError("Requested provenance must locate the returned content, claims and evidence.")
