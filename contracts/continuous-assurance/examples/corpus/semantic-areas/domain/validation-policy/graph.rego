package corpus_examples.domain.graph

import rego.v1

# Absence checks require a complete graph; partial builds retain partial coverage.
diagnostics contains {
	"code": "domain.lifecycle-aspects-invalid",
	"severity": "error", "owner": "domain",
	"subject": facet.id, "location": facet.location,
	"message": "A Lifecycle requires one or more States and contains only State and Transition Aspects.",
} if {
	input.complete
	some facet in input.nodes
	facet.node_kind == "facet"
	facet.facet_kind == "domain:lifecycle"
	not valid_lifecycle(facet)
}

valid_lifecycle(facet) if {
	aspects := [node | some node in input.nodes; node.node_kind == "aspect"; node.owner == facet.id]
	count([node | some node in aspects; node.aspect_kind == "domain:lifecycle:state"]) > 0
	every node in aspects { node.aspect_kind in {"domain:lifecycle:state", "domain:lifecycle:transition"} }
}

diagnostics contains {
	"code": "domain.state-content-invalid",
	"severity": "error",
	"owner": "domain",
	"subject": node.id,
	"location": node.location,
	"message": "A State requires only a nonempty label and a boolean terminal value.",
} if {
	some node in input.nodes
	node.aspect_kind == "domain:lifecycle:state"
	not valid_state(node.content)
}

transition_diagnostic(node) := {
	"code": "domain.transition-invalid",
	"severity": "error",
	"owner": "domain",
	"subject": node.id,
	"location": node.location,
	"message": "A Transition requires a trigger and State references in its lifecycle, starting at a nonterminal State.",
}

diagnostics contains transition_diagnostic(node) if {
	some node in input.nodes
	node.aspect_kind == "domain:lifecycle:transition"
	not valid_transition_content(node.content)
}

diagnostics contains transition_diagnostic(node) if {
	some node in input.nodes
	node.aspect_kind == "domain:lifecycle:transition"
	valid_transition_content(node.content)
	not references_invalid_state(node)
	not valid_transition_targets(node)
}

valid_state(content) if {
	object.keys(content) == {"label", "terminal"}
	is_string(content.label._text)
	count(trim_space(content.label._text)) > 0
	is_boolean(content.terminal._value)
}

valid_transition_content(content) if {
	object.keys(content) == {"from", "to", "trigger"}
	is_string(content.trigger._text)
	count(trim_space(content.trigger._text)) > 0
	is_object(content.from._value)
	is_object(content.to._value)
	object.keys(content.from._value) == {"$ref"}
	object.keys(content.to._value) == {"$ref"}
	is_string(content.from._value["$ref"])
	is_string(content.to._value["$ref"])
}

# An invalid referenced State already receives its own diagnostic. Its unusable
# terminal value must not cause a second, misleading transition diagnosis.
references_invalid_state(node) if {
	some field in {"from", "to"}
	some state in input.nodes
	state.id == node.content[field]._value["$ref"]
	state.aspect_kind == "domain:lifecycle:state"
	not valid_state(state.content)
}

valid_transition_targets(node) if {
	some source in input.nodes
	some target in input.nodes
	source.id == node.content.from._value["$ref"]
	target.id == node.content.to._value["$ref"]
	source.aspect_kind == "domain:lifecycle:state"
	target.aspect_kind == "domain:lifecycle:state"
	source.owner == node.owner
	target.owner == node.owner
	source.content.terminal._value == false
}
