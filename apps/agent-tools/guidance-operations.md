# Read modeling guidance

The compact modeler defines the instructions for each stage of system
modeling. The `ca modeler construction guidance` command lists the resources
that apply to a stage and retrieves their text from the selected installation.
The workflow determines whether an operation may start or resume.

Set `CA_PYTHON` to the absolute path of the interpreter selected by the
modeling skill or [operator setup](../../docs/user/build-and-maintain-a-design-graph.md).
The commands work from any directory. This release supports the compact
modeler’s `bounded-survey` method. Detailed investigation modes are unavailable.
If the selected package lacks a resource, resolve the problem in that
installation. Do not substitute resources from another installation.

## Select the phase and its inputs

The [phase manifest](../../modelers/compact/workflows/system-model-construction/guidance-bundles.yaml)
in the selected modeler package defines the stages and the conditions for
additional reading. The workflow determines which of the following inputs
to use. Supply either `--modeler-root` and `--group` together or `--input` alone.

### Construction

The compact modeler organizes construction into
[Perspective groups](../../modelers/compact/workflows/system-model-construction/main.md#perspective-groups).
Each group covers one or more related views of the system. Select the group
assigned to the current operation.

Before workspace preparation, use the root of the selected package. The
following command lists the preparation instructions for the State and
Subsystem group.

```sh
"$CA_PYTHON" -I -m continuous_assurance modeler construction guidance --modeler-root /absolute/package \
  --group state-and-subsystem --stage preparation --list --max-bytes 128000
```

After preparation, use `modeler_root` from the ready result. Keep the same
group and change `--stage` to `discovery` or `authoring` as work advances.

### Construction or reconciliation with an existing input file

For construction, `--input /absolute/input.yaml` can replace both selectors
when the file supplies `modeler_root` and `perspective_group`. The
[invocation checklist](../../modelers/compact/methodology/input.template.yaml)
for the compact modeler records the requested operation but omits both
fields. Use the two selectors above when working from that checklist.
A compatible input file can reside outside the future model directory.

For reconciliation, an input without a group requires an existing
`corpus.root`. The command uses the selected Perspective IDs to look up
the corresponding areas in the model context. Omitting the IDs selects
all declared Perspectives. The workflow still checks the scope of completed
construction and the source used for it before work begins.

### Final review

The [system model review workflow](../../modelers/compact/workflows/system-model-review/main.md#required-reading-and-input)
requires the approved package root and the groups selected from the candidate
model’s context. Request guidance separately for each group. Never use retained
input packets to select review resources.

```sh
"$CA_PYTHON" -I -m continuous_assurance modeler construction guidance --modeler-root /absolute/package \
  --group state-and-subsystem --stage final-review --list --max-bytes 128000
```

Before using the instructions, compare the modeler identity and revision
and each area’s identity and release with the candidate. A package label
alone cannot identify the contents reviewed. Record which installed
contents the review used, preserving the original inputs and their source
and corpus evidence. If the package is missing or incompatible, stop for
operator resolution. Do not switch modelers or use an earlier review phase.

## Read the required resources

The selected workflow determines what the receiving agent must read.
A reference to a section requires only that section. Links to indexes,
parent documents, designs or other workflows add no reading requirement
unless the workflow explicitly requires them.

Before dispatch, configure the harness to return and retain one complete
command result per response, including wrapper output. The command limits
serialized UTF-8 bytes, while a host may limit tokens. If the host truncates
a result, request the missing content with a smaller page size. The reading
requirement extends across all pages.

1. **List the resources.** With `--list`, the command returns paths in
   `entries[].path`, area bindings and conditional routes. Continue with
   the top-level `next_cursor` until `complete` is true. The receiving agent
   compares the list with instructions available in its own context.
   Another agent’s reading cannot supply missing context.

2. **Request missing text.** Repeat `--resource` for each missing absolute path
   from the list. Replace the example path below with one listed for the
   selected stage. If all required text is available, skip this request.
   Omit both `--list` and `--resource` only to retrieve the entire stage.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler construction guidance \
     --modeler-root /absolute/package --group state-and-subsystem \
     --stage authoring --resource /absolute/package/semantic-areas/area/representation-profile/main.md \
     --max-bytes 128000
   ```

   The command checks each path against its prepared tooling or area root.
   A common parent directory serves only as the file reader’s root. If the
   command reports an unlisted path, missing resource, invalid binding or
   unsafe path, correct the selection or installation before retrying.

3. **Read every page.** The response identifies the selected areas and
   contains one file-reader result in `reading`. Read the verbatim
   `segments[].text` and continue with `--cursor <reading.next_cursor>` until
   `reading.complete` is true. Retain the selectors, stage and resource subset.
   The byte limit covers the metadata and nested result. It defaults to
   24,000 bytes and accepts up to 128,000. The command writes neither a
   guidance file nor continuation state to disk.

4. **Check conditional requirements.** A complete response covers only the
   resources requested. The phase manifest determines which methods,
   templates, endpoint definitions and diagnostic references apply to
   `--stage discovery` and `--stage authoring`. For the compact modeler,
   Facet templates are conditional. Use `ca modeler files read` for the
   additional material required at each stage. When the tool
   is unavailable or unnecessary, read the resources or required sections
   directly from their declared paths.

After an interruption, recover the workflow and work state. Reuse instructions
still available in the receiving agent’s context and request only the missing
material needed for the next decision. Do not create a reading ledger or
poll instruction files or scope changes. If checked inputs have changed,
apply the workflow’s revalidation rules before relying on prior validation
or review.
