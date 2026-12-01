package corpus_examples.domain.graph_test

import data.corpus_examples.domain.graph
import rego.v1

location := {"repository": "repo:example", "path": "lifecycle.md", "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}}
active := {"id": "queue-system:domain:lifecycle/work:state", "owner": "queue-system:domain:lifecycle/work", "aspect_kind": "domain:lifecycle:state", "content": {"label": {"_type": "string", "_text": "Active"}, "terminal": {"_type": "boolean", "_value": false}}, "location": location}
done := object.union(active, {"id": "queue-system:domain:lifecycle/work:done", "content": {"label": {"_type": "string", "_text": "Done"}, "terminal": {"_type": "boolean", "_value": true}}})
transition := {"id": "queue-system:domain:lifecycle/work:complete", "owner": "queue-system:domain:lifecycle/work", "aspect_kind": "domain:lifecycle:transition", "location": location, "content": {"from": {"_type": "reference", "_value": {"$ref": "queue-system:domain:lifecycle/work:state"}}, "to": {"_type": "reference", "_value": {"$ref": "queue-system:domain:lifecycle/work:done"}}, "trigger": {"_type": "string", "_text": "Completion"}}}

test_lifecycle_multiplicity_and_partial_input if {
	facet := {"id": "queue-system:domain:lifecycle/work", "node_kind": "facet", "facet_kind": "domain:lifecycle", "content": {}, "location": location}
	state := object.union(active, {"node_kind": "aspect"})
	valid := graph.diagnostics with input as {"nodes": [facet, state], "complete": true}
	count(valid) == 0
	empty := graph.diagnostics with input as {"nodes": [facet], "complete": true}
	{item.code | some item in empty} == {"domain.lifecycle-aspects-invalid"}
	foreign := object.union(state, {"id": "demo:foreign", "aspect_kind": "architecture:decision:choice"})
	wrong := graph.diagnostics with input as {"nodes": [facet, state, foreign], "complete": true}
	{item.code | some item in wrong} == {"domain.lifecycle-aspects-invalid"}
	partial := graph.diagnostics with input as {"nodes": [facet], "complete": false}
	count(partial) == 0
}

test_lifecycle_is_valid if {
	actual := graph.diagnostics with input as {"nodes": [active, done, transition]}
	count(actual) == 0
}

test_state_types_are_not_coerced if {
	every change in [{"terminal": {"_type": "boolean", "_value": "false"}}, {"label": {"_type": "string", "_text": ""}}, {"label": {"_type": "string", "_text": " \t "}}, {"extra": true}] {
		bad := object.union(active, {"content": object.union(active.content, change)})
		actual := graph.diagnostics with input as {"nodes": [bad]}
		count(actual) == 1
		some diagnostic in actual
		diagnostic.code == "domain.state-content-invalid"
		diagnostic.subject == "queue-system:domain:lifecycle/work:state"
	}
}

test_transition_rejections if {
	every change in [
		{"from": {"_type": "reference", "_value": {"$ref": "queue-system:domain:lifecycle/work:done"}}},
		{"to": {"_type": "reference", "_value": {"$ref": "demo:missing"}}},
		{"to": {"_type": "reference", "_value": "queue-system:domain:lifecycle/work:done"}},
		{"trigger": {"_type": "string", "_text": ""}},
		{"trigger": {"_type": "string", "_text": " \t "}},
		{"extra": true},
	] {
		bad := object.union(transition, {"content": object.union(transition.content, change)})
		actual := graph.diagnostics with input as {"nodes": [active, done, bad]}
		count(actual) == 1
		some diagnostic in actual
		diagnostic.code == "domain.transition-invalid"
	}
}

test_transition_cannot_cross_lifecycles if {
	other := object.union(done, {"owner": "demo:other-lifecycle"})
	actual := graph.diagnostics with input as {"nodes": [active, other, transition]}
	count(actual) == 1
	some diagnostic in actual
	diagnostic.code == "domain.transition-invalid"
}

test_unusable_state_stops_dependent_checks_but_not_independent_errors if {
	bad_state := object.union(active, {"content": {"terminal": {"_type": "boolean", "_value": "unknown"}}})
	actual := graph.diagnostics with input as {"nodes": [bad_state, done, transition]}
	count(actual) == 1
	some diagnostic in actual
	diagnostic.code == "domain.state-content-invalid"
	bad_transition := object.union(transition, {"content": {"trigger": {"_type": "string", "_text": ""}}})
	independent := graph.diagnostics with input as {"nodes": [bad_state, done, bad_transition]}
	count(independent) == 2
}
