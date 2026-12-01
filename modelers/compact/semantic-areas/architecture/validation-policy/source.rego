# Reject unsupported declaration syntax in compact Architecture source.
package compact.architecture.source

import data.corpus.assertion_collections
import rego.v1

diagnostics := assertion_collections.source_diagnostics(input, "architecture")
