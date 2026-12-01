# Enforce compact Subsystem Interfaces claim boundaries over the selected profile.
package compact.subsystem_interfaces

import data.corpus.assertion_collections as assertions
import rego.v1

area := "subsystem-interfaces"
fields := assertions.profile_fields(input, area)
allowed_areas := ["subsystem-interfaces", "domain", "architecture", "state-management"]

optional := {"subsystem-interfaces:interfaces:interface-definition": {"process-locality"}}
base := assertions.source_account_diagnostics_with_optional_fields(input, area, fields, allowed_areas, 2, optional)
relationships := assertions.relationship_diagnostics(input, area)

# An exchange occurrence has one boundary, even when its endpoint binding is
# still unknown. Distinct exchanges may share a source implementation.
local contains assertions.issue(node, area, "exchange-interface-ambiguous", "An exchange belongs to at most one interface; split meanings that cross different boundaries.") if {
	some node in input.nodes
	node.aspect_kind == "subsystem-interfaces:exchanges:exchange-behavior"
	targets := {claim.target |
		some claim in input.claims
		claim.source == node.id
		claim.predicate == "subsystem-interfaces:uses-interface"
	}
	count(targets) > 1
}

local contains assertions.issue(node, area, "locality-repeated", "List each supported process locality once.") if {
	some node in input.nodes
	node.aspect_kind == "subsystem-interfaces:interfaces:interface-definition"
	values := node.content["process-locality"]._items
	is_array(values)
	count(values) > count({value | some value in values})
}

diagnostics := (base | relationships) | local
