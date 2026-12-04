# Unit tests of area DAGs, Perspective authorization, and governing area ranges.
# Test facts are independent of release selection and graph construction.
package corpus.integrity.dependencies_test

import data.corpus.integrity.dependencies as rules
import data.corpus.integrity.facts_test as f
import rego.v1

test_duplicate_area_edges_do_not_change_direction_or_choose_conflicting_ranges if {
	area_edge := f.dependency("area:architecture", "area:domain")
	duplicate := object.union(area_edge, {"origin": object.union(f.location, {"path": "other.md"})})
	perspective_edge := f.dependency("perspective:architecture", "perspective:domain")
	p := object.union(f.payload, {"structural_edges": [area_edge, duplicate, perspective_edge]})
	rules.diagnostics == set() with input as p
	conflict := object.union(duplicate, {"accepts": ">=0.1.0 <0.3.0"})
	actual := rules.diagnostics with input as object.union(p, {"structural_edges": [area_edge, conflict, perspective_edge]})
	f.codes(actual) == {"corpus.dependency-prerequisite-invalid"}
}

test_valid_dependency_direction_and_versions if {
	p := object.union(f.payload, {"structural_edges": array.concat(f.payload.structural_edges, [f.dependency("perspective:architecture", "perspective:domain")])})
	rules.diagnostics == set() with input as p
}

test_self_mutual_and_longer_area_cycles if {
	graphs := [
		[f.dependency("area:domain", "area:domain")],
		[f.dependency("area:domain", "area:architecture"), f.dependency("area:architecture", "area:domain")],
		[f.dependency("area:domain", "area:architecture"), f.dependency("area:architecture", "area:third"), f.dependency("area:third", "area:domain")],
	]
	every edges in graphs {
		p := object.union(f.payload, {"nodes": array.concat(f.payload.nodes, [f.area("third")]), "structural_edges": edges})
		actual := rules.diagnostics with input as p
		f.codes(actual) == {"corpus.area-dependency-cycle"}
		count(actual) == count(edges)
	}
}

test_upstream_dependents_are_not_mislabeled_cycle_participants if {
	edges := [f.dependency("area:domain", "area:domain"), f.dependency("area:architecture", "area:domain")]
	actual := rules.diagnostics with input as object.union(f.payload, {"structural_edges": edges})
	{d.subject | some d in actual} == {"area:domain"}
}

test_reverse_and_missing_authorization_fail if {
	every edges in [[f.dependency("perspective:architecture", "perspective:domain")], [f.dependency("area:architecture", "area:domain"), f.dependency("perspective:domain", "perspective:architecture")]] {
		actual := rules.diagnostics with input as object.union(f.payload, {"structural_edges": edges})
		f.codes(actual) == {"corpus.dependency-direction-invalid"}
	}
}

test_governing_area_ranges_are_enforced if {
	p := object.union(f.payload, {"structural_edges": [
		object.union(f.dependency("area:architecture", "area:domain"), {"accepts": "0.2.0"}),
		f.dependency("perspective:architecture", "perspective:domain"),
	]})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.dependency-version-invalid"}
	count(actual) == 2
}

test_cycle_detection_does_not_depend_on_version_eligibility if {
	e := object.union(f.dependency("area:domain", "area:domain"), {"accepts": "0.2.0"})
	actual := rules.diagnostics with input as object.union(f.payload, {"structural_edges": [e]})
	f.codes(actual) == {"corpus.dependency-version-invalid", "corpus.area-dependency-cycle"}
}

test_unresolved_dependency_does_not_invent_version_or_direction_errors if {
	actual := rules.diagnostics with input as object.union(f.payload, {"structural_edges": [f.dependency("perspective:architecture", "perspective:missing")]})
	actual == set()
}

test_malformed_versions_report_uncheckable_prerequisites if {
	every field in ["version"] {
		changed := object.union(f.perspective("domain"), {"content": object.union(f.perspective("domain").content, {field: "0.1"})})
		nodes := [n | some n in f.payload.nodes; n.id != changed.id]
		p := object.union(f.payload, {"nodes": array.concat(nodes, [changed]), "structural_edges": array.concat(f.payload.structural_edges, [f.dependency("perspective:architecture", "perspective:domain")])})
		actual := rules.diagnostics with input as p
		f.codes(actual) == {"corpus.dependency-prerequisite-invalid"}
	}
}
