# Unit cases for this area's source-policy opt-in; shared parsing tests own
# Markdown syntax. The package suite supplies real normalized source facts.
package compact.subsystem_interfaces.source_test

import data.compact.subsystem_interfaces.source as area
import rego.v1

test_structural_source if {
	actual := area.diagnostics with input as data.compact_test.source
	count(actual) == 0
}

test_legacy_declaration if {
	actual := area.diagnostics with input as data.compact_test.legacy_source
	{d.code | some d in actual} == {"subsystem-interfaces.aspect-encoding-invalid"}
}
