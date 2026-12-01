"""Resolve page-local node metadata and check the topology of graph answers.

The shared and MCP exchanges wrap connections differently. Callers supply only
that structural accessor; dictionary, path, and rollup invariants are shared.
All work is bounded by returned records and their immediate owning Facets.
"""

from .models import GraphAccessError
from .presentation import node_summary


CONNECTION_CATEGORIES = frozenset({"relationship-claim", "structural", "content-reference"})


def core_connection(record):
    return record[{"relationship-claim": "claim", "structural": "edge",
                   "content-reference": "reference"}[record["category"]]]


def endpoint_ids(records, connection):
    """Select only identities mentioned by this page's graph records."""
    identities = set()
    for record in records:
        category = record["category"]
        if category in CONNECTION_CATEGORIES:
            value = connection(record)
            identities.update((value["source"], value["target"]))
        elif category == "path":
            identities.update(record["nodes"])
            identities.update(endpoint_ids(record["connections"], connection))
        elif category == "derived":
            identities.update((record["source"], record["target"]))
            identities.update(endpoint_ids(record["supports"], connection))
        elif category == "file-evidence":
            identities.add(record["source_reference"]["id"])
            identities.update(endpoint_ids([record["support"]], connection))
    return identities


def validate_graph_page(records, nodes, *, connection):
    """Fail fast on dictionary coverage, path direction, or support inconsistency.

    Schema validation owns record shape. This check establishes relationships
    among already-shaped fields without interpreting predicates or source text.
    """
    identities = endpoint_ids(records, connection)
    required = set(identities)
    for identity in identities:
        node = nodes[identity]
        if node["node_kind"] == "aspect":
            owner = node["owner"]
            if nodes[owner]["node_kind"] != "facet":
                raise ValueError("An Aspect endpoint must have a Facet owner.")
            required.add(owner)
    if set(nodes) != required:
        raise ValueError("The node dictionary must contain this page's endpoints and owning Facets only.")
    for identity, node in nodes.items():
        if "id" in node and node["id"] != identity:
            raise ValueError("A dictionary key must match its node identity.")
        if "owner_label" in node and node["owner"] in nodes:
            if node["owner_label"] != nodes[node["owner"]]["label"]:
                raise ValueError("An endpoint owner label must match the owning node.")

    def facet(identity):
        node = nodes[identity]
        if node["node_kind"] == "facet":
            return identity
        if node["node_kind"] == "aspect":
            return node["owner"]
        raise ValueError("Rollup supports must connect Facets or Aspects.")

    for record in records:
        if record["category"] == "file-evidence":
            if nodes[record["source_reference"]["id"]]["node_kind"] != "source-reference":
                raise ValueError("A file match must identify a Source Reference node.")
            if record["consumer_kind"] == "aspect" and nodes[record["consumer_id"]]["node_kind"] != "aspect":
                raise ValueError("An Aspect evidence consumer must identify an Aspect node.")
        if record["category"] == "path":
            steps, directions, members = record["connections"], record["directions"], record["nodes"]
            if len(members) != len(steps) + 1 or len(directions) != len(steps) or len(set(members)) != len(members):
                raise ValueError("A simple path must pair each adjacent node with one directed connection.")
            for position, step in enumerate(steps):
                edge = connection(step)
                pair = (edge["source"], edge["target"])
                expected = tuple(members[position:position + 2])
                if directions[position] == "incoming":
                    expected = expected[::-1]
                if pair != expected:
                    raise ValueError("A path direction must agree with its stored endpoints.")
        elif record["category"] == "derived":
            supports = record["supports"]
            if (record["count"] != len(supports) or not supports or record["support_offset"] < 0
                    or record["support_offset"] + len(supports) > record["total_supports"]):
                raise ValueError("Rollup counts and offsets must describe the returned support chunk.")
            pair = (record["source"], record["target"])
            if any(nodes[identity]["node_kind"] != "facet" for identity in pair):
                raise ValueError("A rollup must connect containing Facets.")
            for support in supports:
                edge = connection(support)
                original = (edge["source"], edge["target"])
                if (support["category"] != record["connection_category"]
                        or edge.get("predicate") != record["predicate"]
                        or tuple(map(facet, original)) != pair or original == pair):
                    raise ValueError("Each rollup support must retain its category, predicate, and containing endpoints.")


def graph_nodes(index, records):
    """Read indexed metadata only for returned endpoints and their owning Facets."""
    try:
        identities = endpoint_ids(records, core_connection)
        if not identities:
            return {}
        nodes = {identity: node_summary(index.require_node(identity)) for identity in sorted(identities)}
        owners = {node["owner"] for node in nodes.values() if node["node_kind"] == "aspect"}
        for owner in sorted(owners - nodes.keys()):
            nodes[owner] = node_summary(index.require_node(owner))
        validate_graph_page(records, nodes, connection=core_connection)
        return nodes
    except (KeyError, TypeError, ValueError) as exc:
        raise GraphAccessError("invalid-snapshot", "The returned graph page has inconsistent endpoint or support metadata.") from exc
