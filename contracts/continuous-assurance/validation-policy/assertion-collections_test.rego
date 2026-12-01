# Unit tests for assertion-collections.rego, using a synthetic Semantic Area.
# Exercise content and gap rules, kind registration, subject cardinality,
# references, evidence, relationships, knowledge states, source-derived accounts,
# complete/partial graph behavior, and source encoding.
# These call the shared helpers directly; package integration and the Python
# evaluator's execution boundary are tested under tests/integration/integrity/.
package corpus.assertion_collections_test

import data.corpus.assertion_collections as collections
import rego.v1

fields := {
	"sample:subject:claim": {"claims": "strings", "conditions": "strings", "qualifications": "strings"},
	"sample:subject:scope": {"scope": "strings", "qualifications": "strings"},
	"sample:boundary:rule": {"rules": "strings", "qualifications": "strings"},
}

location := {"repository": "repo:sample", "path": "subject.md"}

perspective := {
	"id": "system:sample", "node_kind": "perspective", "location": location,
	"content": {"semantic_area": "area:sample"},
}

facet := {
	"id": "system:sample:first", "node_kind": "facet", "location": location,
	"facet_kind": "sample:subject", "owner": perspective.id,
}

claim := {
	"id": "system:sample:first:claim", "node_kind": "aspect", "location": location,
	"aspect_kind": "sample:subject:claim", "owner": facet.id,
	"content": {
		"claims": {"_type": "strings", "_items": ["Release freezes membership."]}, "conditions": {"_type": "strings", "_items": ["After acceptance."]},
		"references": {"_type": "references", "_items": []}, "qualifications": {"_type": "strings", "_items": []},
	},
	"evidence": ["source:sample"],
}

source := {"id": "source:sample", "node_kind": "source-reference"}

graph(nodes) := {"complete": true, "nodes": nodes}

diagnostics(payload) := collections.graph_diagnostics(payload, "sample", fields, {"sample", "upstream"}, 2)

codes(issues) := {d.code | some d in issues}

# Replace content as a whole; object.union alone merges nested objects and would
# restore missing fields in the invalid-content fixtures.
with_content(node, content) := object.union(object.remove(node, {"content"}), {"content": content})

test_evidenced_claim_and_qualified_gap_are_valid if {
	gap := object.union(claim, {
		"content": {"claims": {"_type": "strings", "_items": []}, "conditions": {"_type": "strings", "_items": []}, "references": {"_type": "references", "_items": []}, "qualifications": {"_type": "strings", "_items": ["Evidence is unavailable."]}},
		"evidence": [],
	})
	qualified := object.union(claim, {
		"content": object.union(claim.content, {"qualifications": {"_type": "strings", "_items": ["Historical evidence only."]}}),
		"evidence": [],
	})
	every node in [claim, gap, qualified] {
		diagnostics(graph([perspective, facet, node, source])) == set()
	}
}

test_caller_supplies_the_assertion_field_names if {
	node := with_content(claim, {"notes": {"_type": "strings", "_items": ["An independently named assertion field."]}, "references": {"_type": "references", "_items": []}, "qualifications": {"_type": "strings", "_items": []}})
	custom_fields := {claim.aspect_kind: {"notes": "strings", "qualifications": "strings"}}
	collections.graph_diagnostics(graph([facet, node, source]), "sample", custom_fields, {"sample"}, 1) == set()
}

test_content_shape_and_typed_reference_rejections if {
	invalid_contents := [
		object.remove(claim.content, {"conditions"}),
		object.remove(claim.content, {"references"}),
		object.remove(claim.content, {"qualifications"}),
		object.union(claim.content, {"extra": []}),
		object.union(claim.content, {"claims": {"_type": "string", "_text": "Not an array"}}),
		object.union(claim.content, {"conditions": {"_type": "strings", "_items": [7]}}),
		object.union(claim.content, {"claims": {"_type": "strings", "_items": [" \t"]}}),
		object.union(claim.content, {"qualifications": {"_type": "string", "_text": "Not an array"}}),
		object.union(claim.content, {"qualifications": {"_type": "strings", "_items": [""]}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": {"$ref": claim.id}}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [claim.id]}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": " "}]}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": claim.id, "label": "Extra"}]}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": claim.id}, {"$ref": claim.id}]}}),
	]
	every content in invalid_contents {
		node := with_content(claim, content)
		codes(diagnostics(graph([node, source]))) == {"sample.aspect-content-invalid"}
	}
}

test_absent_claims_or_evidence_require_a_qualification if {
	empty_claim := object.union(claim, {"content": {"claims": {"_type": "strings", "_items": []}, "conditions": {"_type": "strings", "_items": []}, "references": {"_type": "references", "_items": []}, "qualifications": {"_type": "strings", "_items": []}}})
	unsubstantiated := object.union(claim, {"evidence": []})
	every node in [empty_claim, unsubstantiated] {
		codes(diagnostics(graph([node, source]))) == {"sample.aspect-content-invalid"}
	}
}

test_unregistered_kinds_report_their_owning_area_and_location if {
	unknown_facet := object.union(facet, {"facet_kind": "sample:unknown"})
	unknown_aspect := object.union(claim, {"aspect_kind": "sample:subject:unknown"})
	every node in [unknown_facet, unknown_aspect] {
		actual := collections.kind_issues(graph([node]), "sample", fields)
		actual == {{
			"owner": "sample", "code": "sample.kind-unregistered", "severity": "error",
			"subject": node.id, "location": location,
			"message": "The kind is not declared by the selected Semantic Model.",
		}}
	}
}

test_other_area_kinds_are_left_to_their_policies if {
	other_facet := object.union(facet, {"facet_kind": "sample-other:unknown"})
	other_aspect := object.union(claim, {"aspect_kind": "sample-other:unknown:claim"})
	diagnostics(graph([other_facet, other_aspect])) == set()
}

test_subjects_share_a_kind_and_use_only_applicable_aspects if {
	second_facet := object.union(facet, {"id": "system:sample:second"})
	second_claim := object.union(claim, {"id": "system:sample:second:claim", "owner": second_facet.id})

	# Neither subject needs the separately registered scope Aspect.
	diagnostics(graph([perspective, facet, claim, second_facet, second_claim, source])) == set()
}

test_empty_duplicate_or_unrelated_aspects_are_rejected if {
	duplicate := object.union(claim, {"id": "system:sample:first:duplicate"})
	unrelated := object.union(claim, {"aspect_kind": "sample:boundary:rule"})
	every aspects in [[], [claim, duplicate], [unrelated]] {
		payload := graph(array.concat([facet], aspects))
		actual := collections.facet_issues(payload, "sample", fields)
		codes(actual) == {"sample.facet-aspects-invalid"}
		{d.subject | some d in actual} == {facet.id}
	}
}

test_facet_limit_counts_distinct_kinds_and_belongs_to_the_caller if {
	second := object.union(facet, {"id": "system:sample:second"})
	boundary := object.union(facet, {"id": "system:sample:boundary", "facet_kind": "sample:boundary"})
	payload := graph([perspective, facet, second, boundary])
	collections.perspective_issues(payload, "sample", 2) == set()
	actual := collections.perspective_issues(payload, "sample", 1)
	codes(actual) == {"sample.perspective-facets-invalid"}
	{d.subject | some d in actual} == {perspective.id}
	collections.perspective_issues(payload, "other", 1) == set()
}

test_references_resolve_to_own_or_declared_upstream_aspects if {
	upstream := object.union(claim, {"id": "upstream:claim", "owner": "upstream:subject", "aspect_kind": "upstream:subject:claim"})
	node := object.union(claim, {"content": object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": claim.id}, {"$ref": upstream.id}]}})})
	diagnostics(graph([facet, node, upstream, source])) == set()
}

test_missing_wrong_kind_and_out_of_scope_references_are_rejected if {
	foreign := object.union(claim, {"id": "foreign:claim", "owner": "foreign:subject", "aspect_kind": "foreign:subject:claim"})
	every identity in ["missing", source.id, facet.id, foreign.id] {
		node := object.union(claim, {"content": object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": identity}]}})})
		actual := diagnostics(graph([facet, node, foreign, source]))
		codes(actual) == {"sample.reference-invalid"}
		{d.subject | some d in actual} == {claim.id}
	}

	# Upstream permission also comes from the caller, not an area-name convention.
	upstream := object.union(foreign, {"aspect_kind": "upstream:subject:claim"})
	node := object.union(claim, {"content": object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": upstream.id}]}})})
	codes(collections.reference_issues(graph([node, upstream]), "sample", fields, {"sample"})) == {"sample.reference-invalid"}
}

test_evidence_must_resolve_to_a_source_reference if {
	every identity in ["missing", claim.id, facet.id] {
		node := object.union(claim, {"evidence": [identity]})
		actual := diagnostics(graph([facet, node, source]))
		codes(actual) == {"sample.evidence-invalid"}
		{d.subject | some d in actual} == {claim.id}
	}
}

test_independent_graph_faults_aggregate if {
	unknown := object.union(claim, {"id": "unknown", "aspect_kind": "sample:unknown:claim"})
	bad_content := object.union(with_content(claim, {}), {"id": "bad-content"})
	bad_evidence := object.union(claim, {"id": "bad-evidence", "evidence": ["missing"]})
	actual := diagnostics(graph([unknown, bad_content, bad_evidence, source]))
	{[d.subject, d.code] | some d in actual} == {
		["unknown", "sample.kind-unregistered"],
		["bad-content", "sample.aspect-content-invalid"],
		["bad-evidence", "sample.evidence-invalid"],
	}
	every d in actual {
		d.owner == "sample"
		d.severity == "error"
		d.location == location
		is_string(d.message)
		count(d.message) > 0
	}
}

test_partial_graph_defers_checks_that_need_complete_scope if {
	empty_facet := object.union(facet, {"id": "empty"})
	boundary := object.union(facet, {"id": "boundary", "facet_kind": "sample:boundary"})
	node := object.union(claim, {
		"content": object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": "missing"}]}}),
		"evidence": ["missing"],
	})
	complete := graph([perspective, facet, empty_facet, boundary, node])
	actual := collections.graph_diagnostics(complete, "sample", fields, {"sample"}, 1)
	codes(actual) == {
		"sample.facet-aspects-invalid", "sample.perspective-facets-invalid",
		"sample.reference-invalid", "sample.evidence-invalid",
	}
	partial := object.union(complete, {"complete": false})
	collections.graph_diagnostics(partial, "sample", fields, {"sample"}, 1) == set()
}

test_partial_graph_still_checks_local_kinds_and_content if {
	unknown := object.union(claim, {"id": "unknown", "aspect_kind": "sample:unknown:claim"})
	invalid := with_content(claim, {})
	partial := {"complete": false, "nodes": [unknown, invalid]}
	codes(diagnostics(partial)) == {"sample.kind-unregistered", "sample.aspect-content-invalid"}
}

test_invalid_content_prevents_cascading_reference_diagnostics if {
	node := object.union(claim, {
		"content": object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": "missing", "extra": true}]}}),
		"evidence": ["missing"],
	})
	codes(diagnostics(graph([node]))) == {"sample.aspect-content-invalid", "sample.evidence-invalid"}
}

span := {"start": {"line": 3, "column": 1}, "end": {"line": 10, "column": 1}}

fact := {"kind": "code", "info": "corpus", "text": "form: aspect", "span": span}

source_location := object.union(location, {"path": "sample/subject/example.md"})
source_payload(facts) := {"documents": [{"source": source_location, "facts": facts}]}

test_structural_aspects_are_accepted if {
	collections.source_diagnostics(source_payload([{"kind": "heading", "text": "Claim", "level": 2}]), "sample") == set()
}

test_source_filter_leaves_other_areas_and_ordinary_code_to_their_owners if {
	ignored := [object.union(fact, {"kind": "paragraph"}), object.union(fact, {"info": "yaml"})]
	collections.source_diagnostics(source_payload(ignored), "sample") == set()
	collections.source_diagnostics(source_payload([fact]), "sample-other") == set()
}

test_text_sections_preserve_prose_and_gap_semantics if {
	rich_fields := {claim.aspect_kind: {"claims": "string", "conditions": "strings", "qualifications": "string"}}
	content := {"claims": {"_type": "string", "_text": "First paragraph.\n\nSecond paragraph."}, "conditions": {"_type": "strings", "_items": []}, "references": {"_type": "references", "_items": []}, "qualifications": {"_type": "string", "_text": "None."}}
	node := with_content(claim, content)
	collections.graph_diagnostics(graph([facet, node, source]), "sample", rich_fields, {"sample"}, 1) == set()
	every changed in [
		object.union(content, {"claims": {"_type": "strings", "_items": []}}),
		object.union(content, {"claims": {"_type": "string", "_text": " "}}),
		object.union(content, {"claims": {"_type": "string", "_text": "None."}}),
		object.union(content, {"qualifications": {"_type": "strings", "_items": []}}),
	] {
		invalid := with_content(claim, changed)
		codes(collections.graph_diagnostics(graph([invalid, source]), "sample", rich_fields, {"sample"}, 1)) == {"sample.aspect-content-invalid"}
	}
	gap := object.union(with_content(claim, object.union(content, {"claims": {"_type": "string", "_text": "None."}, "qualifications": {"_type": "string", "_text": "Unknown; no current evidence."}})), {"evidence": []})
	collections.graph_diagnostics(graph([facet, gap]), "sample", rich_fields, {"sample"}, 1) == set()
}

# Display labels and empty headings carry no knowledge. Typed scalar values
# and nested accounts do, including the explicit boolean value false.
test_profile_sections_distinguish_metadata_from_supplied_content if {
	empty := {"_type": "object", "_heading": "A meaningful-looking title", "_text": "None.", "_sections": {}}
	not collections.supplied(empty)
	child := {"_type": "string", "_text": "None."}
	not collections.supplied(object.union(empty, {"_sections": {"child": child}}))
	every value in [
		{"_type": "boolean", "_value": false},
		{"_type": "reference", "_value": {"$ref": "example:subject"}},
		{"_type": "records", "_rows": [{"label": "Observed"}]},
		{"_type": "string", "_text": "The cause remains unknown."},
	] {
		collections.supplied(object.union(empty, {"_sections": {"child": value}}))
	}
}

test_profile_registry_supplies_field_types_without_cross_area_leakage if {
	payload := {"registries": [
		{"category": "aspect-kind", "id": "sample:subject:claim", "field_types": {"checks": "object", "references": "references"}},
		{"category": "aspect-kind", "id": "another:subject:claim", "field_types": {"foreign": "strings"}},
	]}
	collections.profile_fields(payload, "sample") == {"sample:subject:claim": {"checks": "object"}}
	collections.reference_values({"_type": "references", "_items": [{"$ref": "example:subject"}]}) == [{"$ref": "example:subject"}]
}

test_unavailable_profile_defers_dependent_checks_and_keeps_independent_limits if {
	third := object.union(facet, {"id": "third", "facet_kind": "sample:third"})
	boundary := object.union(facet, {"id": "boundary", "facet_kind": "sample:boundary"})
	payload := graph([perspective, facet, boundary, third, claim, source])
	actual := collections.graph_diagnostics(payload, "sample", {}, {"sample"}, 2)
	codes(actual) == {"sample.perspective-facets-invalid"}
	partial := object.union(payload, {"complete": false})
	collections.graph_diagnostics(partial, "sample", {}, {"sample"}, 2) == set()
}

test_unavailable_area_profile_does_not_suppress_another_area if {
	invalid := with_content(claim, {})
	payload := graph([invalid, source])
	unavailable := collections.graph_diagnostics(payload, "other", {}, {"other"}, 2)
	available := collections.graph_diagnostics(payload, "sample", fields, {"sample"}, 2)
	codes(unavailable | available) == {"sample.aspect-content-invalid"}
}

test_unwrapped_fields_are_not_an_accepted_profile_encoding if {
	not collections.assertion_value("An old text field.", "string")
	not collections.assertion_value(["An old collection."], "strings")
	not collections.supplied("An old text field.")
	not collections.supplied(["An old collection."])
	not collections.reference_values([])
}

test_relationship_fields_report_independent_faults_at_the_claim_location if {
	relationship := {"id": "example:claim", "predicate": "sample:related", "context": "Only the recorded scope.", "evidence": ["example:evidence"], "location": claim.location}
	collections.relationship_diagnostics({"claims": [relationship]}, "sample") == set()
	every example in [
		{"claim": object.remove(relationship, ["context"]), "codes": {"sample.relationship-context-required"}},
		{"claim": object.union(relationship, {"context": "  "}), "codes": {"sample.relationship-context-required"}},
		{"claim": object.union(relationship, {"evidence": []}), "codes": {"sample.relationship-evidence-required"}},
		{"claim": object.remove(object.union(relationship, {"evidence": []}), ["context"]), "codes": {"sample.relationship-context-required", "sample.relationship-evidence-required"}},
	] {
		actual := collections.relationship_diagnostics({"claims": [example.claim]}, "sample")
		codes(actual) == example.codes
		every d in actual { d.subject == relationship.id; d.location == relationship.location; d.owner == "sample"}
	}
}

test_relationship_fields_are_independent_of_registry_faults_and_other_areas if {
	relationship := {"id": "example:claim", "predicate": "sample:related", "evidence": [], "location": claim.location}
	definition := {"category": "predicate", "id": relationship.predicate}
	every inventory in [[], [definition], [definition, definition]] {
		payload := {"claims": [relationship], "registries": inventory}
		codes(collections.relationship_diagnostics(payload, "sample")) == {"sample.relationship-context-required", "sample.relationship-evidence-required"}
		collections.relationship_diagnostics(payload, "sam") == set()
		collections.relationship_diagnostics(payload, "other") == set()
	}
}

# The opt-in helper's unit matrix owns state-dependent support requirements.
# Maintained package tests exercise the actual profiles and reader failures.
knowledge_fields := {claim.aspect_kind: {
	"meaning": "string", "knowledge-state": "string",
	"entry-points": "references", "qualifications": "strings",
}}

knowledge_node := with_content(claim, {
	"meaning": {"_type": "string", "_text": "One bounded proposition."},
	"knowledge-state": {"_type": "string", "_text": "source-observed"},
	"entry-points": {"_type": "references", "_items": [{"$ref": source.id}]},
	"references": {"_type": "references", "_items": []},
	"qualifications": {"_type": "strings", "_items": ["Only the inspected operation."]},
})

support_states := {"source-observed", "source-inferred", "absent", "not-applicable"}
endpoint_states := {"source-observed", "source-inferred"}
knowledge_graph(nodes, claims) := {"nodes": nodes, "claims": claims, "complete": false}
knowledge_codes(payload) := codes(collections.knowledge_state_diagnostics(payload, "sample", knowledge_fields, support_states, endpoint_states))

test_knowledge_support_and_gap_states if {
	every state in support_states {
		node := with_content(knowledge_node, object.union(knowledge_node.content, {"knowledge-state": {"_text": state}}))
		knowledge_codes(knowledge_graph([node], [])) == set()
	}
	every state in {"unknown", "uninvestigated", "deferred"} {
		node := object.union(
			with_content(knowledge_node, object.union(knowledge_node.content, {
				"knowledge-state": {"_text": state},
				"meaning": {"_text": "None."}, "entry-points": {"_items": []},
			})),
			{"evidence": []},
		)
		knowledge_codes(knowledge_graph([node], [])) == set()
	}
}

test_knowledge_faults_aggregate_without_complete_graph if {
	every qualification in [[], ["None."], [" "]] {
		node := object.union(
			with_content(knowledge_node, object.union(knowledge_node.content, {
				"meaning": {"_text": "None."}, "entry-points": {"_items": []},
				"qualifications": {"_items": qualification},
			})),
			{"evidence": []},
		)
		knowledge_codes(knowledge_graph([node], [])) == {
			"sample.support-required", "sample.entry-point-required",
			"sample.account-required", "sample.qualification-required",
		}
	}
}

test_knowledge_endpoint_states_and_missing_targets if {
	link := {
		"id": "sample:link", "predicate": "sample:connects",
		"source": knowledge_node.id, "target": "upstream:account", "location": location,
	}
	every state in support_states | {"unknown", "uninvestigated", "deferred"} {
		target := {
			"id": link.target, "node_kind": "aspect", "aspect_kind": "upstream:subject:account",
			"content": {"knowledge-state": {"_text": state}},
		}
		expected := {"sample.relationship-unexamined" | not state in endpoint_states}
		knowledge_codes(knowledge_graph([knowledge_node, target], [link])) == expected
	}
	knowledge_codes(knowledge_graph([knowledge_node], [link])) == set()
}

test_knowledge_helper_waits_for_a_usable_profile if {
	collections.knowledge_state_diagnostics(knowledge_graph([knowledge_node], []), "sample", {}, support_states, endpoint_states) == set()
}

# Source-derived profiles qualify every retained account through the area policy.
account_diagnostics(payload) := collections.source_account_diagnostics(payload, "sample", fields, {"sample", "upstream"}, 2)

test_source_accounts_allow_optional_context_without_relaxing_support if {
	every omitted in [{"references"}, {"qualifications"}, {"references", "qualifications"}] {
		node := with_content(claim, object.remove(claim.content, omitted))
		account_diagnostics(graph([facet, node, source])) == set()
		unsupported := object.union(node, {"evidence": []})
		codes(account_diagnostics(graph([facet, unsupported, source]))) == {"sample.support-required"}
	}
}

test_optional_subject_field_is_scoped_to_its_aspect_and_typed_when_present if {
	scope_kind := "sample:subject:scope"
	definitions := object.union(fields, {scope_kind: {"conditions": "strings"}})
	optional := {claim.aspect_kind: {"conditions"}}
	without_conditions := with_content(claim, object.remove(claim.content, {"conditions"}))
	scope := object.union(with_content(claim, {"scope": claim.content.claims}), {
		"id": "system:sample:first:scope", "aspect_kind": scope_kind,
	})
	payload := graph([facet, without_conditions, scope, source])
	issues := collections.source_account_diagnostics_with_optional_fields(payload, "sample", definitions, {"sample"}, 2, optional)
	{[d.subject, d.code] | some d in issues} == {[scope.id, "sample.aspect-content-invalid"]}

	malformed := object.union(without_conditions, {"content": {"conditions": {"_type": "string", "_text": "Wrong type"}}})
	actual := collections.source_account_diagnostics_with_optional_fields(graph([facet, malformed, source]), "sample", definitions, {"sample"}, 2, optional)
	codes(actual) == {"sample.aspect-content-invalid"}
}

test_source_account_content_faults_do_not_cascade_into_reference_or_account_faults if {
	invalid_contents := [
		object.remove(claim.content, {"claims"}),
		object.union(claim.content, {"extra": []}),
		object.union(claim.content, {"claims": {"_type": "string", "_text": "Wrong declared type"}}),
		object.union(claim.content, {"qualifications": {"_type": "string", "_text": "Wrong declared type"}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": "not an array"}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [7]}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": "missing", "extra": true}]}}),
		object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": "missing"}, {"$ref": "missing"}]}}),
	]
	every content in invalid_contents {
		node := with_content(claim, content)
		codes(account_diagnostics(graph([facet, node, source]))) == {"sample.aspect-content-invalid"}
	}
}

test_source_accounts_defer_resolution_on_partial_graphs_but_keep_independent_faults if {
	node := with_content(claim, object.union(claim.content, {"references": {"_type": "references", "_items": [{"$ref": "missing"}]}}))
	complete := graph([facet, node, source])
	codes(account_diagnostics(complete)) == {"sample.reference-invalid"}
	account_diagnostics(object.union(complete, {"complete": false})) == set()
	unsupported := object.union(node, {"evidence": [], "content": {"claims": {"_items": []}}})
	partial := object.union(graph([facet, unsupported]), {"complete": false})
	codes(account_diagnostics(partial)) == {"sample.support-required", "sample.account-required"}
	malformed := with_content(unsupported, object.union(unsupported.content, {"qualifications": {"_type": "string", "_text": "wrong type"}}))
	codes(account_diagnostics(object.union(graph([malformed]), {"complete": false}))) == {
		"sample.support-required", "sample.account-required", "sample.aspect-content-invalid",
	}
}

test_missing_source_support_reports_once_despite_many_incident_relationships if {
	unsupported := object.union(claim, {"evidence": []})
	claims := [{"id": sprintf("relation-%d", [n]), "source": claim.id, "target": claim.id, "predicate": "sample:relates"} | some n in numbers.range(1, 20)]
	payload := object.union(graph([facet, unsupported, source]), {"claims": claims})
	actual := account_diagnostics(payload)
	count(actual) == 1
	codes(actual) == {"sample.support-required"}
}

test_source_accounts_defer_field_checks_but_keep_independent_limits if {
	invalid := with_content(claim, {})
	collections.source_account_diagnostics(graph([facet, invalid]), "sample", {}, {"sample"}, 1) == set()
	boundary := object.union(facet, {"id": "boundary", "facet_kind": "sample:boundary"})
	payload := graph([perspective, facet, boundary, invalid])
	codes(collections.source_account_diagnostics(payload, "sample", {}, {"sample"}, 1)) == {"sample.perspective-facets-invalid"}
	collections.source_account_diagnostics(object.union(payload, {"complete": false}), "sample", {}, {"sample"}, 1) == set()
}
