# Runtime Resources

The core commands and Agent Tools obtain their default contracts, policies,
modelers, and workflow instructions from the resource namespace belonging to
their Python installation. Explicit caller-supplied tooling or modeler roots
retain their existing meaning. The caller's working directory does not select
an installation.

The build maps `continuous_assurance_resources` to the authored repository tree
for editable development. A wheel contains only the resource files declared in
`pyproject.toml`; it distributes the compact modeler and excludes the detailed
reservation, qualification material, and authored resource-tree Python modules.
The source tree also supplies no detailed implementation; its directory contains
only the future-purpose README.
Disabling `include-package-data` prevents implicit manifest entries from adding
files outside the declared package data. A generated package initializer prevents
Python from merging installed resources
with another resource namespace on its search path. The build
clears its previous resource output before copying this allowlist, so removed
resources cannot survive a rebuild. Canonical source files remain in their
existing ownership locations.

`runtime_resources.runtime_root` uses the imported package's single filesystem
directory, ignoring virtual import-hook entries. This also supports Python 3.11,
whose resource reader cannot handle setuptools' virtual namespace path.
Supported installations expose filesystem resources
because modelers deliver paths that agents and OPA read. The resolver does not
inspect editable-install metadata, search the current directory, or substitute
a different checkout when resources are missing. The selected installation and
its resources remain stable throughout an operation.

The wheel installs a platform-specific OPA executable in
`continuous_assurance/_bin/` as `opa.exe` on Windows and `opa` on Linux and
macOS. Policy evaluation and binding checks use the installed executable
independently of the host's executable search path. The wheel build
verifies the upstream asset checksum and includes its redistribution notices.
The evaluator identifies its wheel through the distribution's recorded files
and confirms that the distribution owns the imported code. Missing resource
initializers or executables must not select a host OPA instead. Runtime checks
use the same evaluator selection as validation.
The [OPA update procedure](../../distribution/opa/README.md) describes how to
maintain both release inputs.
Editable checkouts use their development evaluator.

Assistant setup verifies that the CLI and its isolated worker interpreter load
the same wheel before installing the native MCP plugin from the wheel-owned marketplace.
The [setup transaction](assistant-setup.md) owns publication and recovery. After
installation, `ca modeler doctor --assistant` checks the registration and every skill's binding and instruction files
without preparing a workspace. When a skill destination is selected, the doctor report
identifies the checked skill root in `skill_directory` and the text `Skills` line.
The checkout bootstrap admits wheels with the current owned runtime-helper layout
and bundled OPA resources before changing a runtime or its skills. It rejects an
unsupported archive before environment creation or replacement. Restore such an
artifact with its matching checkout; this bootstrap does not promise inspection
of historical software layouts. The selected wheel declares its four MCP
skills through `SKILLS` and their resource location through `SKILL_RESOURCE_PATH`.
The [assistant setup requirements](assistant-setup.md#catalog-and-launcher)
distinguish toolkit-managed and portable bindings.

The installed-wheel test verifies the distribution boundary and exercises
compact-model preparation and every phase's guidance through the installed
code. Existing component suites own modeling rules, source stability,
preparation preservation, and validation failures. These packaging checks need
neither an agent binary nor model-generation credentials.
