# Reject unsupported declaration syntax in compact State Management source.
package compact.state_management.source

import data.corpus.assertion_collections
import rego.v1

diagnostics := assertion_collections.source_diagnostics(input, "state-management")
