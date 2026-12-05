# Unit tests of relationship endpoint, boundary, and per-predicate cycle rules.
# Fixtures are supplied graph facts; no compiler or area policy is involved.
package corpus.integrity.relationships_test

import data.corpus.integrity.facts_test as f
import data.corpus.integrity.relationships as rules
import rego.v1

test_unclassified_claim_endpoints_are_rejected_and_excluded_from_cycles if {
	every kind in ["perspective", "source-reference", "repository", "modeled-system", "semantic-area"] {
		source := f.node("context:source", kind, {})
		target := f.node("context:target", kind, {})
		predicate := object.union(object.remove(f.predicate, ["source_aspect_kinds", "target_aspect_kinds"]), {
			"source_kinds": [kind], "target_kinds": [kind], "cycles": "forbidden", "cross_perspective": true,
		})
		registries := array.concat([r | some r in f.payload.registries; r.id != predicate.id], [predicate, f.registry("node-kind", kind)])
		p := object.union(f.payload, {"nodes": [source, target], "claims": [f.claim("ab", source.id, target.id), f.claim("ba", target.id, source.id)], "structural_edges": [], "registries": registries})
		actual := rules.diagnostics with input as p
		f.codes(actual) == {"corpus.relationship-endpoint-invalid"}
		count(actual) == 2
	}
}

test_permitted_modeled_cycle_and_self_loop if {
	claims := [f.claim("ab", f.aspect("a").id, f.aspect("b").id), f.claim("ba", f.aspect("b").id, f.aspect("a").id), f.claim("aa", f.aspect("a").id, f.aspect("a").id)]
	p := object.union(f.payload, {"claims": claims, "structural_edges": []})
	rules.diagnostics == set() with input as p
}

test_forbidden_cycle_reports_only_participating_claims if {
	claims := [f.claim("ab", f.aspect("a").id, f.aspect("b").id), f.claim("ba", f.aspect("b").id, f.aspect("a").id)]
	p := object.union(f.payload, {"claims": claims, "structural_edges": [], "registries": array.concat([object.union(f.predicate, {"cycles": "forbidden"})], [r | some r in f.payload.registries; r.category != "predicate"])})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.relationship-cycle"}
	{d.subject | some d in actual} == {"claim:ab", "claim:ba"}
}

test_distinct_predicates_do_not_form_one_cycle if {
	other := object.union(f.predicate, {"id": "domain:returns", "cycles": "forbidden"})
	claims := [f.claim("ab", f.aspect("a").id, f.aspect("b").id), object.union(f.claim("ba", f.aspect("b").id, f.aspect("a").id), {"predicate": other.id})]
	p := object.union(f.payload, {"claims": claims, "registries": array.concat([object.union(f.predicate, {"cycles": "forbidden"}), other], [r | some r in f.payload.registries; r.category != "predicate"])})
	actual := rules.diagnostics with input as p
	not "corpus.relationship-cycle" in f.codes(actual)
}

test_wrong_node_and_aspect_endpoints if {
	every target in [f.facet, object.union(f.aspect("b"), {"aspect_kind": "domain:lifecycle:event"})] {
		p := object.union(f.payload, {"nodes": [f.aspect("a"), target], "claims": [f.claim("bad", f.aspect("a").id, target.id)], "registries": array.concat(f.payload.registries, [f.registry("node-kind", "facet"), f.registry("facet-kind", "domain:lifecycle"), f.registry("aspect-kind", "domain:lifecycle:event")])})
		actual := rules.diagnostics with input as p
		f.codes(actual) == {"corpus.relationship-endpoint-invalid"}
	}
}

test_facet_refinements_reject_an_unrelated_registered_facet_kind if {
	target := object.union(f.facet, {"id": "perspective:domain:other"})
	predicate := object.union(object.remove(f.predicate, ["source_aspect_kinds", "target_aspect_kinds"]), {
		"source_kinds": ["facet"], "target_kinds": ["facet"],
		"source_facet_kinds": ["domain:lifecycle"], "target_facet_kinds": ["domain:lifecycle"],
	})
	registries := array.concat([predicate, f.registry("node-kind", "facet"), f.registry("facet-kind", "domain:lifecycle"), f.registry("facet-kind", "domain:unrelated")], [r | some r in f.payload.registries; r.category != "predicate"])
	p := object.union(f.payload, {"nodes": [f.perspective("domain"), f.facet, target], "claims": [f.claim("facets", f.facet.id, target.id)], "structural_edges": [], "registries": registries})
	rules.diagnostics == set() with input as p
	invalid := object.union(target, {"facet_kind": "domain:unrelated"})
	actual := rules.diagnostics with input as object.union(p, {"nodes": [f.perspective("domain"), f.facet, invalid]})
	f.codes(actual) == {"corpus.relationship-endpoint-invalid"}
}

test_missing_or_ambiguous_endpoint_stops_kind_checks if {
	every nodes in [[f.aspect("a")], [f.aspect("a"), f.aspect("b"), f.aspect("b")]] {
		actual := rules.diagnostics with input as object.union(f.payload, {"nodes": nodes})
		actual == set()
	}
}

test_universal_endpoints_are_pairs_not_cartesian_products if {
	r := object.union(f.registry("predicate", "contains"), {"endpoint_pairs": [
		{"source_kind": "perspective", "target_kind": "facet", "location": f.location},
		{"source_kind": "facet", "target_kind": "aspect", "location": f.location},
	]})
	p := object.union(f.payload, {"registries": [r, f.registry("node-kind", "perspective"), f.registry("node-kind", "facet"), f.registry("node-kind", "aspect"), f.registry("facet-kind", "domain:lifecycle"), f.registry("aspect-kind", "domain:lifecycle:state")], "claims": [], "structural_edges": [f.edge("contains", "perspective:domain", f.aspect("a").id)]})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.relationship-endpoint-invalid"}
	allowed := object.union(p, {"structural_edges": [f.edge("contains", "perspective:domain", f.facet.id), f.edge("contains", f.facet.id, f.aspect("a").id)]})
	rules.diagnostics == set() with input as allowed
}

test_repository_and_perspective_boundaries_are_independent if {
	foreign_facet := object.union(f.facet, {"id": "perspective:architecture:work", "owner": "perspective:architecture"})
	foreign := object.union(f.aspect("b"), {"owner": foreign_facet.id, "location": object.union(f.location, {"repository": "repo:other"})})
	p := object.union(f.payload, {"nodes": [f.perspective("domain"), f.perspective("architecture"), f.facet, foreign_facet, f.aspect("a"), foreign], "structural_edges": []})
	actual := rules.diagnostics with input as p
	count(actual) == 2
	f.codes(actual) == {"corpus.relationship-scope-invalid"}
	allowed := object.union(p, {"registries": array.concat([object.union(f.predicate, {"cross_repository": true, "cross_perspective": true})], [r | some r in f.payload.registries; r.category != "predicate"])})
	rules.diagnostics == set() with input as allowed
}
