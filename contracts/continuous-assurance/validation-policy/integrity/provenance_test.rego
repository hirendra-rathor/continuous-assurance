# Unit tests of evidence node kinds and declared file bindings. Python tests
# separately verify source coordinates against captured text.
package corpus.integrity.provenance_test

import data.corpus.integrity.facts_test as f
import data.corpus.integrity.provenance as rules
import rego.v1

test_declared_locations_and_source_reference_evidence if {
	source := f.node("source:evidence", "source-reference", {"title": "Evidence", "uri": "https://example.invalid", "revision": "abc"})
	c := object.union(f.payload.claims[0], {"evidence": [source.id]})
	p := object.union(f.payload, {"nodes": array.concat(f.payload.nodes, [source]), "claims": [c]})
	rules.diagnostics == set() with input as p
}

test_wrong_evidence_kind_and_uncaptured_location_aggregate if {
	c := object.union(f.payload.claims[0], {"evidence": [f.facet.id], "location": object.union(f.location, {"path": "missing.md"})})
	actual := rules.diagnostics with input as object.union(f.payload, {"claims": [c]})
	f.codes(actual) == {"corpus.evidence-invalid", "corpus.graph-location-invalid"}
}

test_missing_evidence_prerequisite_is_left_to_reference_check if {
	c := object.union(f.payload.claims[0], {"evidence": ["source:missing"]})
	rules.diagnostics == set() with input as object.union(f.payload, {"claims": [c]})
}
