"""Adapt reusable definitions to the existing interactive graph transport.

Edges describe area dependencies, permitted kind ownership, and registered
predicate endpoint kinds. They do not represent populated corpus Claims.
"""


def source_location(location):
    return {
        **location,
        "line": location.get("span", {}).get("start", {}).get("line", 1),
    }


def build_definition_graph(catalog):
    """Build a read-only projection over one freshly serialized catalog.

    Nested values remain shared with that input. Kind structures travel in node
    details only; area metadata retains explanations for browser reconstruction.
    """
    nodes, edges, areas, predicates = [], [], [], {}

    def node(area_id, kind, data, meaning):
        nodes.append(
            {
                "id": data["id"],
                "label": data["label"],
                "kind": kind,
                "area_id": area_id,
                "definition": meaning,
                "source": source_location(data["location"]),
                "details": data,
                "order": len(nodes),
            }
        )

    def edge(
        area_id,
        identity,
        label,
        source,
        target,
        meaning,
        location,
        category,
        details=None,
    ):
        predicates.setdefault(
            identity, {"id": identity, "label": label, "direction": "directed"}
        )
        edges.append(
            {
                "id": f"{area_id}|{identity}|{source}|{target}",
                "relationship_id": identity,
                "area_id": area_id,
                "predicate": identity,
                "predicate_label": label,
                "source_id": source,
                "target_id": target,
                "direction": "directed",
                "meaning": meaning,
                "category": category,
                "details": details or {},
                "source": source_location(location),
            }
        )

    for item in catalog["areas"]:
        area = {
            **item,
            "definition": (
                {
                    key: value
                    for key, value in item["definition"].items()
                    if key not in {"facet_kinds", "predicates"}
                }
                if item["definition"]
                else None
            ),
            "path": item["source"],
            "node_ids": [],
            "edge_ids": [],
        }
        areas.append(area)
        definition = item["definition"]
        if definition is None:
            continue
        identity = definition["id"]
        node(
            identity,
            "semantic-area",
            {
                "id": identity,
                "label": definition["label"],
                "location": definition["purpose_location"],
            },
            definition["purpose"],
        )
        for facet in definition["facet_kinds"]:
            node(
                identity,
                "facet-kind",
                {
                    **facet,
                    "aspects": [
                        {"id": aspect["id"], "label": aspect["label"]}
                        for aspect in facet["aspects"]
                    ],
                },
                facet["concern"],
            )
            edge(
                identity,
                "definition:defines",
                "defines Facet kind",
                identity,
                facet["id"],
                "This reusable area defines the Facet kind.",
                facet["location"],
                "definition-structure",
            )
            for aspect in facet["aspects"]:
                node(identity, "aspect-kind", aspect, aspect["meaning"])
                edge(
                    identity,
                    "definition:permits",
                    "permits Aspect kind",
                    facet["id"],
                    aspect["id"],
                    "This Facet kind permits the Aspect kind; applicability and multiplicity follow its definition.",
                    aspect["location"],
                    "definition-structure",
                )
        for dependency in definition["dependencies"]:
            edge(
                identity,
                "definition:depends-on",
                "depends on area",
                identity,
                dependency["target"],
                f"The area requires release {dependency['accepts']} of the governing area.",
                item["manifest"],
                "area-dependency",
                dependency,
            )
        for predicate in definition["predicates"]:
            for source in predicate["source_kinds"]:
                for target in predicate["target_kinds"]:
                    edge(
                        identity,
                        predicate["id"],
                        predicate.get("label") or predicate["id"].split(":", 1)[1],
                        source,
                        target,
                        predicate["meaning"],
                        predicate["location"],
                        "predicate-definition",
                        predicate,
                    )
        area["node_ids"] = [n["id"] for n in nodes if n["area_id"] == identity]
        area["edge_ids"] = [e["id"] for e in edges if e["area_id"] == identity]
    diagnostics = []
    for index, fault in enumerate(catalog["diagnostics"]):
        path = fault.get("location", {}).get("path", "")
        owner = fault.get("subject", "")
        if not any(area["id"] == owner for area in areas):
            owner = next(
                (
                    a["id"]
                    for a in areas
                    if a["manifest"] and path.startswith(
                        a["manifest"]["path"].rsplit("/", 1)[0] + "/"
                    )
                ),
                "",
            )
        diagnostics.append(
            {
                **fault,
                "id": f"definition-diagnostic-{index + 1}",
                "kind": fault["code"],
                "area_id": owner,
                "source": source_location(fault.get("location", {})),
            }
        )
    return {
        "kind": "semantic-area-definition-graph",
        "complete": catalog["complete"],
        "areas": areas,
        "nodes": nodes,
        "edges": edges,
        "predicates": list(predicates.values()),
        "diagnostics": diagnostics,
        "stats": {
            "area_count": len(areas),
            "node_count": len(nodes),
            "edge_count": len(edges),
            "facet_kind_count": sum(n["kind"] == "facet-kind" for n in nodes),
            "aspect_kind_count": sum(n["kind"] == "aspect-kind" for n in nodes),
        },
    }
