package corpus_examples.architecture.graph_test

import data.corpus_examples.architecture.graph
import rego.v1

location := {"repository": "repo:example", "path": "architecture.md", "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}}

node(id, kind, content) := {"id": id, "node_kind": kind, "content": content, "location": location}
aspect(id, owner, kind, content) := object.union(node(id, "aspect", content), {"owner": owner, "aspect_kind": kind, "evidence": []})
facet(id, kind, owner, title) := object.union(node(id, "facet", {"title": title}), {"owner": owner, "facet_kind": kind})
with_content(node, content) := object.union(object.remove(node, ["content"]), {"content": content})
claim(id, predicate, source, target) := {"id": id, "predicate": predicate, "source": source, "target": target, "conditions": [], "evidence": [], "location": location}

perspective := node("queue-system:architecture", "perspective", {"title": "Architecture", "system": "demo:system", "semantic_area": "area:architecture", "version": "0.1.0", "depends_on": []})
decision_facet := facet("queue-system:architecture:decision/queue-capacity", "architecture:decision", perspective.id, "Choice")
subsystem := facet("queue-system:architecture:subsystem/queue", "architecture:subsystem", perspective.id, "Queue")
decision := aspect("queue-system:architecture:decision/queue-capacity:choice", decision_facet.id, "architecture:decision:choice", {"choice": {"_type": "string", "_text": "Bound the queue"}, "disposition": {"_type": "string", "_text": "adopted"}, "rationale": {"_type": "object", "_text": "Make overload visible."}})
boundary := aspect("queue-system:architecture:subsystem/queue:boundary", subsystem.id, "architecture:subsystem:boundary", {"scope": {"_type": "string", "_text": "Queue admission"}, "excludes": {"_type": "strings", "_items": ["Work execution"]}})
allocation := aspect("queue-system:architecture:subsystem/queue:responsibility-allocation", subsystem.id, "architecture:subsystem:responsibility-allocation", {"responsibilities": {"_type": "records", "_rows": [{"responsibility": "Report overload to callers", "required-outcome": "Reject excess work", "selected-or-required-by": {"$ref": decision.id}, "source-support": {"$ref": "demo:evidence/design"}}]}})
governs := claim("demo:governs", "architecture:governs", decision.id, allocation.id)

payload := {"nodes": [perspective, decision_facet, subsystem, decision, boundary, allocation], "claims": [governs], "complete": true, "registries": data.corpus_test.registries}

replacement(node, changed) := changed if node.id == changed.id

else := node

with_node(changed) := object.union(payload, {"nodes": [replacement(node, changed) | some node in payload.nodes]})
without_node(id) := object.union(payload, {"nodes": [node | some node in payload.nodes; node.id != id]})
codes(diagnostics) := {item.code | some item in diagnostics}

test_architecture_content_and_facets if {
	actual := graph.diagnostics with input as payload
	count(actual) == 0
}

test_content_rejections if {
	every changed in [
		with_content(decision, {"disposition": {"_type": "string", "_text": "adopted"}}),
		object.union(decision, {"content": {"choice": {"_type": "string", "_text": ""}, "disposition": {"_type": "string", "_text": "adopted"}}}),
		object.union(decision, {"content": {"choice": {"_type": "string", "_text": "Queue"}, "disposition": {"_type": "string", "_text": false}}}),
		object.union(decision, {"content": object.union(decision.content, {"extra": true})}),
		object.union(boundary, {"content": {"scope": {"_type": "string", "_text": "Queue"}, "excludes": {"_type": "strings", "_items": "Workers"}}}),
		object.union(boundary, {"content": {"scope": {"_type": "string", "_text": "Queue"}, "excludes": {"_type": "strings", "_items": [null]}}}),
		object.union(allocation, {"content": {"responsibility": " "}}),
	] {
		actual := graph.diagnostics with input as with_node(changed)
		codes(actual) == {"architecture.aspect-content-invalid"}
		count(actual) == 1
		some diagnostic in actual
		diagnostic.subject == changed.id
		diagnostic.location == location
	}
}

test_unknown_disposition_uses_the_model_definition if {
	changed := object.union(decision, {"content": object.union(decision.content, {"disposition": {"_type": "string", "_text": "unreviewed"}})})
	actual := graph.diagnostics with input as with_node(changed)
	codes(actual) == {"architecture.decision-disposition-invalid"}
}

test_rationale_can_be_explained_in_prose_or_table_rows if {
	rows := {"_type": "object", "_text": "", "_rows": [{"operational-consideration": "Overload", "explanation": "Make rejection visible."}]}
	changed := object.union(decision, {"content": object.union(decision.content, {"rationale": rows})})
	valid := graph.diagnostics with input as with_node(changed)
	codes(valid) == set()
	empty := object.union(changed, {"content": object.union(changed.content, {"rationale": {"_type": "object", "_text": "", "_rows": []}})})
	invalid := graph.diagnostics with input as with_node(empty)
	codes(invalid) == {"architecture.aspect-content-invalid"}
}

test_missing_definition_stops_dependent_checks_and_preserves_independent_errors if {
	changed := with_content(boundary, {})
	bad := object.union(with_node(changed), {"registries": []})
	actual := graph.diagnostics with input as bad
	codes(actual) == {"architecture.value-definition-unavailable", "architecture.aspect-content-invalid", "architecture.predicate-definition-unavailable"}
	count(actual) == 3
}

test_facet_multiplicity_rejections if {
	every id in [boundary.id, allocation.id, decision.id] {
		# Removing a relationship avoids conflating an absent Aspect with an
		# explicit reference to that same missing Aspect.
		bad := object.union(without_node(id), {"claims": []})
		actual := graph.diagnostics with input as bad
		codes(actual) == {"architecture.facet-aspects-invalid"}
	}
	every extra in [object.union(boundary, {"id": "demo:extra-boundary"}), object.union(decision, {"id": "demo:extra-choice"})] {
		bad := object.union(payload, {"nodes": array.concat(payload.nodes, [extra])})
		actual := graph.diagnostics with input as bad
		codes(actual) == {"architecture.facet-aspects-invalid"}
	}
}

test_partial_graph_does_not_assert_absence if {
	partial := object.union(without_node(boundary.id), {"complete": false})
	actual := graph.diagnostics with input as partial
	count(actual) == 0
}
