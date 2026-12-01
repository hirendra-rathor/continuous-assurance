# Enforce compact Domain claim boundaries over the selected profile.
package compact.domain

import data.corpus.assertion_collections as assertions
import rego.v1

area := "domain"
fields := assertions.profile_fields(input, area)
allowed_areas := ["domain"]

base := assertions.source_account_diagnostics(input, area, fields, allowed_areas, 6)
relationships := assertions.relationship_diagnostics(input, area)

# Title and statement are reviewed independently. Only obligations and
# prohibitions use normative keywords in these two fields.
valid_obligation(text) if {
	modals := regex.find_all_string_submatch_n(`(?i)\b(?:must|should|may)(?:\s+not|n['’]t)?\b`, text, -1)
	count(modals) > 0
	every modal in modals {
		regex.match(`^MUST(?:\s+NOT)?$`, modal[0])
	}
}

rule_wording contains assertions.issue(node, area, "rule-modal-required", "Use MUST or MUST NOT in the rule statement.") if {
	some node in input.nodes
	node.aspect_kind == "domain:domain-rules:rule-definition"
	statement := node.content["rule-statement"]
	assertions.assertion_value(statement, "string")
	assertions.supplied(statement)
	not valid_obligation(statement._text)
}

rule_wording contains assertions.issue(node, area, "rule-title-modal-required", "Use MUST or MUST NOT in the rule title.") if {
	some node in input.nodes
	node.facet_kind == "domain:domain-rules"
	not valid_obligation(node.heading.text)
}

participant_outcome(title) if {
	regex.match(`^I want\s+\S`, title)
	trim_space(title) != "I want to"
}

intention_wording contains assertions.issue(node, area, "intention-title-voice", "Begin the intention title with I want and name the desired outcome.") if {
	some node in input.nodes
	node.facet_kind == "domain:intentions"
	not participant_outcome(node.heading.text)
}

diagnostics := ((base | relationships) | rule_wording) | intention_wording
