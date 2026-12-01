# Corpus Authoring Checks

Use `ca check` to check the structure and typed references of committed Markdown in a selected
corpus. Activate the [installed environment](install-skills.md) and supply the corpus checkout,
its declared source repository identity, and the context path relative to its root.

```sh
ca check --corpus-root /path/to/corpus --corpus-id repo:example \
  --system model/corpus-context.yaml --revision HEAD
```

Use `ca check --help` for file selection. For current working files, use
[`ca validate-model`](corpus-integrity.md#validate-current-files).

## Select Corpus Inputs

Select the system's `corpus-context.yaml` with `--system PATH`; repeat the option
for independent system roots in one repository. The default is
`corpus-context.yaml` at the repository root. Its directory is the base for
`corpus:/` links. The captured metadata selects the Corpus Layout through
`layout_version`; the current layout uses `<area>/<facet-kind>/<subject>.md`.
The metadata and Markdown are read from the same selected commit.

The default document selection contains the Markdown members admitted by that
layout. An uncapturable or invalid context contributes no discovered members;
other selected roots still receive checks. The reader reports missing or unsupported layout
declarations. Use repeated `--file` arguments to
restrict the selection to admitted members; paths are relative to the corpus
repository root. Facet paths use lowercase slugs. With the current layout,
`documents` must be empty and supporting material belongs outside the model root.
Workspace consumers capture that material separately for reading.

Include referenced Facet files in the selection so the checker can resolve their
declarations. The command resolves
local refs to the checked-out Git commit and reads tracked files from disk.
Commit a draft before checking: staged, unstaged, or untracked changes reject the
operation. A final Git status and commit check detects persistent changes during
checking. The command emits `corpus.source-changed` on stderr, returns status 2,
and emits no accepted report for that failure. Transient changes restored before
completion are outside this guarantee. Use `validate-model` for uncommitted work.

Discovery checks each resolved document once when symlinks refer to the same
file. Repeated explicit selections produce a diagnostic naming both requested
paths and their shared resolved file.

## Select Semantic Areas

The prepared context selects the modeler by its declared identity and revision. The installed
package supplies its areas. To select a different installation of the matching package, use
`--modeler-root /path/to/package`.

The engine discovers every immediate package directory, reads its
`manifest.yaml`, and derives its identity, release, and `layout_version`.
Directory names do not select identities. Root files and hidden directories
are ignored; package directories must not be symlinks. The loader captures
manifest-bound models, profiles, templates, and policies within their package
boundaries and validates the dependency ranges and DAG across the whole set.
Callers do not enumerate areas or assemble dependency combinations.
Multiple selected contexts must use the same layout and, when packaged, the
same modeler identity and revision. Run different packages separately.

Each corpus Perspective's sole `version` must match its governing area in this
set. Missing areas and incompatible releases produce diagnostics; the engine
does not search for another set or replace a release. Bounded contract examples
remain fixtures and are never substituted for an unavailable area.

Area inputs use `repo:semantic-areas` with `source: local-files` and paths
relative to the supplied directory. No Git metadata or deployment record is
required for area files. Packaged contexts also retain their modeler reference
and manifest under `repo:modeler`. The schemas and shared policy library remain
under `repo:tooling`, while committed corpus records retain their commit IDs. Keep
local inputs unchanged during capture and invoke a new command after editing
them. The structural authoring command does not evaluate area policies; use
integrated validation for that check.

## Interpret Results

Text output distinguishes local tooling resources from selected corpus commit
IDs. Diagnostics include the file, line, column, and JSON Pointer when available.
`--format json` emits canonical `ValidationResult` JSON. Exit status `0` means the
requested authoring checks completed without errors; `1` means input or authoring
errors; `2` means invalid command usage, unavailable Git execution, or unusable
governing schemas, reported on stderr. Text reports and operational errors follow
the shared [terminal presentation rules](corpus-integrity.md#validate-current-files);
JSON preserves the diagnostic values.

Every report has `coverage: partial`. An error-free report has
`outcome: incomplete`; a report containing errors has `outcome: fail`. `phases`
is empty because the complete source phase also includes Semantic Area policies.
Compilation, graph integrity, and publication qualification remain separate
responsibilities. `scope.files` records resolved corpus files; diagnostics name
selections that could not be resolved. `scope.perspectives` lists the Perspectives
supplied by usable selected context.

In a source checkout, the [package guide](../src/continuous_assurance/README.md)
describes the reusable interfaces and their component and verification diagrams. The
[exchange contract](../contracts/continuous-assurance/corpus-interfaces.md)
defines the JSON payloads.
