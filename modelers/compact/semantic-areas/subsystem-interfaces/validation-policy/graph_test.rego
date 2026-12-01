# Integration tests for the real Subsystem Interfaces policy and populated compact
# fixtures. The Python package suite supplies observed accounts and independent
# mutations; shared library tests own generic field and reference mechanics.
package compact.subsystem_interfaces_test

import data.compact.subsystem_interfaces as area
import rego.v1

test_bounded_examples if {
	every example in data.compact_test.cases {
		actual := area.diagnostics with input as example.graph
		{d.code | some d in actual} == {code | some code in example.codes}
	}
}

test_reference_scope_matches_manifest if {
	{id | some id in area.allowed_areas} == {id | some id in data.compact_test.allowed_areas}
}
