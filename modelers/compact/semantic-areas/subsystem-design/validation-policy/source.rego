# Reject unsupported declaration syntax in compact Subsystem Design source.
package compact.subsystem_design.source

import data.corpus.assertion_collections
import rego.v1

diagnostics := assertion_collections.source_diagnostics(input, "subsystem-design")
