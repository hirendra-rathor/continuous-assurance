# Validate corpus integrity

## Validate current files

Activate the [installed environment](install-toolkit.md) and run the check from the modeled source directory.

```sh
ca validate-model
```

Use `--source-root /path/to/source` from another directory and `--format json` for a
machine-readable result. The command selects the bound repository and modeler from the registered model directory
and checks the files on disk. It runs source policies, compiles the model, and evaluates graph
integrity using the installed evaluator. Keep the files stable during capture.

| Exit status | What to do |
| --- | --- |
| `0` | The selected inputs passed all applicable checks. To retain qualification for a modeling attempt, record it through the [lifecycle operations](../../apps/agent-tools/model-lifecycle-operations.md#author-and-validate). |
| `1` | Read the diagnostics and coverage. Correct the reported model or selection and run the check again. |
| `2` | Check the command arguments, installation, filesystem access, and evaluator diagnostic on stderr. |

Exit status 2 means the command could not produce an accepted report; stdout is empty.
This includes a build whose captured graph and validation evidence are inconsistent.

The `check`, `validate`, and `validate-model` commands escape terminal control
characters, embedded line breaks, and bidirectional formatting controls in
diagnostic text and locations. For
example, an escape character appears as `\x1b` and an embedded newline as `\n`.
This keeps source content from changing terminal state or forging report lines.
JSON retains the original diagnostic values; presentation does not change the
validation outcome or exit status. Operational errors on stderr use one escaped
physical line, including errors that contain multiple tool or evaluator messages.
Their embedded line breaks remain visible as `\n`, so error content cannot forge
additional report lines.

A JSON pass has `outcome: pass` and `coverage: complete`. The report identifies the captured
sources, modeler and area selections, completed checks, and blocked checks. A complete pass
applies to those inputs. Reviewers assess semantic accuracy, and the operator decides
publication.

For an explicit filesystem model root, use
`--corpus-root /path/to/model --repository-id repo:example`. Supply the source Repository identity
declared by the model. For a prepared model, the default context path is
`model/corpus-context.yaml`. Use `--context PATH` if the model lives elsewhere in the checkout.
A filesystem capture includes untracked and ignored files within the selected model.

The `--context` value must be a canonical path relative to the selected corpus root.
Use `/` between nonempty path segments, with no absolute or drive-prefixed path,
`.` or `..` segments, backslashes, or control characters. For example, use
`model/corpus-context.yaml` without a leading `./`.

## Validate a committed corpus

Select a clean, checked-out corpus commit and its context file. The following command selects a
prepared payload at the root of its repository.

```sh
ca validate --corpus-root /path/to/corpus --revision HEAD \
  --repository-id repo:example --context model/corpus-context.yaml --format json
```

Use the repository identity declared by the model and the path relative to the corpus checkout.
The modeler declaration selects the matching installed package. Pass `--modeler-root` to select
another installation of that package. Use separate runs for different package selections.

Committed validation checks the revision, membership and cleanliness during acquisition and at
completion. If the selected commit or files change, the command reports `corpus.source-changed`
and returns exit status 2. For CI, save the JSON outside the selected corpus tree, preserve the
command's exit status, and retain failure diagnostics. Use
[authoring checks](check-system-model-files.md) for a bounded check of individual committed files.

## Policy execution limits

Validation executes Rego supplied by the selected modeler or Semantic Area,
including packages selected through `--modeler-root` or `--area-root`.
On macOS, policy execution has time, output and file limits but currently has
no hard memory bound. A supplied policy can exhaust available memory before
termination. While this guarantee remains unfinished, select policies you trust
on macOS, or use Linux when validation requires a hard memory bound.

On Linux, the evaluator applies a hard address-space limit; this bounds virtual
memory rather than promising that much usable policy heap. The
[policy execution contract](../../src/continuous_assurance/contract_validation/design.md#policy-execution-limits)
defines the limits and how exhausted checks are reported as blocked.

## Maintenance and area upgrades

Validate changed and retained content together. The validator checks references across the
selected scope. When an area release changes, examine the affected Perspectives and dependent
knowledge, including files whose bytes did not change. The
[area upgrade rules](../../product/design/versioning-specification.md#partial-maintenance-and-area-upgrades)
define the review scope.

## Python interfaces

Use `continuous_assurance.corpus_validation.validate_corpus(selection, tooling_root=...)` for
the integrated report. Use `continuous_assurance.corpus_snapshots.build_corpus` when a caller
also needs the captured graph and content. For compilation without policy evaluation, use
`corpus_snapshots.prepare_graph` and inspect compilation completeness and diagnostics.

The [compilation guide](../api/read-and-compile-system-models.md) shows how to construct a selection and read its
result. The
[exchange contract](../../contracts/continuous-assurance/corpus-interfaces.md#policy-inputs-and-validation-results)
defines scope, evidence, and diagnostics.
