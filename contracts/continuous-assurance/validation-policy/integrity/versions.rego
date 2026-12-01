package corpus.integrity.versions

import rego.v1

# The exchange contract accepts numeric triples and explicit bounded intervals.
# It does not adopt a package manager's caret, wildcard, or prerelease semantics.
valid(version) if {
	is_string(version)
	regex.match(`^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$`, version)
}

parts(version) := [to_number(p) | some p in split(version, ".")] if valid(version)

interval(constraint) := [lower, upper] if {
	is_string(constraint)
	tokens := split(constraint, " ")
	count(tokens) == 2
	startswith(tokens[0], ">=")
	startswith(tokens[1], "<")
	lower := parts(trim_prefix(tokens[0], ">="))
	upper := parts(trim_prefix(tokens[1], "<"))
	lower < upper
}

valid_range(constraint) if valid(constraint)
valid_range(constraint) if interval(constraint)

accepts(version, constraint) if {
	valid(version)
	valid(constraint)
	version == constraint
}

accepts(version, constraint) if {
	value := parts(version)
	bounds := interval(constraint)
	bounds[0] <= value
	value < bounds[1]
}
