# Shared synthetic graph fixtures and unit checks for unique graph lookup.
# Other integrity policy suites reuse these facts; no compiler generates them.
package corpus.integrity.facts_test

import data.corpus.integrity.facts
import rego.v1

location := {"repository": "repo:test", "path": "model.md", "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}}
manifest(area) := object.union(location, {"path": concat("/", [area, "manifest.yaml"])})

node(id, kind, content) := {"id": id, "node_kind": kind, "content": content, "location": location, "explanation": ""}
area(id) := object.union(node(concat(":", ["area", id]), "semantic-area", {"title": id}), {"location": manifest(id)})

perspective(area_id) := node(concat(":", ["perspective", area_id]), "perspective", {
	"title": area_id, "system": "model:system", "semantic_area": concat(":", ["area", area_id]),
	"version": "0.1.0", "depends_on": [],
})

facet := object.union(node("perspective:domain:work", "facet", {"title": "Work"}), {"facet_kind": "domain:lifecycle", "owner": "perspective:domain"})
aspect(name) := object.union(node(concat(":", ["perspective:domain:work", name]), "aspect", {"terminal": false}), {"aspect_kind": "domain:lifecycle:state", "owner": facet.id, "evidence": []})

claim(id, source, target) := {"id": concat(":", ["claim", id]), "source": source, "target": target, "predicate": "domain:transition", "conditions": [], "evidence": [], "location": location}
edge(predicate, source, target) := {"predicate": predicate, "source": source, "target": target, "origin": location}
dependency(source, target) := object.union(edge("depends-on", source, target), {"accepts": "0.1.0"}) if startswith(source, "area:")
else := edge("depends-on", source, target)

registry(category, id) := {"category": category, "id": id, "location": location}
predicate := object.union(registry("predicate", "domain:transition"), {
	"source_kinds": ["aspect"], "target_kinds": ["aspect"],
	"source_aspect_kinds": ["domain:lifecycle:state"], "target_aspect_kinds": ["domain:lifecycle:state"],
	"cross_perspective": false, "cross_repository": false, "cycles": "allowed",
})

selected(area_id) := {"id": concat(":", ["area", area_id]), "version": "0.1.0", "manifest": {"repository": "repo:test", "path": concat("/", [area_id, "manifest.yaml"])}}

payload := {
	"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/graph-facts", "complete": true,
	"inputs": {
		"repositories": [{"id": "repo:test", "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}],
		"files": [{"repository": "repo:test", "path": "model.md"}, selected("domain").manifest, selected("architecture").manifest],
		"registries": [{"repository": "repo:test", "path": "model.md"}],
		"areas": [selected("domain"), selected("architecture")],
	},
	"nodes": [area("domain"), area("architecture"), perspective("domain"), perspective("architecture"), facet, aspect("a"), aspect("b")],
	"claims": [claim("ab", aspect("a").id, aspect("b").id)],
	"structural_edges": [dependency("area:architecture", "area:domain")],
	"registries": [predicate, registry("node-kind", "aspect"), registry("aspect-kind", "domain:lifecycle:state")],
}

codes(issues) := {d.code | some d in issues}

test_unique_lookup_does_not_choose_duplicate_nodes if {
	n := aspect("a")
	facts.node(n.id) == n with input as payload
	not facts.node("perspective:missing") with input as payload
	every nodes in [[n, n], [n, object.union(n, {"content": {"terminal": true}})]] {
		not facts.node(n.id) with input as object.union(payload, {"nodes": nodes})
	}
}

test_occurrences_preserve_positions_and_empty_inputs if {
	n := aspect("a")
	facts.node_occurrences == {n.id: {0, 2}, facet.id: {1}} with input.nodes as [n, facet, n]
	facts.node_occurrences == {} with input.nodes as []
	not facts.node(n.id) with input.nodes as []
}

test_unique_registry_and_release_lookups if {
	facts.registry("predicate", "domain:transition") == predicate with input as payload
	not facts.registry("predicate", "domain:transition") with input as object.union(payload, {"registries": [predicate, predicate]})
	facts.release("area:domain").version == "0.1.0" with input as payload
}
