# Enforce compact Subsystem Design claim boundaries over the selected profile.
package compact.subsystem_design

import data.corpus.assertion_collections as assertions
import rego.v1

area := "subsystem-design"
fields := assertions.profile_fields(input, area)
allowed_areas := ["subsystem-design", "domain", "architecture", "state-management", "subsystem-interfaces"]

base := assertions.source_account_diagnostics(input, area, fields, allowed_areas, 3)
relationships := assertions.relationship_diagnostics(input, area)

delegates_to_self contains assertions.issue(claim, area, "delegation-self", "Identify the other component that performs the delegated work.") if {
	some claim in input.claims
	claim.predicate == "subsystem-design:delegates-to"
	claim.source == claim.target
}

diagnostics := base | relationships | delegates_to_self
