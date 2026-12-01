package corpus.integrity.kinds

import data.corpus.integrity.facts
import rego.v1

usable_registration(r) if {
	facts.registry(r.category, r.id)
	some binding in input.inputs.registries
	binding.repository == r.location.repository
	binding.path == r.location.path
}

diagnostics contains facts.issue(r.id, r.location, "corpus.graph-registry-invalid", "The registration must be unique and originate in a selected registry source.") if {
	some r in input.registries
	not usable_registration(r)
}

uses contains {"category": "node-kind", "kind": n.node_kind, "subject": n.id, "location": n.location} if some n in input.nodes
uses contains {"category": "facet-kind", "kind": n.facet_kind, "subject": n.id, "location": n.location} if some n in input.nodes
uses contains {"category": "aspect-kind", "kind": n.aspect_kind, "subject": n.id, "location": n.location} if some n in input.nodes
uses contains {"category": "predicate", "kind": c.predicate, "subject": c.id, "location": c.location} if some c in input.claims
uses contains {"category": "predicate", "kind": e.predicate, "subject": e.source, "location": e.origin} if some e in input.structural_edges

registered(use) if {
	r := facts.registry(use.category, use.kind)
	usable_registration(r)
}

diagnostics contains facts.issue(use.subject, use.location, "corpus.graph-kind-unregistered", sprintf("%s %s requires one usable governing registration.", [use.category, use.kind])) if {
	some use in uses
	not registered(use)
}

diagnostics contains facts.issue(r.id, r.location, "corpus.graph-registry-invalid", "An area-qualified registration requires its owning Semantic Area release in the selected inputs.") if {
	some r in input.registries
	contains(r.id, ":")
	not facts.release(concat(":", ["area", split(r.id, ":")[0]]))
}

# A Perspective has one governing release; newer available releases do not
# change its validity. Their currency is a separate review question.
valid_release(p) if {
	p.node_kind == "perspective"
	area := facts.node(p.content.semantic_area)
	area.node_kind == "semantic-area"
	selected := facts.release(area.id)
	selected.version == p.content.version
}

diagnostics contains facts.issue(p.id, p.location, "corpus.graph-release-invalid", "The Perspective must apply one available selected area release throughout its content.") if {
	some p in input.nodes
	p.node_kind == "perspective"
	not valid_release(p)
}

diagnostics contains facts.issue(a.id, a.location, "corpus.graph-release-invalid", "The Semantic Area must have one selected release bound to its manifest.") if {
	some a in input.nodes
	a.node_kind == "semantic-area"
	not area_binding(a)
}

area_binding(a) if {
	r := facts.release(a.id)
	r.manifest.repository == a.location.repository
	r.manifest.path == a.location.path
}

# Registry endpoint declarations must also resolve, even when no Claim yet
# uses that predicate. Their absence is not permission to guess a classification.
# A partial graph can omit an entire area's inventory after a model or profile
# failure. Index projected areas once using either kind category. Ambiguous or
# uncaptured entries still establish that an inventory was projected; their
# own faults must not hide independent missing-kind diagnostics.
endpoint_inventory_areas := {split(r.id, ":")[0] |
	some r in input.registries
	r.category in {"facet-kind", "aspect-kind"}
}

endpoint_inventory_available(kind) if object.get(input, "complete", true)
endpoint_inventory_available(kind) if split(kind, ":")[0] in endpoint_inventory_areas

uses contains {"category": "node-kind", "kind": kind, "subject": r.id, "location": r.location} if {
	some r in input.registries
	r.category == "predicate"
	some kind in array.concat(object.get(r, "source_kinds", []), object.get(r, "target_kinds", []))
}

uses contains {"category": "node-kind", "kind": kind, "subject": r.id, "location": pair.location} if {
	some r in input.registries
	some pair in object.get(r, "endpoint_pairs", [])
	some kind in [pair.source_kind, pair.target_kind]
}

uses contains {"category": "aspect-kind", "kind": kind, "subject": r.id, "location": r.location} if {
	some r in input.registries
	r.category == "predicate"
	some kind in array.concat(object.get(r, "source_aspect_kinds", []), object.get(r, "target_aspect_kinds", []))
	endpoint_inventory_available(kind)
}

uses contains {"category": "facet-kind", "kind": kind, "subject": r.id, "location": r.location} if {
	some r in input.registries
	r.category == "predicate"
	some kind in array.concat(object.get(r, "source_facet_kinds", []), object.get(r, "target_facet_kinds", []))
	endpoint_inventory_available(kind)
}

diagnostics contains facts.issue(selected.id, location, "corpus.graph-release-invalid", "A selected area release requires one corresponding Semantic Area node.") if {
	input.complete
	some selected in input.inputs.areas
	not selected_node(selected)
	location := object.union(selected.manifest, {"span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}}})
}

selected_node(selected) if facts.node(selected.id).node_kind == "semantic-area"
