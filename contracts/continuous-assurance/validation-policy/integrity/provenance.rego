package corpus.integrity.provenance

import data.corpus.integrity.facts
import rego.v1

# Evidence is a reference to declared evidence, never a dependency declaration.
evidence_uses contains {"subject": n.id, "location": n.location, "target": target} if {
	some n in input.nodes
	some target in object.get(n, "evidence", [])
}

evidence_uses contains {"subject": c.id, "location": c.location, "target": target} if {
	some c in input.claims
	some target in c.evidence
}

diagnostics contains facts.issue(use.subject, use.location, "corpus.evidence-invalid", "Evidence must refer to a Source Reference node.") if {
	some use in evidence_uses
	target := facts.node(use.target)
	target.node_kind != "source-reference"
}

# Coordinate bounds are checked against captured text by the Python adapter;
# policies can independently enforce the declared source-binding boundary.
locations contains {"subject": n.id, "location": n.location} if some n in input.nodes
locations contains {"subject": c.id, "location": c.location} if some c in input.claims
locations contains {"subject": e.source, "location": e.origin} if some e in input.structural_edges
locations contains {"subject": r.source, "location": r.location} if some r in input.content_references
locations contains {"subject": r.id, "location": r.location} if some r in input.registries

locations contains {"subject": r.id, "location": pair.location} if {
	some r in input.registries
	some pair in object.get(r, "endpoint_pairs", [])
}

captured(location) if {
	some file in input.inputs.files
	file.repository == location.repository
	file.path == location.path
}

diagnostics contains facts.issue(record.subject, record.location, "corpus.graph-location-invalid", "Graph provenance must identify a file in the selected inputs.") if {
	some record in locations
	not captured(record.location)
}
