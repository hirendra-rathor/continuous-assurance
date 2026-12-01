package corpus_examples.architecture.graph

import data.corpus.value_sets
import rego.v1

issue(node, code, message) := {
	"code": code, "severity": "error", "owner": "architecture",
	"subject": node.id, "location": node.location, "message": message,
}

architecture_kinds := {"architecture:subsystem:boundary", "architecture:subsystem:responsibility-allocation", "architecture:decision:choice"}

diagnostics contains issue(node, "architecture.aspect-content-invalid", "Aspect content must match its kind's required fields and types.") if {
	some node in input.nodes
	node.aspect_kind in architecture_kinds
	not valid_content(node)
}

nonempty(value) if {
	is_string(value)
	count(trim_space(value)) > 0
}

valid_content(node) if {
	node.aspect_kind == "architecture:subsystem:boundary"
	object.keys(node.content) == {"scope", "excludes"}
	nonempty(node.content.scope._text)
	is_array(node.content.excludes._items)
	every exclusion in node.content.excludes._items { nonempty(exclusion) }
}

valid_content(node) if {
	node.aspect_kind == "architecture:subsystem:responsibility-allocation"
	object.keys(node.content) == {"responsibilities"}
	is_array(node.content.responsibilities._rows)
	count(node.content.responsibilities._rows) > 0
	every record in node.content.responsibilities._rows {
		object.keys(record) == {"responsibility", "required-outcome", "selected-or-required-by", "source-support"}
		nonempty(record.responsibility)
		nonempty(record["required-outcome"])
		object.keys(record["selected-or-required-by"]) == {"$ref"}
		object.keys(record["source-support"]) == {"$ref"}
		nonempty(record["selected-or-required-by"]["$ref"])
		nonempty(record["source-support"]["$ref"])
	}
}

valid_content(node) if {
	node.aspect_kind == "architecture:decision:choice"
	object.keys(node.content) == {"choice", "disposition", "rationale"}
	nonempty(node.content.choice._text)
	rationale_supplied(node.content.rationale)
	is_string(node.content.disposition._text)
}

rationale_supplied(value) if nonempty(value._text)
rationale_supplied(value) if {
	some row in value._rows
	nonempty(row.explanation)
}

diagnostics contains {
	"code": "architecture.value-definition-unavailable", "severity": "error", "owner": "architecture",
	"subject": "area:architecture", "message": "Decision validation requires one usable decision-disposition definition from the selected Semantic Model.",
} if {
	some node in input.nodes
	node.aspect_kind == "architecture:decision:choice"
	not value_sets.available("architecture:decision-disposition")
}

diagnostics contains issue(node, "architecture.decision-disposition-invalid", "The disposition must belong to the Semantic Model's decision-disposition value set.") if {
	some node in input.nodes
	node.aspect_kind == "architecture:decision:choice"
	valid_content(node)
	value_sets.available("architecture:decision-disposition")
	not value_sets.accepts("architecture:decision-disposition", node.content.disposition._text)
}

usable_content(node) if {
	valid_content(node)
	node.aspect_kind != "architecture:decision:choice"
}

usable_content(node) if {
	valid_content(node)
	node.aspect_kind == "architecture:decision:choice"
	value_sets.accepts("architecture:decision-disposition", node.content.disposition._text)
}

owned_aspects(facet) := [node | some node in input.nodes; node.node_kind == "aspect"; node.owner == facet.id]

valid_facet(facet) if {
	facet.facet_kind == "architecture:subsystem"
	aspects := owned_aspects(facet)
	count([node | some node in aspects; node.aspect_kind == "architecture:subsystem:boundary"]) == 1
	count([node | some node in aspects; node.aspect_kind == "architecture:subsystem:responsibility-allocation"]) == 1
	every node in aspects { node.aspect_kind in {"architecture:subsystem:boundary", "architecture:subsystem:responsibility-allocation"} }
}

valid_facet(facet) if {
	facet.facet_kind == "architecture:decision"
	aspects := owned_aspects(facet)
	count(aspects) == 1
	aspects[0].aspect_kind == "architecture:decision:choice"
}

# Absence and multiplicity checks require a complete graph. The engine reports
# incomplete coverage for partial builds even when all usable facts pass.
diagnostics contains issue(facet, "architecture.facet-aspects-invalid", "A Subsystem requires one Boundary and one Responsibility Allocation; a Decision Facet requires one Choice.") if {
	input.complete
	some facet in input.nodes
	facet.node_kind == "facet"
	facet.facet_kind in {"architecture:subsystem", "architecture:decision"}
	not valid_facet(facet)
}
