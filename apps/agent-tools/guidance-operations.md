# Read Modeling Guidance

Use the absolute `CA_PYTHON` interpreter selected by the modeling skill or
[operator setup](../../docs/user/build-and-maintain-a-design-graph.md). The commands do not depend on
the caller's working directory.

Guidance requires the compact package, which uses `bounded-survey`. Detailed
investigation modes are unavailable. Resources from a selected package cannot fall
back to another installation.

Before dispatch, configure the harness's output and history retention limits to
accommodate reader responses. Return one bounded result per enclosing response, with
enough capacity for the command and wrapper output. Bytes and tokens are different
units. If transport truncates a result, retrieve the unavailable content with a
smaller page size. A page boundary does not narrow the reading obligation.

This procedure does not authorize an invocation or resumption excluded by the
workflow.

## Select the phase and its inputs

Use the selected package's
`workflows/system-model-construction/guidance-bundles.yaml` to choose the phase and
its conditional routes. The package and group selectors cannot be combined with
`--input`.

1. **Select a Compact group.** Supply the selected package root and group
   directly. This works before preparation and throughout construction.
   Use the ready result’s `modeler_root` once available. Change the stage
   from `preparation` to `discovery` or `authoring` as the workflow advances.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler construction guidance --modeler-root /absolute/package \
     --group state-and-subsystem --stage preparation --list --max-bytes 128000
   ```

2. **Use a compatible input when available.** For construction, an existing
   `--input /absolute/input.yaml` can supply `modeler_root` and
   `perspective_group`. The Compact invocation checklist alone lacks these
   selectors. The file can live outside the future model directory. For
   reconciliation, a compatible input without a group needs an existing
   `corpus.root`. Its selected Perspective IDs determine the areas from the
   context. Omitting the IDs selects all declared Perspectives. The workflow
   still checks constructed scope and source basis before model work.

3. **Select each group for final review.** Follow the
   [Compact review workflow](../../modelers/compact/workflows/system-model-review/main.md#required-reading-and-input).
   Use the approved package root and each selected group from the candidate
   context. Never use retained input packets to select review resources.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler construction guidance --modeler-root /absolute/package \
     --group state-and-subsystem --stage final-review --list --max-bytes 128000
   ```

   Match the returned modeler identity and revision and area identities and releases
   to the candidate before using the guidance. Bind the selected installation's contents in the review basis. A
   matching package label alone does not establish that binding. This selection
   preserves the original inputs and does not change their source or corpus evidence. A
   missing or incompatible package requires operator resolution. Do not fall back to
   another modeler or an earlier review phase.

## Read the required resources

The selected workflow and its explicitly required dependencies define the
instruction read boundary. Follow conditional references when their conditions
apply. Navigation links to indexes, parents, design documents, or other workflows do
not add reading obligations. A required reference to a section requires only that
section.

1. **Choose which resources to request.** `--list` returns paths
   in `entries[].path`, plus area bindings and conditional routes. Follow its
   top-level `next_cursor` until `complete` is true. Compare these requirements with
   the content available in the receiving agent's context. Request only unavailable
   resources by repeating `--resource` with listed absolute paths. If nothing is
   missing, no text request is needed. Omit `--list` and `--resource` only when all
   phase content is needed.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler construction guidance \
     --modeler-root /absolute/package --group state-and-subsystem \
     --stage authoring --resource /absolute/package/semantic-areas/area/representation-profile/main.md \
     --max-bytes 128000
   ```

   Replace the example resource with a path returned by that phase's selection. An
   unlisted request, missing required resource, invalid binding, or unsafe path fails
   explicitly. Correct the selection or supply before retrying.

2. **Read the returned text.** The response identifies the selected areas and
   contains one ordinary file-reader result in `reading`. Read its verbatim
   `segments[].text` and continue with `--cursor <reading.next_cursor>` using the
   same selectors, stage, and resource subset until `reading.complete` is true. The
   byte limit includes the bundle metadata and nested reader result. Set it
   explicitly, up to 128,000 serialized UTF-8 bytes. Omitting it retains the
   24,000-byte default. A common filesystem ancestor serves only as the reader's
   root. Every selected path is first checked within its prepared tooling or area
   root. No generated guidance file or continuation state is written to disk.

3. **Instruction reuse and recovery.** Read required instructions once and reuse
   their content while it is available. The receiving agent judges its own context.
   Another agent's reads do not satisfy that requirement. Do not create a context
   ledger or poll instruction files or scope changes. After an interruption, recover
   the selected workflow and work state, then request only unavailable required
   content for the next decision.

   Instruction reuse does not preserve validation or review when their checked inputs
   change. Apply the selected workflow's revalidation rules.

4. **Conditional resources and bounded sections.** Read conditional methods,
   templates, consumed endpoint definitions, or diagnostic references through
   `files read` when the manifest's condition applies. A complete response
   establishes delivery of the requested resources. It does not establish that every
   conditional obligation was met. Existing `discovery` and `authoring` commands
   remain supported. Their resources follow the phase manifest. Facet templates are
   conditional in the compact package.

   Conditional resources and bounded sections can also be read directly from their
   declared paths when the tool is unavailable or unnecessary.
