# Enforce compact State Management claim boundaries over the selected profile.
package compact.state_management

import data.corpus.assertion_collections as assertions
import rego.v1

area := "state-management"
fields := assertions.profile_fields(input, area)
allowed_areas := ["state-management", "domain", "architecture"]

base := assertions.source_account_diagnostics(input, area, fields, allowed_areas, 1)
relationships := assertions.relationship_diagnostics(input, area)

diagnostics := base | relationships
