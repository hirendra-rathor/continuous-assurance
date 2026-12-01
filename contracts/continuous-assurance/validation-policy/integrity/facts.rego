package corpus.integrity.facts

import rego.v1

# Group positions once per input; identical declarations remain ambiguous.
node_occurrences := {id: indices |
	some n in input.nodes
	id := n.id
	indices := {index |
		some index
		input.nodes[index].id == id
	}
}

# Lookup requires one declaration. No rule chooses an arbitrary duplicate.
node(id) := input.nodes[indices[0]] if {
	indices := sort(node_occurrences[id])
	count(indices) == 1
}

registry(category, id) := matches[0] if {
	matches := [r | some r in input.registries; r.category == category; r.id == id]
	count(matches) == 1
	some source in input.inputs.registries
	source.repository == matches[0].location.repository
	source.path == matches[0].location.path
	registered_owner(id)
}

registered_owner(id) if not contains(id, ":")
registered_owner(id) if release(concat(":", ["area", split(id, ":")[0]]))

classified(n) if {
	registry("node-kind", n.node_kind)
	n.node_kind != "aspect"
	n.node_kind != "facet"
}

classified(n) if {
	registry("node-kind", n.node_kind)
	n.node_kind == "aspect"
	registry("aspect-kind", n.aspect_kind)
}

classified(n) if {
	registry("node-kind", n.node_kind)
	n.node_kind == "facet"
	registry("facet-kind", n.facet_kind)
}

release(id) := matches[0] if {
	matches := [r | some r in input.inputs.areas; r.id == id]
	count(matches) == 1
}

subject_fields(id) := {"subject": id} if contains(id, ":")

else := {}

issue(id, location, code, message) := object.union(subject_fields(id), {
	"owner": "corpus", "severity": "error", "code": code,
	"message": message, "location": location,
})

nonempty(value) if {
	is_string(value)
	count(trim_space(value)) > 0
}

# Context nodes have no Perspective owner. Their endpoint permissions and
# repository boundaries are still checked by the relationship policy.
perspective_scoped(n) if n.node_kind in {"perspective", "facet", "aspect"}

perspective(n) := n if n.node_kind == "perspective"

perspective(n) := p if {
	n.node_kind == "facet"
	p := node(n.owner)
	p.node_kind == "perspective"
}

perspective(n) := p if {
	n.node_kind == "aspect"
	f := node(n.owner)
	f.node_kind == "facet"
	p := node(f.owner)
	p.node_kind == "perspective"
}

# Build adjacency from explicit edges only. The caller chooses the semantic
# graph and which endpoints have usable prerequisites.
adjacency(edges) := {id: {e.target | some e in edges; e.source == id} |
	some edge in edges
	id := edge.source
}

cyclic(edge, edges) if edge.source in graph.reachable(adjacency(edges), {edge.target})

references contains {"subject": c.id, "target": target, "location": c.location} if {
	some c in input.claims
	some target in array.concat([c.source, c.target], c.evidence)
}

references contains {"subject": e.source, "target": target, "location": e.origin} if {
	some e in input.structural_edges
	some target in [e.source, e.target]
}

references contains {"subject": n.id, "target": target, "location": n.location} if {
	some n in input.nodes
	some target in object.get(n, "evidence", [])
}

references contains {"subject": n.id, "target": value["$ref"], "location": n.location} if {
	some n in input.nodes
	walk(n.content, [_, value])
	is_object(value)
	is_string(value["$ref"])
}
