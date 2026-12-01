package corpus.integrity.structure

import data.corpus.integrity.facts
import data.corpus.integrity.versions
import rego.v1

# These fields are the shared Markdown convention's context declarations.
# Aspect and extension content remains governed by the owning area's policies.
fields := {
	"repository": {"title", "url"},
	"modeled-system": {"title", "repositories"},
	"semantic-area": {"title"},
	"perspective": {"title", "system", "semantic_area", "version", "depends_on"},
	"facet": {"title"},
	"source-reference": {"title", "uri", "revision"},
}

valid_context(n) if {
	object.keys(n.content) == fields[n.node_kind]
	facts.nonempty(n.content.title)
	valid_fields(n)
}

# Layout 0.6.0 Repository declarations retain a self-contained name. A URL is
# optional until an immutable-locator consumer requires it.
valid_context(n) if {
	n.node_kind == "repository"
	object.keys(n.content) - {"url"} == {"name", "title"}
	facts.nonempty(n.content.name)
	facts.nonempty(n.content.title)
	every _, value in n.content { facts.nonempty(value) }
}

valid_context(n) if {
	n.node_kind == "source-reference"
	n.content.source == "local-files"
	object.keys(n.content) - {"lines"} == {"title", "source", "repository", "path"}
	facts.nonempty(n.content.title)
	facts.node(n.content.repository).node_kind == "repository"
	facts.nonempty(n.content.path)
	not regex.match(`^[A-Za-z]:|[\\\x00-\x1f\x7f]`, n.content.path)
	every segment in split(n.content.path, "/") { not segment in {"", ".", ".."} }
	valid_local_lines(n.content)
}

valid_local_lines(content) if not "lines" in object.keys(content)

valid_local_lines(content) if {
	object.keys(content.lines) == {"start", "end"}
	positive_integer(content.lines.start)
	positive_integer(content.lines.end)
	content.lines.start <= content.lines.end
}

valid_fields(n) if n.node_kind in {"semantic-area", "facet"}

valid_fields(n) if {
	n.node_kind == "repository"
	facts.nonempty(n.content.url)
}

valid_fields(n) if {
	n.node_kind == "source-reference"
	facts.nonempty(n.content.uri)
	facts.nonempty(n.content.revision)
}

valid_fields(n) if {
	n.node_kind == "modeled-system"
	is_array(n.content.repositories)
	count(n.content.repositories) == count({id | some id in n.content.repositories})
	every id in n.content.repositories { facts.nonempty(id) }
}

valid_fields(n) if {
	n.node_kind == "perspective"
	facts.nonempty(n.content.system)
	facts.nonempty(n.content.semantic_area)
	versions.valid(n.content.version)
	is_array(n.content.depends_on)
	count(n.content.depends_on) == count({d.target | some d in n.content.depends_on})
	every d in n.content.depends_on {
		is_object(d)
		object.keys(d) == {"target"}
		facts.nonempty(d.target)
	}
}

positive_integer(value) if {
	is_number(value)
	value >= 1
	floor(value) == value
}

diagnostics contains facts.issue(n.id, n.location, "corpus.graph-structure-invalid", "Context content must contain the convention's required fields and value types, without extra fields.") if {
	some n in input.nodes
	n.node_kind in object.keys(fields)
	not valid_context(n)
}

claim_occurrences[c.id] contains index if {
	some index, c in input.claims
}

diagnostics contains facts.issue(c.id, c.location, "corpus.graph-identity-conflict", "A Relationship Claim identity must have one declaration and cannot also identify a node.") if {
	some id, indices in claim_occurrences
	count(indices) + count(object.get(facts.node_occurrences, id, set())) != 1
	some index in indices
	c := input.claims[index]
}

diagnostics contains facts.issue(ref.subject, ref.location, "corpus.graph-reference-unresolved", sprintf("Reference %s requires one node in the supplied graph.", [ref.target])) if {
	some ref in facts.references
	not facts.node(ref.target)
}

diagnostics contains facts.issue(n.id, n.location, "corpus.graph-structure-invalid", "A typed content reference must contain only a nonempty string $ref field.") if {
	some n in input.nodes
	walk(n.content, [_, value])
	is_object(value)
	"$ref" in object.keys(value)
	not valid_reference(value)
}

valid_reference(value) if {
	object.keys(value) == {"$ref"}
	facts.nonempty(value["$ref"])
}

edge(predicate, source, target, origin) := {"predicate": predicate, "source": source, "target": target, "origin": origin}

# Compare the fields that declare each edge. An unrelated content fault must
# not erase correctly declared edges from this correspondence check.

required_edges contains edge("contains", n.owner, n.id, n.location) if {
	some n in input.nodes
	n.node_kind in {"facet", "aspect"}
}

required_edges contains edge("grounded-by", n.id, target, n.location) if {
	some n in input.nodes
	n.node_kind == "aspect"
	some target in n.evidence
}

required_edges contains edge("provides-source-for", target, n.id, n.location) if {
	some n in input.nodes
	n.node_kind == "modeled-system"
	some target in n.content.repositories
}

required_edges contains edge("models", n.id, n.content.system, n.location) if {
	some n in input.nodes
	n.node_kind == "perspective"
}

required_edges contains edge("applies", n.id, n.content.semantic_area, n.location) if {
	some n in input.nodes
	n.node_kind == "perspective"
}

required_edges contains edge("depends-on", n.id, d.target, n.location) if {
	some n in input.nodes
	n.node_kind == "perspective"
	some d in n.content.depends_on
}

# A partial compiler result may omit edges. Diagnose these omissions only when
# a producer claims completeness; explicit conflicts remain inspectable below.
declared_edges := {e | some e in input.structural_edges}

diagnostics contains facts.issue(e.source, e.origin, "corpus.graph-structure-invalid", sprintf("The declared %s relationship to %s is absent or disagrees with its structural edge.", [e.predicate, e.target])) if {
	input.complete
	some e in required_edges
	not e in declared_edges
}

supported(e) if e in required_edges

supported(e) if {
	e.predicate == "depends-on"
	facts.node(e.source).node_kind == "semantic-area"
	facts.node(e.target).node_kind == "semantic-area"
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.graph-structure-invalid", "The structural edge must agree with its declared fields and declaration origin.") if {
	some e in input.structural_edges
	facts.node(e.source)
	facts.node(e.target)
	not supported(e)
}

# Group positions once so identical edge records retain their multiplicity.
structural_edge_occurrences[[e.predicate, e.source, e.target]] contains index if {
	some index, e in input.structural_edges
}

diagnostics contains facts.issue(e.source, e.origin, "corpus.graph-structure-invalid", "A structural predicate/source/target tuple must occur once.") if {
	some indices in structural_edge_occurrences
	count(indices) > 1
	some index in indices
	e := input.structural_edges[index]
}
