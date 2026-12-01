# Enforce compact Architecture claim boundaries over the selected profile.
package compact.architecture

import data.corpus.assertion_collections as assertions
import rego.v1

area := "architecture"
fields := assertions.profile_fields(input, area)
allowed_areas := ["architecture", "domain"]

base := assertions.source_account_diagnostics(input, area, fields, allowed_areas, 3)
relationships := assertions.relationship_diagnostics(input, area)

repeated_classifications contains assertions.issue(node, area, "classification-repeated", "List each supported participant classification once.") if {
	some node in input.nodes
	node.node_kind == "aspect"
	node.aspect_kind == "architecture:architectural-participants:role-and-scope"
	labels := node.content.classifications._items
	is_array(labels)
	count(labels) > count({label | some label in labels})
}

diagnostics := base | relationships | repeated_classifications
