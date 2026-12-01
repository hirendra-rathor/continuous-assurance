# Enforce compact Verification claim boundaries over the selected profile.
package compact.verification

import data.corpus.assertion_collections as assertions
import rego.v1

area := "verification"
fields := assertions.profile_fields(input, area)
allowed_areas := ["verification", "domain", "architecture", "subsystem-interfaces", "subsystem-design"]

base := assertions.source_account_diagnostics(input, area, fields, allowed_areas, 1)
relationships := assertions.relationship_diagnostics(input, area)

diagnostics := base | relationships
