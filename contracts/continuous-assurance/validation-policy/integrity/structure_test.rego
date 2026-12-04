# Unit tests of shared context content, references, and structural fidelity,
# including located identity conflicts and a large synthetic edge inventory.
# Ownership semantics are exercised by the existing Python Facet-file suite.
package corpus.integrity.structure_test

import data.corpus.integrity.facts_test as f
import data.corpus.integrity.structure as rules
import rego.v1

partial := object.union(f.payload, {"complete": false})

test_valid_context_values_and_partial_projection if rules.diagnostics == set() with input as partial

local_source := {"title": "Current code", "source": "local-files", "repository": "repo:code", "path": "src/Queue ü.py"}

local_graph(content) := object.union(partial, {
	"nodes": [f.node("repo:code", "repository", {"title": "Code", "url": "urn:local:code"}), f.node("source:code", "source-reference", content)],
	"claims": [], "structural_edges": [],
})

test_local_source_reference_preserves_optional_line_bounds if {
	every content in [local_source, object.union(local_source, {"lines": {"start": 1, "end": 3}})] {
		rules.diagnostics == set() with input as local_graph(content)
	}
}

test_local_source_reference_rejects_invalid_fields_paths_and_repository if {
	changes := [
		{"repository": "repo:missing"}, {"repository": "source:code"}, {"path": "../escape"},
		{"path": "/absolute"}, {"path": "C:drive"}, {"path": "a//b"}, {"path": "a/./b"},
		{"path": "a\\b"}, {"path": "bad\nname"}, {"source": "git"}, {"revision": "pretend"},
		{"lines": {"start": 3, "end": 2}}, {"lines": {"start": 0, "end": 2}},
		{"lines": {"start": true, "end": 2}}, {"lines": {"start": 1.5, "end": 2}},
		{"lines": {"start": 1}}, {"lines": null}, {"lines": {"start": 1, "end": 2, "extra": 3}},
	]
	every change in changes {
		actual := rules.diagnostics with input as local_graph(object.union(local_source, change))
		f.codes(actual) == {"corpus.graph-structure-invalid"}
	}
}

test_context_fields_and_types_are_closed if {
	p := f.perspective("domain")
	contents := [object.remove(p.content, {"version"}), object.union(p.content, {"version": 1}), object.union(p.content, {"extra": "field"}), object.union(p.content, {"depends_on": [{"target": "perspective:domain", "accepts": ">=0.1.0"}]})]
	every content in contents {
		actual := rules.diagnostics with input as object.union(partial, {"nodes": [object.union(object.remove(p, {"content"}), {"content": content})], "claims": [], "structural_edges": []})
		f.codes(actual) == {"corpus.graph-structure-invalid"}
	}
}

test_missing_dependency_and_content_reference_targets if {
	p := object.union(partial, {"structural_edges": [f.dependency("perspective:architecture", "perspective:missing")], "nodes": array.concat(f.payload.nodes, [object.union(f.aspect("c"), {"content": {"reference": {"$ref": "source:missing"}}})])})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.graph-reference-unresolved"}
	count(actual) == 2
	every d in actual { d.location == f.location }
}

test_duplicate_claims_and_node_claim_collisions if {
	c := f.payload.claims[0]
	other := object.union(c, {"location": object.union(f.location, {"path": "other-model.md"})})
	collision := object.union(c, {"id": f.aspect("a").id})

	cases := [
		{"claims": [c, c]},
		{"claims": [c, other, c]},
		{"claims": [collision]},
		# A node collision remains a conflict when the node itself is ambiguous.
		{"claims": [collision], "nodes": array.concat(f.payload.nodes, [f.aspect("a")])},
	]
	every changes in cases {
		actual := rules.diagnostics with input as object.union(partial, changes)
		conflicts := {d | some d in actual; d.code == "corpus.graph-identity-conflict"}
		expected := {{
			"owner": "corpus", "severity": "error", "code": "corpus.graph-identity-conflict",
			"subject": claim.id, "location": claim.location,
			"message": "A Relationship Claim identity must have one declaration and cannot also identify a node.",
		} |
			some claim in changes.claims
		}
		conflicts == expected
	}
}

test_typed_references_are_not_coerced if {
	every value in [{"$ref": 3}, {"$ref": ""}, {"$ref": "perspective:domain", "label": "extra"}] {
		n := object.union(f.aspect("a"), {"content": {"reference": value}})
		actual := rules.diagnostics with input as object.union(partial, {"nodes": [n], "claims": [], "structural_edges": []})
		"corpus.graph-structure-invalid" in f.codes(actual)
	}
}

test_missing_or_invented_structural_edges_are_rejected if {
	p := object.union(f.payload, {"nodes": [f.facet, f.aspect("a")], "claims": [], "structural_edges": []})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.graph-structure-invalid"}
	with_edge := object.union(p, {"complete": false, "structural_edges": [f.edge("contains", f.aspect("a").id, f.facet.id)]})
	bad := rules.diagnostics with input as with_edge
	f.codes(bad) == {"corpus.graph-structure-invalid"}
}

test_duplicate_edge_and_independent_missing_target_aggregate if {
	e := f.edge("contains", f.facet.id, f.aspect("a").id)
	p := object.union(partial, {"structural_edges": [e, e, f.dependency("perspective:architecture", "perspective:missing")]})
	actual := rules.diagnostics with input as p
	f.codes(actual) == {"corpus.graph-structure-invalid", "corpus.graph-reference-unresolved"}
}

duplicate_issue(source, origin) := {
	"owner": "corpus", "severity": "error", "code": "corpus.graph-structure-invalid",
	"subject": source, "location": origin,
	"message": "A structural predicate/source/target tuple must occur once.",
}

test_duplicate_edges_preserve_multiplicity_and_ignore_nonidentity_fields if {
	e := f.dependency("area:architecture", "area:domain")
	every edges in [[e, e], [e, e, e], [e, object.union(e, {"accepts": "0.2.0"})]] {
		actual := rules.diagnostics with input as object.union(partial, {"structural_edges": edges})
		actual == {duplicate_issue(e.source, f.location)}
	}
}

test_duplicate_edges_report_each_declaration_origin if {
	e := f.dependency("area:architecture", "area:domain")
	other_origin := object.union(f.location, {"path": "other-model.md"})
	other := object.union(e, {"origin": other_origin})
	actual := rules.diagnostics with input as object.union(partial, {"structural_edges": [e, other, e]})
	actual == {duplicate_issue(e.source, f.location), duplicate_issue(e.source, other_origin)}
}

test_duplicate_edges_do_not_require_resolvable_endpoints if {
	e := f.dependency("area:architecture", "area:missing")
	other_origin := object.union(f.location, {"path": "other-model.md"})
	other := object.union(e, {"origin": other_origin})
	expected := {duplicate_issue(e.source, f.location), duplicate_issue(e.source, other_origin)}

	# The source is either missing or ambiguous; the target is always missing.
	every nodes in [[], [f.area("architecture"), f.area("architecture")]] {
		p := object.union(partial, {"nodes": nodes, "claims": [], "structural_edges": [e, other]})
		actual := rules.diagnostics with input as p
		duplicates := {d | some d in actual; d.message == duplicate_issue(e.source, f.location).message}
		duplicates == expected
		f.codes(actual) == {"corpus.graph-structure-invalid", "corpus.graph-reference-unresolved"}
		count(actual) == 6
	}
}

test_empty_unique_and_distinct_structural_edges_have_no_duplicates if {
	e := f.dependency("area:architecture", "area:domain")
	variants := [object.union(e, {"predicate": "models"}), object.union(e, {"source": "area:domain"}), object.union(e, {"target": "area:architecture"})]
	cases := array.concat([[], [e]], [[e, variant] | some variant in variants])
	every edges in cases {
		actual := rules.diagnostics with input as object.union(partial, {"structural_edges": edges})

		# Other structure checks may reject these tuples; none is a duplicate.
		every d in actual { d.message != duplicate_issue(e.source, f.location).message }
	}
}

test_large_structural_edge_inventory_preserves_duplicate_locations if {
	# 128 sources and 64 targets produce 8,192 unique edges. Evaluating this
	# inventory exercises grouping at a scale where pairwise scans time out.
	sources := [f.area(sprintf("source-%d", [i])) | some i in numbers.range(1, 128)]
	targets := [f.area(sprintf("target-%d", [i])) | some i in numbers.range(1, 64)]
	edges := [f.dependency(source.id, target.id) | some source in sources; some target in targets]
	p := object.union(partial, {"nodes": array.concat(sources, targets), "claims": [], "structural_edges": edges})

	e := edges[0]
	other_origin := object.union(f.location, {"path": "other-model.md"})
	other := object.union(e, {"origin": other_origin})
	actual := rules.diagnostics with input as object.union(p, {"structural_edges": array.concat(edges, [e, other])})
	expected := {duplicate_issue(e.source, origin) | some origin in [f.location, other_origin]}
	actual == expected
}

test_complete_edges_compare_dependency_metadata_and_origin if {
	p := object.union(f.perspective("architecture"), {"content": object.union(f.perspective("architecture").content, {"depends_on": [{"target": "perspective:domain"}]})})
	system := f.node("model:system", "modeled-system", {"title": "Queue", "repositories": []})
	nodes := [system, f.area("architecture"), f.area("domain"), f.perspective("domain"), p]
	context_edges := [e | some n in [p, f.perspective("domain")]; some e in [f.edge("models", n.id, n.content.system), f.edge("applies", n.id, n.content.semantic_area)]]
	e := f.dependency(p.id, "perspective:domain")
	graph := object.union(f.payload, {"nodes": nodes, "claims": [], "structural_edges": array.concat(context_edges, [e])})
	rules.diagnostics == set() with input as graph

	other_origin := object.union(f.location, {"path": "other-model.md"})
	every changed in [object.union(e, {"accepts": "0.2.0"}), object.union(e, {"origin": other_origin})] {
		actual := rules.diagnostics with input as object.union(graph, {"structural_edges": array.concat(context_edges, [changed])})
		actual == {
			{"owner": "corpus", "severity": "error", "code": "corpus.graph-structure-invalid", "subject": e.source, "location": e.origin, "message": "The declared depends-on relationship to perspective:domain is absent or disagrees with its structural edge."},
			{"owner": "corpus", "severity": "error", "code": "corpus.graph-structure-invalid", "subject": changed.source, "location": changed.origin, "message": "The structural edge must agree with its declared fields and declaration origin."},
		}
	}
}

test_context_fault_preserves_correct_edges_and_independent_edge_checks if {
	n := f.perspective("domain")
	changed := object.union(n, {"content": object.union(n.content, {"extra": "invalid"})})
	system := f.node("model:system", "modeled-system", {"title": "Queue", "repositories": []})
	correct := [rules.edge("models", n.id, n.content.system, n.location), rules.edge("applies", n.id, n.content.semantic_area, n.location)]

	# Use the declared system identity for a resolvable edge target.
	nodes := [changed, object.union(system, {"id": n.content.system}), f.area("domain")]
	p := object.union(partial, {"nodes": nodes, "claims": [], "structural_edges": correct})
	actual := rules.diagnostics with input as p
	count(actual) == 1
	every d in actual { startswith(d.message, "Context content") }
	wrong := rules.edge("models", n.id, "area:domain", n.location)
	bad := rules.diagnostics with input as object.union(p, {"structural_edges": array.concat(correct, [wrong])})
	count(bad) == 2
}

# The graph policy receives normalized content, not a source layout selector.
# Source validation enforces each layout before producing this representation.
repository_graph(content) := object.union(partial, {
	"nodes": [f.node("repo:code", "repository", content)], "claims": [], "structural_edges": [],
})

test_repository_context_accepts_supported_normalized_shapes if {
	every content in [
		{"title": "Code", "url": "https://example.org/code"},
		{"title": "Code", "name": "code"},
		{"title": "Code", "name": "code", "url": "https://example.org/code"},
	] {
		rules.diagnostics == set() with input as repository_graph(content)
	}
}

test_repository_context_rejects_missing_empty_and_extra_fields if {
	every content in [
		{"title": "Code"}, {"name": "code"}, {"title": "Code", "name": ""},
		{"title": "", "name": "code"}, {"title": "Code", "name": "code", "url": ""},
		{"title": "Code", "name": "code", "url": false},
		{"title": "Code", "name": "code", "extra": "unexpected"},
	] {
		actual := rules.diagnostics with input as repository_graph(content)
		f.codes(actual) == {"corpus.graph-structure-invalid"}
	}
}
