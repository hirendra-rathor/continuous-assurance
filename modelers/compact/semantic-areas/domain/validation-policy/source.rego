# Reject unsupported declaration syntax in compact Domain source.
package compact.domain.source

import data.corpus.assertion_collections
import rego.v1

diagnostics := assertion_collections.source_diagnostics(input, "domain")
