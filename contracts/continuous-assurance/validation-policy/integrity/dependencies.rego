package corpus.integrity.dependencies

import data.corpus.integrity.facts
import data.corpus.integrity.versions
import rego.v1

area_edges := [e |
	some e in input.structural_edges
	e.predicate == "depends-on"
	facts.node(e.source).node_kind == "semantic-area"
	facts.node(e.target).node_kind == "semantic-area"
]

perspective_edges := [e |
	some e in input.structural_edges
	e.predicate == "depends-on"
	facts.node(e.source).node_kind == "perspective"
	facts.node(e.target).node_kind == "perspective"
]

diagnostics contains facts.issue(e.source, e.origin, "corpus.area-dependency-cycle", sprintf("Area dependency %s -> %s participates in a prohibited cycle.", [e.source, e.target])) if {
	some e in area_edges
	facts.cyclic(e, area_edges)
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.dependency-version-invalid", sprintf("Area %s does not satisfy accepted range %s.", [e.target, e.accepts])) if {
	some e in area_edges
	selected := facts.release(e.target)
	not versions.accepts(selected.version, e.accepts)
}

# A direct Perspective dependency applies a direct declared area dependency.
# Lower-level Claims, evidence, and reverse reachability confer no permission.
authorizations(e) := [a |
	source := facts.node(e.source)
	target := facts.node(e.target)
	some a in area_edges
	a.source == source.content.semantic_area
	a.target == target.content.semantic_area
]

# Origins distinguish duplicate declarations, not dependency permissions.
# Compare one distinct accepted range; conflicting ranges remain unusable.
authorization_ranges(e) := {a.accepts | some a in authorizations(e)}

diagnostics contains facts.issue(e.source, e.origin, "corpus.dependency-direction-invalid", sprintf("Perspective dependency on %s requires one area dependency in the consuming-to-upstream direction.", [e.target])) if {
	some e in perspective_edges
	count(authorizations(e)) == 0
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.dependency-prerequisite-invalid", "The upstream Perspective needs a valid area version before its applicable area range can be checked.") if {
	some e in perspective_edges
	count(authorization_ranges(e)) == 1
	target := facts.node(e.target)
	not versions.valid(object.get(target.content, "version", null))
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.dependency-version-invalid", "The upstream Perspective's governing area release does not satisfy the applicable area range.") if {
	some e in perspective_edges
	ranges := authorization_ranges(e)
	count(ranges) == 1
	some accepted in ranges
	target := facts.node(e.target)
	versions.valid(target.content.version)
	not versions.accepts(target.content.version, accepted)
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.dependency-prerequisite-invalid", "Conflicting area dependency ranges prevent checking the upstream Perspective's applicable area range.") if {
	some e in perspective_edges
	count(authorization_ranges(e)) > 1
}
