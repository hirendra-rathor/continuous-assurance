"""Measure retained instances and connections under one query work budget."""

from collections import Counter

from .index import endpoints, predicate
from .selection import selected_nodes
from .traversal import connections


def connection_scope(query, focus):
    """Describe the stored endpoint filters independently of traversal direction."""
    return {"focus": focus, "source_perspective": query.source_perspective,
            "target_perspective": query.target_perspective,
            "direction": query.direction, "categories": list(query.categories),
            "predicates": list(query.predicates)}


def populated_kinds(index, selection, work):
    counts = Counter()
    denominators = dict(nodes=0, facets=0, aspects=0)
    for identity in selected_nodes(index, selection, work):
        if not work.admit(identity):
            continue
        node = index.nodes[identity]
        denominators["nodes"] += 1
        counts["node-kind", node["node_kind"]] += 1
        for kind, family in (("facet", "facets"), ("aspect", "aspects")):
            if node["node_kind"] == kind:
                denominators[family] += 1
                counts[kind + "-kind", node[kind + "_kind"]] += 1
    return ([{"category": "kind-count", "kind_category": family, "kind": kind, "count": count}
             for (family, kind), count in sorted(counts.items())], denominators)


def connection_counts(index, records):
    groups = {}
    denominators = dict(connections=0, aspect_pair_connections=0, facet_pair_connections=0)
    for record in records:
        key = record["category"], predicate(record)
        if key not in groups:
            groups[key] = {"occurrences": 0, "aspect_pairs": set(), "facet_pairs": set(),
                           "non_aspect_occurrences": 0, "non_facet_occurrences": 0}
        group = groups[key]
        group["occurrences"] += 1
        denominators["connections"] += 1
        pair = endpoints(record)
        if all(index.nodes[identity]["node_kind"] == "aspect" for identity in pair):
            group["aspect_pairs"].add(pair)
            denominators["aspect_pair_connections"] += 1
        else:
            group["non_aspect_occurrences"] += 1
        facets = tuple(index.facet(identity) for identity in pair)
        if all(facets):
            group["facet_pairs"].add(facets)
            denominators["facet_pair_connections"] += 1
        else:
            group["non_facet_occurrences"] += 1
    # Only scalar aggregates survive evaluation. Pair sets and supporting
    # records are bounded by inspected connections and are then discarded.
    return ([{"category": "connection-count", "connection_category": category, "predicate": pred,
              "occurrences": group["occurrences"],
              "distinct_aspect_pairs": len(group["aspect_pairs"]),
              "distinct_facet_pairs": len(group["facet_pairs"]),
              "non_aspect_occurrences": group["non_aspect_occurrences"],
              "non_facet_occurrences": group["non_facet_occurrences"]}
             for (category, pred), group in sorted(groups.items(), key=lambda item: (item[0][0], item[0][1] or ""))],
            denominators)


def unconnected_facets(index, focus, query, work):
    facets = set()
    for identity in index.descendants(focus):
        if not work.spend():
            break
        if work.admit(identity) and index.nodes[identity]["node_kind"] == "facet":
            facets.add(identity)
    covered = set()
    for record in connections(index, focus, query, work):
        source, target = endpoints(record)
        if query.direction in {"outgoing", "both"}:
            covered.add(index.facet(source))
        if query.direction in {"incoming", "both"}:
            covered.add(index.facet(target))
    # Partial discovery can establish presence, but cannot certify absence.
    if work.reasons or work.unavailable or work.diagnostics:
        return [], {"facets": len(facets)}
    return ([{"category": "unconnected-facet", "facet_id": identity, "matching_connections": 0}
             for identity in sorted(facets - covered)], {"facets": len(facets)})


def report(index, focus, query, selection, work):
    if query.report_kind == "kinds":
        return populated_kinds(index, selection, work)
    if query.report_kind == "connections":
        return connection_counts(index, connections(index, focus, query, work))
    return unconnected_facets(index, focus, query, work)
