# Reject unsupported declaration syntax in compact Verification source.
package compact.verification.source

import data.corpus.assertion_collections
import rego.v1

diagnostics := assertion_collections.source_diagnostics(input, "verification")
