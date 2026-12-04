package corpus_examples.architecture.relationships_test

import data.corpus_examples.architecture.graph
import data.corpus_examples.architecture.graph_test as fixture
import rego.v1

older_facet := object.union(fixture.decision_facet, {"id": "perspective:architecture:earlier-capacity"})
older := fixture.aspect("perspective:architecture:earlier-capacity:choice", older_facet.id, "architecture:decision:choice", {"choice": {"_type": "string", "_text": "Earlier queue choice"}, "disposition": {"_type": "string", "_text": "superseded"}, "rationale": {"_type": "object", "_text": "Replace the earlier choice."}})
replaces := fixture.claim("demo:replaces", "architecture:superseded-by", older.id, fixture.decision.id)
payload := object.union(fixture.payload, {"nodes": array.concat(fixture.payload.nodes, [older_facet, older]), "claims": [fixture.governs, replaces]})

test_same_perspective_governs_and_replacement if {
	actual := graph.diagnostics with input as payload
	count(actual) == 0
}

test_unavailable_endpoints_and_wrong_kinds if {
	missing := object.union(fixture.governs, {"target": "perspective:missing"})
	actual := graph.diagnostics with input as object.union(fixture.payload, {"claims": [missing]})
	fixture.codes(actual) == {"architecture.relationship-endpoint-unavailable"}
	wrong_kind := object.union(fixture.governs, {"target": fixture.boundary.id})
	wrong := graph.diagnostics with input as object.union(fixture.payload, {"claims": [wrong_kind]})
	fixture.codes(wrong) == {"architecture.relationship-kind-invalid"}
}

test_missing_context_stops_dependent_relationship_checks if {
	actual := graph.diagnostics with input as fixture.without_node(fixture.perspective.id)
	fixture.codes(actual) == {"architecture.relationship-context-unavailable"}
}

test_cross_perspective_and_conditional_claims_are_rejected if {
	other := object.union(fixture.perspective, {"id": "demo:other-perspective"})
	changed := object.union(fixture.subsystem, {"owner": other.id})
	base := fixture.with_node(changed)
	bad := object.union(base, {"nodes": array.concat(base.nodes, [other])})
	actual := graph.diagnostics with input as bad
	fixture.codes(actual) == {"architecture.relationship-scope-invalid"}
	conditional := object.union(fixture.governs, {"conditions": ["Sometimes"]})
	conditions := graph.diagnostics with input as object.union(fixture.payload, {"claims": [conditional]})
	fixture.codes(conditions) == {"architecture.relationship-scope-invalid"}
}

test_replacement_count_requires_one_for_superseded_and_none_otherwise if {
	every claims in [[], [replaces, object.union(replaces, {"id": "demo:duplicate-replacement"})]] {
		actual := graph.diagnostics with input as object.union(payload, {"claims": claims})
		fixture.codes(actual) == {"architecture.replacement-count-invalid"}
	}
	backward := object.union(replaces, {"source": fixture.decision.id, "target": older.id})
	actual := graph.diagnostics with input as object.union(payload, {"claims": [backward]})
	fixture.codes(actual) == {"architecture.replacement-count-invalid"}
	count(actual) == 2
}

test_candidate_cannot_replace_an_adopted_choice if {
	candidate := object.union(fixture.decision, {"content": object.union(fixture.decision.content, {"disposition": {"_type": "string", "_text": "candidate"}})})
	bad := object.union(payload, {"nodes": [fixture.replacement(node, candidate) | some node in payload.nodes]})
	actual := graph.diagnostics with input as bad
	fixture.codes(actual) == {"architecture.replacement-not-adopted"}
}

test_self_reference_and_replacement_cycle_are_rejected if {
	self := object.union(replaces, {"target": older.id})
	actual := graph.diagnostics with input as object.union(payload, {"claims": [self]})
	fixture.codes(actual) == {"architecture.replacement-cycle"}
	count(actual) == 1
	last := object.union(fixture.decision, {"content": object.union(fixture.decision.content, {"disposition": {"_type": "string", "_text": "superseded"}, "rationale": {"_type": "object", "_text": "Replace the earlier choice."}})})
	backward := object.union(replaces, {"id": "demo:backward", "source": last.id, "target": older.id})
	bad := object.union(payload, {"nodes": [fixture.replacement(node, last) | some node in payload.nodes], "claims": [replaces, backward]})
	cycle := graph.diagnostics with input as bad
	fixture.codes(cycle) == {"architecture.replacement-cycle"}
	count(cycle) == 2
}

test_cycle_checks_stop_at_unusable_content if {
	bad := object.union(older, {"content": {"choice": {"_type": "string", "_text": "Earlier choice"}, "disposition": {"_type": "string", "_text": "unknown"}}})
	actual := graph.diagnostics with input as object.union(payload, {"nodes": [fixture.replacement(node, bad) | some node in payload.nodes]})
	fixture.codes(actual) == {"architecture.decision-disposition-invalid"}
}
