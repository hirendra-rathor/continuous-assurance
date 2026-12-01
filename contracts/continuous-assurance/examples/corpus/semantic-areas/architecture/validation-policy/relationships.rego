package corpus_examples.architecture.graph

import rego.v1

relationship_predicates := {"architecture:governs", "architecture:superseded-by"}

node_for(id) := matches[0] if {
	matches := [node | some node in input.nodes; node.id == id]
	count(matches) == 1
}

resolved(claim) if {
	node_for(claim.source)
	node_for(claim.target)
}

predicate_for(id) := matches[0] if {
	matches := [record | some record in input.registries; record.category == "predicate"; record.id == id]
	count(matches) == 1
}

typed(claim) if {
	definition := predicate_for(claim.predicate)
	source := node_for(claim.source)
	target := node_for(claim.target)
	source.node_kind in definition.source_kinds
	target.node_kind in definition.target_kinds
	endpoint(source, definition, "source")
	endpoint(target, definition, "target")
}

endpoint(node, definition, side) if {
	node.node_kind == "facet"
	node.facet_kind in definition[concat("_", [side, "facet_kinds"])]
}

endpoint(node, definition, side) if {
	node.node_kind == "aspect"
	node.aspect_kind in definition[concat("_", [side, "aspect_kinds"])]
}

perspective(node) := owner.id if {
	node.node_kind == "facet"
	owner := node_for(node.owner)
	owner.node_kind == "perspective"
	owner.content.semantic_area == "area:architecture"
}

perspective(node) := owner.id if {
	node.node_kind == "aspect"
	facet := node_for(node.owner)
	facet.node_kind == "facet"
	owner := node_for(facet.owner)
	owner.node_kind == "perspective"
	owner.content.semantic_area == "area:architecture"
}

context_available(claim) if {
	perspective(node_for(claim.source))
	perspective(node_for(claim.target))
}

same_perspective(claim) if {
	perspective(node_for(claim.source)) == perspective(node_for(claim.target))
}

diagnostics contains issue(claim, "architecture.relationship-endpoint-unavailable", "Relationship checks require unique source and target nodes in the supplied graph.") if {
	some claim in input.claims
	claim.predicate in relationship_predicates
	not resolved(claim)
}

diagnostics contains issue(claim, "architecture.predicate-definition-unavailable", "Relationship checks require one selected predicate registry definition.") if {
	some claim in input.claims
	claim.predicate in relationship_predicates
	not predicate_for(claim.predicate)
}

diagnostics contains issue(claim, "architecture.relationship-kind-invalid", "The relationship's endpoint kinds must match its Semantic Model definition.") if {
	some claim in input.claims
	claim.predicate in relationship_predicates
	resolved(claim)
	predicate_for(claim.predicate)
	not typed(claim)
}

diagnostics contains issue(claim, "architecture.relationship-context-unavailable", "Relationship checks require both endpoints' Facet and Architecture Perspective.") if {
	some claim in input.claims
	claim.predicate in relationship_predicates
	typed(claim)
	not context_available(claim)
}

valid_scope(claim) if {
	same_perspective(claim)
	count(claim.conditions) == 0
}

diagnostics contains issue(claim, "architecture.relationship-scope-invalid", "This relationship is unconditional and stays within one Architecture Perspective.") if {
	some claim in input.claims
	claim.predicate in relationship_predicates
	typed(claim)
	context_available(claim)
	not valid_scope(claim)
}

diagnostics contains issue(claim, "architecture.replacement-not-adopted", "A replacement must have been adopted; a candidate cannot replace a Decision.") if {
	some claim in input.claims
	claim.predicate == "architecture:superseded-by"
	typed(claim)
	valid_scope(claim)
	usable_content(node_for(claim.source))
	target := node_for(claim.target)
	usable_content(target)
	not target.content.disposition._text in {"adopted", "superseded"}
}

outgoing_replacements(node) := [claim | some claim in input.claims; claim.predicate == "architecture:superseded-by"; claim.source == node.id]

valid_replacement_count(node) if {
	node.content.disposition._text == "superseded"
	count(outgoing_replacements(node)) == 1
}

valid_replacement_count(node) if {
	node.content.disposition._text != "superseded"
	count(outgoing_replacements(node)) == 0
}

diagnostics contains issue(node, "architecture.replacement-count-invalid", "A superseded Decision requires exactly one replacement; other Decisions have none.") if {
	input.complete
	some node in input.nodes
	node.aspect_kind == "architecture:decision:choice"
	usable_content(node)
	not valid_replacement_count(node)
}

replacement_edges contains claim if {
	some claim in input.claims
	claim.predicate == "architecture:superseded-by"
	typed(claim)
	valid_scope(claim)
	usable_content(node_for(claim.source))
	usable_content(node_for(claim.target))
}

replacement_graph := {source: targets |
	some edge in replacement_edges
	source := edge.source
	targets := {other.target | some other in replacement_edges; other.source == source}
}

diagnostics contains issue(claim, "architecture.replacement-cycle", "Replacement chains must be acyclic.") if {
	some claim in replacement_edges
	claim.source in graph.reachable(replacement_graph, {claim.target})
}
