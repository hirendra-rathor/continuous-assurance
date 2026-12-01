# Unit tests of registry prerequisites and governing release selection.
package corpus.integrity.kinds_test

import data.corpus.integrity.facts_test as f
import data.corpus.integrity.kinds as rules
import rego.v1

test_selected_area_absence_requires_a_complete_graph if {
	p := object.union(f.payload, {"nodes": [], "claims": [], "structural_edges": [], "registries": []})
	partial := rules.diagnostics with input as object.union(p, {"complete": false})
	partial == set()
	complete := rules.diagnostics with input as p
	f.codes(complete) == {"corpus.graph-release-invalid"}
	count(complete) == count(p.inputs.areas)
}

registries := array.concat(
	[
		f.registry("node-kind", "semantic-area"), f.registry("node-kind", "perspective"),
		f.registry("node-kind", "facet"), f.registry("node-kind", "aspect"),
		f.registry("facet-kind", "domain:lifecycle"), f.registry("aspect-kind", "domain:lifecycle:state"),
		f.registry("predicate", "depends-on"),
	],
	[f.predicate],
)

valid := object.union(f.payload, {"registries": registries})

test_registered_kinds_and_selected_releases if rules.diagnostics == set() with input as valid

test_missing_registration_is_a_prerequisite_diagnostic if {
	p := object.union(valid, {"registries": [r | some r in registries; r.id != "domain:lifecycle:state"]})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.graph-kind-unregistered"}
	{d.subject | some d in actual} == {f.aspect("a").id, f.aspect("b").id, f.predicate.id}
}

test_partial_graph_does_not_misdiagnose_an_unavailable_endpoint_inventory if {
	predicate := object.union(object.remove(f.predicate, ["target_aspect_kinds"]), {
		"target_kinds": ["facet"], "target_facet_kinds": ["architecture:participant"],
	})
	p := object.union(valid, {"nodes": [], "claims": [], "structural_edges": [], "complete": false,
		"registries": array.concat([r | some r in registries; r.id != predicate.id], [predicate])})
	actual := rules.diagnostics with input as p
	actual == set()
	# A usable local inventory still exposes an undeclared endpoint kind.
	local := object.union(predicate, {"target_facet_kinds": ["domain:missing"]})
	bad := object.union(p, {"registries": array.concat([r | some r in registries; r.id != local.id], [local])})
	rejected := rules.diagnostics with input as bad
	f.codes(rejected) == {"corpus.graph-kind-unregistered"}
}

test_ambiguous_or_unselected_registry_is_not_used if {
	duplicate := object.union(valid, {"registries": array.concat(registries, [f.predicate])})
	uncaptured := object.union(valid, {"registries": array.concat(registries, [object.union(f.registry("node-kind", "extra"), {"location": object.union(f.location, {"path": "elsewhere.md"})})])})
	every p in [duplicate, uncaptured] {
		actual := rules.diagnostics with input as p
		"corpus.graph-registry-invalid" in f.codes(actual)
	}
}

test_partial_inventory_faults_do_not_hide_unknown_endpoint_kinds if {
	missing := object.union(f.predicate, {"target_aspect_kinds": ["domain:lifecycle:missing"]})
	base := [r | some r in registries; r.id != missing.id]
	only_aspects := [r | some r in base; r.category != "facet-kind"]
	duplicate_facet := array.concat(base, [f.registry("facet-kind", "domain:lifecycle")])
	uncaptured_facet := [object.union(r, {"location": object.union(r.location, {"path": "uncaptured.md"})}) |
		some r in base; r.category == "facet-kind"
	]
	every inventory in [only_aspects, duplicate_facet, array.concat(only_aspects, uncaptured_facet)] {
		p := object.union(valid, {"complete": false, "nodes": [], "claims": [], "structural_edges": [], "registries": array.concat(inventory, [missing])})
		actual := rules.diagnostics with input as p
		some d in actual
		d.code == "corpus.graph-kind-unregistered"
		d.subject == missing.id
		contains(d.message, "domain:lifecycle:missing")
	}
}

test_missing_complete_flag_does_not_silently_disable_endpoint_checks if {
	predicate := object.union(f.predicate, {"target_aspect_kinds": ["architecture:decision:missing"]})
	p := object.remove(object.union(valid, {"nodes": [], "claims": [], "structural_edges": [], "registries": array.concat([r | some r in registries; r.id != predicate.id], [predicate])}), ["complete"])
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.graph-kind-unregistered"}
}

test_missing_or_disagreeing_governing_release_is_rejected if {
	p := f.perspective("domain")
	changed := object.union(p, {"content": object.union(p.content, {"version": "0.2.0"})})
	actual := rules.diagnostics with input as object.union(valid, {"nodes": [f.area("domain"), changed]})
	f.codes(actual) == {"corpus.graph-release-invalid"}
}

test_manifest_binding_and_qualified_registry_owner_are_enforced if {
	p := object.union(valid, {"nodes": [object.union(f.area("domain"), {"location": f.location})], "registries": array.concat(registries, [f.registry("aspect-kind", "missing:facet:kind")])})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.graph-release-invalid", "corpus.graph-registry-invalid"}
}
