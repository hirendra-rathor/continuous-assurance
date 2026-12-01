# Reject unsupported declaration syntax in compact Subsystem Interfaces source.
package compact.subsystem_interfaces.source

import data.corpus.assertion_collections
import rego.v1

diagnostics := assertion_collections.source_diagnostics(input, "subsystem-interfaces")
