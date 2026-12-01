package corpus.integrity.relationships

import data.corpus.integrity.facts
import rego.v1

permitted_claim(r, source, target) if {
	source.node_kind in {"facet", "aspect"}
	target.node_kind in {"facet", "aspect"}
	source.node_kind in r.source_kinds
	target.node_kind in r.target_kinds
	aspect_endpoint(source, object.get(r, "source_aspect_kinds", []))
	aspect_endpoint(target, object.get(r, "target_aspect_kinds", []))
	facet_endpoint(source, object.get(r, "source_facet_kinds", []))
	facet_endpoint(target, object.get(r, "target_facet_kinds", []))
}

aspect_endpoint(n, _) if n.node_kind != "aspect"
aspect_endpoint(n, permitted) if n.aspect_kind in permitted

facet_endpoint(n, _) if n.node_kind != "facet"
facet_endpoint(n, permitted) if n.facet_kind in permitted

diagnostics contains facts.issue(c.id, c.location, "corpus.relationship-endpoint-invalid", "Claim endpoints must satisfy the predicate's node, Facet and Aspect kinds in the declared direction.") if {
	some c in input.claims
	r := facts.registry("predicate", c.predicate)
	source := facts.node(c.source)
	target := facts.node(c.target)
	facts.classified(source)
	facts.classified(target)
	not permitted_claim(r, source, target)
}

permitted_pair(e, r) if {
	source := facts.node(e.source)
	target := facts.node(e.target)
	some pair in r.endpoint_pairs
	pair.source_kind == source.node_kind
	pair.target_kind == target.node_kind
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.relationship-endpoint-invalid", "The structural predicate does not permit this source/target kind pair.") if {
	some e in input.structural_edges
	r := facts.registry("predicate", e.predicate)
	facts.classified(facts.node(e.source))
	facts.classified(facts.node(e.target))
	not permitted_pair(e, r)
}

diagnostics contains facts.issue(c.id, c.location, "corpus.relationship-scope-invalid", "The predicate prohibits crossing Perspectives.") if {
	some c in input.claims
	r := facts.registry("predicate", c.predicate)
	not r.cross_perspective
	source := facts.node(c.source)
	target := facts.node(c.target)
	facts.perspective_scoped(source)
	facts.perspective_scoped(target)
	facts.classified(source)
	facts.classified(target)
	facts.perspective(source).id != facts.perspective(target).id
}

diagnostics contains facts.issue(c.id, c.location, "corpus.relationship-scope-invalid", "The predicate prohibits crossing repositories.") if {
	some c in input.claims
	r := facts.registry("predicate", c.predicate)
	not r.cross_repository
	source := facts.node(c.source)
	target := facts.node(c.target)
	facts.classified(source)
	facts.classified(target)
	source.location.repository != target.location.repository
}

# Each predicate defines its own graph. Do not combine unrelated predicates or
# include Semantic Area dependency edges when checking modeled cycles.
cycle_edges(predicate) := [c |
	some c in input.claims
	c.predicate == predicate
	r := facts.registry("predicate", predicate)
	source := facts.node(c.source)
	target := facts.node(c.target)
	facts.classified(source)
	facts.classified(target)
	permitted_claim(r, source, target)
]

diagnostics contains facts.issue(c.id, c.location, "corpus.relationship-cycle", "This Claim participates in a cycle forbidden by its predicate.") if {
	some c in input.claims
	r := facts.registry("predicate", c.predicate)
	r.cycles == "forbidden"
	edges := cycle_edges(c.predicate)
	c in edges
	facts.cyclic(c, edges)
}
