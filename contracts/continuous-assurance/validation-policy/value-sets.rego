package corpus.value_sets

import rego.v1

# The selected Semantic Model supplies values through generated registry facts.
# Missing, conflicting, or malformed definitions cannot accept a value.
definition(id) := record if {
	matches := [item | some item in input.registries; item.category == "value-set"; item.id == id]
	count(matches) == 1
	record := matches[0]
	is_array(record.values)
	count(record.values) > 0
	count({value | some value in record.values}) == count(record.values)
	every value in record.values {
		is_string(value)
		count(trim_space(value)) > 0
	}
}

default available(id) := false

available(id) if {
	definition(id)
}

default accepts(id, value) := false

accepts(id, value) if {
	value in definition(id).values
}
