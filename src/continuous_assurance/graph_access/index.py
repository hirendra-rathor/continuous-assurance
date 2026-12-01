"""Snapshot-local identity, ownership, selection, and directed connection indices."""

from collections import defaultdict
from heapq import merge
from pathlib import PurePosixPath

from ..diagnostics import canonical_json, diagnostic, ordered_diagnostics
from .models import GraphAccessError


def connection_key(record):
    return canonical_json(record)


def endpoints(record):
    value = record.get("claim", record.get("edge", record.get("reference")))
    return value["source"], value["target"]


def predicate(record):
    return record.get("claim", record.get("edge", {})).get("predicate")


class GraphIndex:
    def __init__(self, snapshot):
        graph = snapshot.graph
        inputs = snapshot.inputs
        self.availability = {a["perspective"]: a for a in snapshot.availability}
        self.available = {p for p, a in self.availability.items() if a["available"]}
        declarations = defaultdict(list)
        for node in graph["nodes"]:
            declarations[node["id"]].append(node)
        self.declarations = {key: tuple(values) for key, values in declarations.items()}
        self.nodes = {key: values[0] for key, values in declarations.items() if len(values) == 1}
        self.ambiguous = {key for key, values in declarations.items() if len(values) != 1}
        self.claims = defaultdict(list)
        for claim in graph["claims"]:
            self.claims[claim["id"]].append(claim)
        self.owners = {key: set() for key in self.nodes}
        self.children = defaultdict(set)
        facet_aspects = defaultdict(set)
        for key, node in self.nodes.items():
            if node["node_kind"] == "perspective":
                self.owners[key].add(key)
        for node in graph["nodes"]:
            if node.get("owner") in self.nodes:
                self.children[node["owner"]].add(node["id"])
                if node["node_kind"] == "aspect":
                    facet_aspects[node["owner"]].add(node["id"])
        self.facet_aspects = {owner: tuple(sorted(identities)) for owner, identities in facet_aspects.items()}
        # Each pass admits one ownership level, irrespective of record ordering.
        for kind in ("facet", "aspect"):
            for key, node in self.nodes.items():
                owner_kind = "perspective" if kind == "facet" else "facet"
                if node["node_kind"] == kind and self.nodes.get(node.get("owner"), {}).get("node_kind") == owner_kind:
                    self.owners[key].update(self.owners.get(node.get("owner"), ()))

        # Evidence catalogue declarations participate in their sibling context
        # Perspectives, even before an Aspect or Claim cites the evidence.
        contexts = {(s["repository"], s["path"]) for s in inputs.get("systems", [])}
        context_scopes = defaultdict(set)
        for key, node in self.nodes.items():
            location = node.get("location", {})
            binding = (location.get("repository"), location.get("path"))
            if node["node_kind"] == "perspective" and binding in contexts:
                context_scopes[binding].add(key)
        reference_scopes = {(repository, str(PurePosixPath(path).with_name("source-references.yaml"))): scopes
                            for (repository, path), scopes in context_scopes.items()}
        for key, node in self.nodes.items():
            if node["node_kind"] == "source-reference":
                location = node.get("location", {})
                self.owners[key].update(reference_scopes.get((location.get("repository"), location.get("path")), ()))

        def inherit(source, target, source_kind, target_kind):
            if (self.nodes.get(source, {}).get("node_kind") == source_kind
                    and self.nodes.get(target, {}).get("node_kind") == target_kind):
                self.owners[target].update(self.owners[source])

        # These are typed, finite ownership levels, not arbitrary reachability.
        for edge in graph["structural_edges"]:
            kinds = {"models": ("perspective", "modeled-system"),
                     "applies": ("perspective", "semantic-area"),
                     "grounded-by": ("aspect", "source-reference")}.get(edge["predicate"])
            if kinds:
                inherit(edge["source"], edge["target"], *kinds)
        for edge in graph["structural_edges"]:
            if edge["predicate"] == "provides-source-for":
                inherit(edge["target"], edge["source"], "modeled-system", "repository")
        for claim in graph["claims"]:
            for evidence in claim["evidence"]:
                if evidence in self.nodes and self.nodes[evidence]["node_kind"] == "source-reference":
                    self.owners[evidence].update(self.owners.get(claim["source"], ()))
        self.visible = {key for key in self.nodes if self.owners[key] & self.available}
        self.registries = {(r["category"], r["id"]) for r in graph["registries"]}
        self.registry_records = tuple(graph["registries"])
        self.connections = [
            *({"category": "relationship-claim", "claim": c} for c in graph["claims"]),
            *({"category": "structural", "edge": e} for e in graph["structural_edges"]),
            *({"category": "content-reference", "reference": r} for r in graph["content_references"]),
        ]
        self._connection_keys = {id(r.get("claim", r.get("edge", r.get("reference")))): connection_key(r)
                                 for r in self.connections}
        self.connections.sort(key=self.connection_key)
        self.outgoing, self.incoming = defaultdict(list), defaultdict(list)
        for record in self.connections:
            source, target = endpoints(record)
            self.outgoing[source].append(record)
            self.incoming[target].append(record)
        self.descendant_ids = {identity: {identity} for identity in declarations}
        for node in graph["nodes"]:
            identity = node["id"]
            parent, seen = node.get("owner"), {identity}
            while parent in self.nodes and parent not in seen:
                self.descendant_ids[parent].add(identity)
                seen.add(parent)
                parent = self.nodes[parent].get("owner")
        self.descendant_ids = {identity: tuple(sorted(values)) for identity, values in self.descendant_ids.items()}
        self.node_ids = tuple(sorted(declarations))
        self._roots = tuple(inputs.get("systems", []))
        self._source_targets = defaultdict(set)
        for identity, node in self.nodes.items():
            if self._roots and node["node_kind"] in {"facet", "aspect"} and identity in self.visible:
                location = node["location"]
                fragment = node.get("heading", {}).get("name", "") if node["node_kind"] == "aspect" else ""
                self._source_targets[(location["repository"], location["path"], fragment)].add(identity)
        self.axes, self.local_axes = {}, {}
        scope_members = defaultdict(set)
        for key, node in self.nodes.items():
            facet = key if node["node_kind"] == "facet" else node.get("owner") if node["node_kind"] == "aspect" else None
            local = {
                "facet": {facet}, "aspect": {key} if node["node_kind"] == "aspect" else set(),
                "facet_kind": {self.nodes.get(facet, {}).get("facet_kind")},
                "aspect_kind": {node.get("aspect_kind")}, "node_kind": {node["node_kind"]},
            }
            self.local_axes[key] = local
            # A shared node may participate in several Perspectives. Match all
            # axes within one participation; never join unrelated system/area pairs.
            self.axes[key] = []
            for owner in sorted(self.owners[key]):
                axes = self.scope_axes(owner)
                if node["node_kind"] == "repository":
                    axes["repository"] = {key}
                self.axes[key].append({**axes, **local})
                # Keep membership even when availability is missing: a scoped
                # query must still diagnose potentially relevant unknown scopes.
                for field, values in axes.items():
                    for value in values - {None}:
                        scope_members[field, value].add(key)
        self.scope_members = {scope: tuple(sorted(identities))
                              for scope, identities in scope_members.items()}

    def scope_axes(self, perspective):
        content = self.nodes.get(perspective, {}).get("content", {})
        system = content.get("system")
        return {
            "repository": set(self.nodes.get(system, {}).get("content", {}).get("repositories", [])),
            "system": {system}, "area": {content.get("semantic_area")},
            "perspective": {perspective},
        }

    def selected_scopes(self, selection):
        fields = {key: value for key, value in selection.items()
                  if key in {"repository", "system", "area", "perspective"}}
        candidates = set(self.availability)
        for field in ("facet", "aspect"):
            if field in selection:
                candidates &= self.owners[selection[field]]
        return {p for p in candidates
                if all(value in self.scope_axes(p)[key] for key, value in fields.items())}

    def selection_candidates(self, selection):
        """Inspect the smallest concrete inventory, or all nodes for broad queries."""
        inventories = []
        if "aspect" in selection:
            inventories.append((selection["aspect"],))
        if "facet" in selection:
            inventories.append(self.descendant_ids[selection["facet"]])
        inventories.extend(self.scope_members.get((field, selection[field]), ())
                           for field in ("perspective", "system", "area", "repository")
                           if field in selection)
        return min(inventories, key=len) if inventories else self.node_ids

    def require_node(self, identity):
        if identity in self.ambiguous:
            raise GraphAccessError("scope-unavailable", f"Identity {identity} has ambiguous declarations.",
                                   self.unavailable_diagnostics(identity))
        if identity not in self.nodes:
            raise GraphAccessError("identity-not-found", f"Identity {identity} is not in this snapshot.",
                                   self.unavailable_diagnostics(identity))
        if (identity not in self.visible or
                (self.nodes[identity]["node_kind"] == "perspective" and identity not in self.available)):
            raise GraphAccessError("scope-unavailable", f"Identity {identity} has no available Perspective scope.",
                                   self.unavailable_diagnostics(identity))
        return self.nodes[identity]

    def unavailable_diagnostics(self, identity):
        retained = [d for p in self.owners.get(identity, ())
                    for d in self.availability.get(p, {}).get("diagnostics", [])]
        if retained:
            return ordered_diagnostics(retained)
        code, message = "corpus.graph-scope-unavailable", "No Perspective availability evidence covers this identity."
        if identity in self.ambiguous:
            code, message = "corpus.graph-identity-conflict", "The identity has ambiguous node declarations."
        elif identity not in self.nodes:
            code, message = "corpus.graph-reference-unresolved", "The endpoint has no retained node declaration."
        return [diagnostic(code, message, subject=identity if ":" in identity else None,
                           location=self.nodes.get(identity, {}).get("location"))]

    def record(self, identity):
        if identity in self.claims:
            values = self.claims[identity]
            if len(values) != 1 or identity in self.nodes or identity in self.ambiguous:
                raise GraphAccessError("scope-unavailable", f"Identity {identity} is ambiguous.")
            value = values[0]
            self.require_node(value["source"])
            self.require_node(value["target"])
            return {"category": "relationship-claim", "claim": value}
        return {"category": "node", "node": self.require_node(identity)}

    def validate_selection(self, selection):
        kinds = {"repository": "repository", "system": "modeled-system", "area": "semantic-area",
                 "perspective": "perspective", "facet": "facet", "aspect": "aspect"}
        for field, value in selection.items():
            try:
                if field in kinds:
                    node = self.require_node(value)
                    if node["node_kind"] != kinds[field]:
                        raise GraphAccessError("invalid-selection", f"{field} requires a {kinds[field]} identity.")
                elif (field.replace("_", "-"), value) not in self.registries:
                    raise GraphAccessError("invalid-selection", f"Unknown {field}: {value}.")
            except GraphAccessError as exc:
                exc.argument = "/selection/" + field
                raise

    def validate_endpoint_perspectives(self, query):
        """Reject explicitly unavailable scopes even without retained declarations."""
        for field in ("source_perspective", "target_perspective"):
            identity = getattr(query, field)
            if identity is None:
                continue
            try:
                node = self.nodes.get(identity)
                if node is not None and node["node_kind"] != "perspective":
                    raise GraphAccessError("invalid-selection", f"{field} requires a Perspective identity.")
                availability = self.availability.get(identity)
                if availability is not None and not availability["available"]:
                    diagnostics = availability.get("diagnostics", []) or [diagnostic(
                        "corpus.graph-scope-unavailable", "The selected Perspective is unavailable.", subject=identity)]
                    raise GraphAccessError("scope-unavailable", f"Perspective {identity} is unavailable.", diagnostics)
                self.require_node(identity)
            except GraphAccessError as exc:
                exc.argument = "/" + field
                raise

    def matches(self, identity, selection, *, available_only=True):
        return any((not available_only or axes["perspective"] & self.available)
                   and all(value in axes[key] for key, value in selection.items())
                   for axes in self.axes[identity])

    def matching_perspectives(self, identity, selection, *, available_only=True):
        """Keep every selected axis within the same Perspective participation."""
        return tuple(sorted(p for axes in self.axes[identity]
                            if all(value in axes[key] for key, value in selection.items())
                            for p in axes["perspective"] if not available_only or p in self.available))

    def unclassified_matches(self, identity, selection):
        """Report unknown ownership only when it can affect this selection.

        Concrete scopes require participation evidence. Broad kind selections
        still disclose identities that cannot be classified into a scope.
        """
        if self.owners.get(identity):
            return self.matches(identity, selection, available_only=False)
        if set(selection) & {"repository", "system", "area", "perspective", "facet", "aspect"}:
            return False
        local = self.local_axes.get(identity)
        # Ambiguous declarations have no selected local axes; keep the conflict
        # visible in broad queries instead of choosing one declaration.
        return local is None or all(value in local[key] for key, value in selection.items())

    def descendants(self, identity):
        return self.descendant_ids[identity]

    def neighbors(self, identity, direction):
        streams = []
        if direction in {"outgoing", "both"}:
            streams.append(((r, endpoints(r)[1], "outgoing") for r in self.outgoing.get(identity, ())))
        if direction in {"incoming", "both"}:
            streams.append(((r, endpoints(r)[0], "incoming") for r in self.incoming.get(identity, ())))
        return merge(*streams, key=lambda item: (self.connection_key(item[0]), item[2]))

    def connection_key(self, record):
        payload = record.get("claim", record.get("edge", record.get("reference")))
        retained = self._connection_keys.get(id(payload))
        return retained if retained is not None else connection_key(record)

    def order_key(self, record):
        """Use compact keys; paths reference cached connection keys without JSON copies."""
        category = record["category"]
        if category == "node":
            return category, record["node"]["id"]
        if category == "match":
            return category, record["identity"]
        if category == "file-evidence":
            source = record["source_file"]
            return (category, source["repository"], source["path"], source.get("revision", ""),
                    record["source_reference"]["id"], record["consumer_kind"], record["consumer_id"], record["evidence_index"])
        if category == "registry":
            return category, record["definition"]["category"], record["definition"]["id"]
        if category == "path":
            return (category, tuple(self.connection_key(r) for r in record["connections"]),
                    tuple(record["directions"]), tuple(record["nodes"]))
        if category == "derived":
            return category, record["source"], record["target"], record["connection_category"], record["predicate"] or ""
        return category, self.connection_key(record)

    def facet(self, identity):
        node = self.nodes.get(identity, {})
        return identity if node.get("node_kind") == "facet" else node.get("owner") if node.get("node_kind") == "aspect" else None

    def navigation_target(self, source, href):
        """Resolve explicit corpus addresses against retained, available nodes.

        This resolves a navigation destination only. It never creates a typed
        reference or Relationship Claim from an ordinary Markdown link.
        """
        if not href.startswith("corpus:"):
            return None
        address = href.removeprefix("corpus:")
        if not address.startswith("/"):
            return address if address in self.visible else None
        path, _, fragment = address[1:].partition("#")
        if any(part in {"", ".", ".."} for part in path.split("/")):
            return None
        targets = set()
        for context in self._roots:
            root = PurePosixPath(context["path"]).parent
            if context["repository"] == source.repository and PurePosixPath(source.path).is_relative_to(root):
                targets.update(self._source_targets.get((source.repository, str(root / path), fragment), ()))
        return next(iter(targets)) if len(targets) == 1 else None
