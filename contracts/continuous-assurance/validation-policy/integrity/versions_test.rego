# Unit tests of the contract's version range comparison, without loader code.
package corpus.integrity.versions_test

import data.corpus.integrity.versions
import rego.v1

test_explicit_versions_and_half_open_intervals if {
	versions.accepts("0.1.0", "0.1.0")
	versions.accepts("0.2.9", ">=0.1.0 <0.3.0")
	versions.accepts("0.10.0", ">=0.2.0 <0.11.0")
	versions.accepts("0.1.0", ">=0.1.0 <0.2.0")
	not versions.accepts("0.2.0", ">=0.1.0 <0.2.0")
	not versions.accepts("0.1.1", "0.1.0")
}

test_unsupported_versions_and_ranges_never_expand if {
	every value in ["0.1", "v0.1.0", "0.1.0-rc.1", "0.1.0+build", "00.1.0", "0.1.0\n", true] {
		not versions.valid(value)
	}
	every constraint in ["*", "^0.1.0", ">=0.1.0", ">=0.2.0 <0.1.0", ">=0.1.0 <0.1.0"] {
		not versions.valid_range(constraint)
		not versions.accepts("0.1.0", constraint)
	}
}
