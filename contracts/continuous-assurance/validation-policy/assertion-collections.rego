package corpus.assertion_collections

import rego.v1

# A reusable policy helper for profiles whose named fields carry assertion
# collections. Callers supply their own field definitions and reference scope.
# This is not a universal requirement on other Semantic Areas or profiles.
nonempty(value) if {
	is_string(value)
	count(trim_space(value)) > 0
}

strings(value) if {
	is_array(value)
	every item in value { nonempty(item) }
}

reference(value) if {
	is_object(value)
	object.keys(value) == {"$ref"}
	nonempty(value["$ref"])
}

# Field types come from the owning profile. None. is the explicit no-assertion
# marker for a text section; it is not evidence of absence.
assertion_value(value, kind) if {
	kind == "string"
	value._type == kind
	is_string(value._text)
}

assertion_value(value, kind) if {
	kind == "strings"
	value._type == kind
	strings(value._items)
}

# Profile releases wrap each field with heading metadata. The graph schema
# constrains section envelopes and scalar collection members; the source
# decoder enforces declared child names, types, requiredness, and constraints.
assertion_value(value, kind) if {
	is_object(value)
	value._type == kind
	kind in {"boolean", "reference", "booleans", "references", "records", "object"}
}

supplied(value) if {
	is_object(value)
	value._type
	walk(value, [path, child])
	count(path) > 0
	path[count(path) - 1] in {"_text", "_value"}
	is_string(child)
	nonempty(child)
	child != "None."
}

supplied(value) if {
	is_object(value)
	value._type
	walk(value, [path, child])
	count(path) > 0
	path[count(path) - 1] in {"_items", "_rows"}
	is_array(child)
	count(child) > 0
}

supplied(value) if {
	is_object(value)
	value._type
	walk(value, [path, child])
	count(path) > 0
	path[count(path) - 1] == "_value"
	is_boolean(child)
}

supplied(value) if {
	is_object(value)
	value._type
	walk(value, [path, child])
	count(path) > 0
	path[count(path) - 1] == "_value"
	reference(child)
}

reference_values(value) := value._items if {
	is_object(value)
	value._type == "references"
}

# Only the generated registry determines a maintained area's field types.
profile_fields(payload, area) := {record.id: names |
	some record in payload.registries
	record.category == "aspect-kind"
	startswith(record.id, concat(":", [area, ""]))
	names := object.remove(record.field_types, {"references"})
}

has_knowledge(content, names) if {
	some name in object.keys(names)
	supplied(content[name])
}

supported(node) if count(node.evidence) > 0
supported(node) if supplied(node.content.qualifications)

valid_content(node, names) if {
	object.keys(node.content) == object.keys(names) | {"references"}
	every name, kind in names { assertion_value(node.content[name], kind) }
	refs := reference_values(node.content.references)
	is_array(refs)
	every ref in refs { reference(ref) }
	count(refs) == count({ref["$ref"] | some ref in refs})
	has_knowledge(node.content, names)
	supported(node)
}

issue(node, area, code, message) := {
	"owner": area, "code": concat(".", [area, code]), "severity": "error",
	"subject": node.id, "location": node.location, "message": message,
}

# Areas opt into these authored-field obligations. A predicate's namespace
# selects its area; registry validity is an independent shared integrity check.
# No registry join is needed to diagnose missing context or evidence.
relationship_diagnostics(payload, area) := context_issues | evidence_issues if {
	claims := [claim | some claim in payload.claims; startswith(claim.predicate, concat(":", [area, ""]))]
	context_issues := {issue(claim, area, "relationship-context-required", "Explain the relationship's scope and limitations in context.") |
		some claim in claims
		not nonempty(object.get(claim, "context", ""))
	}
	evidence_issues := {issue(claim, area, "relationship-evidence-required", "Cite at least one Source Reference supporting the relationship account.") |
		some claim in claims
		count(claim.evidence) == 0
	}
}

facet_kinds(fields) := {concat(":", array.slice(split(kind, ":"), 0, 2)) | some kind in object.keys(fields)}

kind_issues(payload, area, fields) := {issue(node, area, "kind-unregistered", "The kind is not declared by the selected Semantic Model.") |
	some node in payload.nodes
	semantic_kind := object.get(node, "aspect_kind", object.get(node, "facet_kind", ""))
	startswith(semantic_kind, concat(":", [area, ""]))
	not semantic_kind in (object.keys(fields) | facet_kinds(fields))
}

content_issues(payload, area, fields) := {issue(node, area, "aspect-content-invalid", "Supply the kind's assertion fields, typed references, and qualifications; preserve an explicit gap when content or evidence is absent.") |
	some node in payload.nodes
	node.node_kind == "aspect"
	names := fields[node.aspect_kind]
	not valid_content(node, names)
}

facet_issues(payload, area, fields) := {issue(facet, area, "facet-aspects-invalid", "The Facet requires one or more applicable Aspects, with no repeated kind and only kinds defined for it.") |
	payload.complete
	some facet in payload.nodes
	facet.node_kind == "facet"
	facet.facet_kind in facet_kinds(fields)
	expected := {kind | some kind in object.keys(fields); startswith(kind, concat(":", [facet.facet_kind, ""]))}
	aspects := [node | some node in payload.nodes; node.node_kind == "aspect"; node.owner == facet.id]
	not valid_aspects(aspects, expected)
}

valid_aspects(aspects, expected) if {
	count(aspects) > 0
	kinds := {node.aspect_kind | some node in aspects}
	count(aspects) == count(kinds)
	count(kinds - expected) == 0
}

perspective_issues(payload, area, facet_limit) := {issue(perspective, area, "perspective-facets-invalid", sprintf("Use at most %d Facet kinds in the selected system scope; each kind may have multiple subject Facets.", [facet_limit])) |
	payload.complete
	some perspective in payload.nodes
	perspective.node_kind == "perspective"
	perspective.content.semantic_area == concat(":", ["area", area])
	facets := [node | some node in payload.nodes; node.node_kind == "facet"; node.owner == perspective.id]
	not valid_facets(facets, facet_limit)
}

valid_facets(facets, facet_limit) if {
	count({node.facet_kind | some node in facets}) <= facet_limit
}

reference_issues(payload, area, fields, allowed_areas) := {issue(node, area, "reference-invalid", "A content reference must resolve to an Aspect in this area or a declared upstream area.") |
	payload.complete
	some node in payload.nodes
	names := fields[node.aspect_kind]
	valid_content(node, names)
	some ref in reference_values(node.content.references)
	not permitted_target(payload, ref["$ref"], allowed_areas)
}

permitted_target(payload, identity, allowed_areas) if {
	some target in payload.nodes
	target.id == identity
	target.node_kind == "aspect"
	split(target.aspect_kind, ":")[0] in allowed_areas
}

evidence_issues(payload, area, fields) := {issue(node, area, "evidence-invalid", "Evidence must resolve to a Source Reference in the selected graph.") |
	payload.complete
	some node in payload.nodes
	node.aspect_kind in object.keys(fields)
	some identity in node.evidence
	not evidence_target(payload, identity)
}

evidence_target(payload, identity) if {
	some target in payload.nodes
	target.id == identity
	target.node_kind == "source-reference"
}

# An unavailable profile yields no usable field inventory. Its compiler
# diagnostic owns that failure; do not invent unknown-kind findings from it.
profile_diagnostics(payload, area, fields, allowed_areas) := union({
	kind_issues(payload, area, fields),
	content_issues(payload, area, fields),
	facet_issues(payload, area, fields),
	reference_issues(payload, area, fields, allowed_areas),
	evidence_issues(payload, area, fields),
}) if count(fields) > 0

else := set()

graph_diagnostics(payload, area, fields, allowed_areas, facet_limit) := profile_diagnostics(payload, area, fields, allowed_areas) | perspective_issues(payload, area, facet_limit)

source_diagnostics(payload, area) := {{
	"owner": area, "code": concat(".", [area, "aspect-encoding-invalid"]), "severity": "error",
	"message": "Use structural Markdown headings and fields; corpus declaration fences are unsupported.",
	"location": object.union(document.source, {"span": fact.span}),
} |
	some document in payload.documents
	area in split(document.source.path, "/")
	some fact in document.facts
	fact.kind == "code"
	fact.info == "corpus"
}

# Profiles opt into explicit knowledge states, investigation entry points, and
# qualified gaps. Callers own the states requiring support and eligible for
# relationship endpoints; the helper does not impose these rules on other areas.
knowledge_state_diagnostics(payload, area, fields, supported_states, examined_states) := union({
	support, entry_points, accounts, qualifications, relationships,
}) if {
	count(fields) > 0
	aspects := [node |
		some node in payload.nodes
		node.node_kind == "aspect"
		node.aspect_kind in object.keys(fields)
	]
	common_fields := {"knowledge-state", "entry-points", "references", "qualifications"}
	support := {issue(node, area, "support-required", "Cite source evidence for an observed, inferred, absent, or not-applicable account.") |
		some node in aspects
		node.content["knowledge-state"]._text in supported_states
		count(node.evidence) == 0
	}
	entry_points := {issue(node, area, "entry-point-required", "Locate the examined source with a revision-bound Source Reference.") |
		some node in aspects
		node.content["knowledge-state"]._text in supported_states
		count(node.content["entry-points"]._items) == 0
	}
	accounts := {issue(node, area, "account-required", "Explain the subject proposition; an empty or None. account is not retained knowledge.") |
		some node in aspects
		node.content["knowledge-state"]._text in supported_states
		some field in (object.keys(fields[node.aspect_kind]) - common_fields)
		not supplied(node.content[field])
	}
	qualifications := {issue(node, area, "qualification-required", "State the supported extent and material limits or the gap and its consequence.") |
		some node in aspects
		not knowledge_qualifications(node.content.qualifications._items)
	}

	# Inspect only captured endpoints. Missing nodes belong to shared integrity,
	# while an unrelated reader failure must not suppress a known endpoint fault.
	unexamined := {node.id |
		some node in payload.nodes
		node.node_kind == "aspect"
		not node.content["knowledge-state"]._text in examined_states
	}
	relationships := {issue(claim, area, "relationship-unexamined", "A relationship requires examined endpoint accounts; retain unresolved correspondence as a qualified gap.") |
		some claim in payload.claims
		startswith(claim.predicate, concat(":", [area, ""]))
		some endpoint in {claim.source, claim.target}
		endpoint in unexamined
	}
} else := set()

knowledge_qualifications(items) if {
	count(items) > 0
	every item in items {
		nonempty(item)
		item != "None."
	}
}

# Compact 0.3 accounts inherit their source basis. Older area policies retain
# the knowledge_state_diagnostics contract above. The reader owns declared
# requiredness; these checks add source support and substantive-account rules.
source_account_content(node, names, optional) if {
	allowed := object.keys(names) | {"references"}
	present := object.keys(node.content)
	count(present - allowed) == 0
	count(object.keys(names) - present - optional - {"qualifications"}) == 0
	every name, kind in object.filter(object.remove(names, {"qualifications"}), present) {
		assertion_value(node.content[name], kind)
	}
	qualifications := object.get(node.content, "qualifications", {"_type": "strings", "_items": []})
	assertion_value(qualifications, "strings")
	refs := object.get(node.content, "references", {"_type": "references", "_items": []})
	assertion_value(refs, "references")
	is_array(refs._items)
	every ref in refs._items { reference(ref) }
	count(refs._items) == count({ref["$ref"] | some ref in refs._items})
}

source_account_diagnostics(payload, area, fields, allowed_areas, facet_limit) := source_account_diagnostics_with_optional_fields(payload, area, fields, allowed_areas, facet_limit, {})

source_account_diagnostics_with_optional_fields(payload, area, fields, allowed_areas, facet_limit, optional) := source_profile_diagnostics(payload, area, fields, allowed_areas, optional) | perspective_issues(payload, area, facet_limit)

source_profile_diagnostics(payload, area, fields, allowed_areas, optional) := union({
	kind_issues(payload, area, fields),
	facet_issues(payload, area, fields),
	evidence_issues(payload, area, fields),
	content, accounts, support, references,
}) if {
	count(fields) > 0
	aspects := [node | some node in payload.nodes; node.node_kind == "aspect"; node.aspect_kind in object.keys(fields)]
	content := {issue(node, area, "aspect-content-invalid", "Supply the required subject fields and use the declared types for all recorded fields.") |
		some node in aspects
		not source_account_content(node, fields[node.aspect_kind], object.get(optional, node.aspect_kind, set()))
	}
	accounts := {issue(node, area, "account-required", "Explain the retained subject; an empty or None. account is not knowledge.") |
		some node in aspects
		some field in object.keys(fields[node.aspect_kind]) - {"qualifications"}
		assertion_value(node.content[field], fields[node.aspect_kind][field])
		not supplied(node.content[field])
	}
	support := {issue(node, area, "support-required", "Cite inspected source supporting the account; keep unsupported subjects in construction records.") |
		some node in aspects
		count(node.evidence) == 0
	}
	references := {issue(node, area, "reference-invalid", "A content reference must resolve to an Aspect in this area or a declared upstream area.") |
		payload.complete
		some node in aspects
		source_account_content(node, fields[node.aspect_kind], object.get(optional, node.aspect_kind, set()))
		some ref in reference_values(object.get(node.content, "references", {"_type": "references", "_items": []}))
		not permitted_target(payload, ref["$ref"], allowed_areas)
	}
} else := set()
