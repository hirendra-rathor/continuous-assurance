# Validate a system model

## Contents

1. **[Choose a validation command](#1-choose-a-validation-command)**
2. **[Validate current files](#2-validate-current-files)**
3. **[Validate a committed model in CI](#3-validate-a-committed-model-in-ci)**
4. **[Interpret a full validation result](#4-interpret-a-full-validation-result)**
5. **[Recheck the model after an update](#5-recheck-the-model-after-an-update)**
6. **[Check policy execution limits](#6-check-policy-execution-limits)**

## 1. Choose a validation command

Validation checks whether the files in a **system model** conform to the
applicable rules. Those files form the **corpus** and may reside in a
different repository from the software they describe.

Before running `ca` in a new terminal, activate the toolkit environment on
[macOS or Linux](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](install-toolkit-on-windows.md#activate-the-toolkit-environment).
Choose the command according to the revision under review and the
coverage required.

| Task | Command | What a successful check establishes |
| --- | --- | --- |
| Check the active model on disk | [`ca validate-model`](#validate-current-files) | Current files pass the applicable source, compilation and graph checks. |
| Check a committed model in CI | [`ca validate`](#validate-a-committed-corpus) | The selected model commit passes the same full checks. |
| Check selected committed Markdown files | [`ca check`](check-system-model-files.md) | The requested structural and reference checks found no errors. Coverage is partial. |

If you supply a modeler or Semantic Area package, review the
[policy execution limits](#policy-execution-limits) before running either full check.

<a name="validate-current-files"></a>

## 2. Validate current files

Run the following command at the root of the source worktree. It checks
the active model on disk, including uncommitted changes. Keep the files
stable during the check.

```sh
ca validate-model
```

- **Registered model.** The command uses the repository and modeler
  declared by the registered model. From another directory, add
  `--source-root /path/to/source`. For a source outside Git, also supply
  `--model-directory /path/to/model`.
- **Explicit model directory.** Run `ca validate-model --corpus-root /path/to/model --repository-id repo:example`
  with the repository ID declared by the model. The filesystem selection
  includes untracked and ignored files. The default context path is
  `model/corpus-context.yaml`.

<a name="validate-a-committed-corpus"></a>

## 3. Validate a committed model in CI

Use a clean checkout of the **model repository** at the intended commit.
The example assumes a prepared model at the repository root. Replace the
path and repository ID with those of the selected model.

```sh
ca validate --corpus-root /path/to/corpus --revision HEAD \
  --repository-id repo:example --context model/corpus-context.yaml --format json
```

- **Select the context.** Use a canonical path relative to the corpus root
  with `/` separators. Exclude absolute or drive-prefixed paths, empty segments,
  `.`, `..`, backslashes and control characters. The same rule applies to
  `--context` with an explicit filesystem root.
- **Match the package.** The context selects the installed modeler. Use
  `--modeler-root` to select another installation of that package. Run
  different package selections separately.
- **Retain CI evidence.** Save JSON outside the checkout. Preserve the exit
  status and stderr. Validation checks the revision, file membership and
  cleanliness at acquisition and completion. For `corpus.source-changed`
  (status `2`), stabilize the checkout and repeat the check.

<a name="interpret-a-full-validation-result"></a>

## 4. Interpret a full validation result

For both `ca validate-model` and `ca validate`, add `--format json`
to obtain a machine-readable report. Check for both `outcome: pass`
and `coverage: complete`. The recorded source, modeler and area selections
identify the inputs the result covers.

| Exit status | What to do |
| --- | --- |
| `0` | The selected inputs passed. To retain qualification for a modeling attempt, use the [lifecycle validation step](../../apps/agent-tools/model-lifecycle-operations.md#author-and-validate). |
| `1` | Inspect the diagnostics, completed checks and blocked checks. Correct the reported model or selection and repeat validation. |
| `2` | No accepted report was produced. Check stderr for usage, installation, filesystem, evaluator or inconsistent capture errors. Standard output is empty. |

A pass establishes conformance for the captured inputs. An imported model
also needs [local verification](manage-system-model-workspaces.md#verify-a-shared-system-model)
before its baseline can support maintenance. An [independent review](build-and-maintain-a-design-graph.md#request-an-independent-review)
assesses whether the evidence supports the claims. The operator decides
whether to publish the model.

Terminal reports from all three commands escape control characters, embedded
newlines and bidirectional formatting so source text cannot forge report lines.
For example, `\x1b` denotes an escape and `\n` an embedded newline. Operational
errors occupy one physical line on stderr. JSON preserves the diagnostic values.

<a name="maintenance-and-area-upgrades"></a>

## 5. Recheck the model after an update

Validate changed and retained content together to check references across the
selected scope. After an area release changes, review affected Perspectives
and dependent knowledge even in unchanged files. See the
[area upgrade rules](../../product/design/versioning-specification.md#partial-maintenance-and-area-upgrades).

For programmatic checks, see [Python validation and compilation](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/api/read-and-compile-system-models.md#validate-a-selection).

<a name="policy-execution-limits"></a>

## 6. Check policy execution limits

Validation runs Rego policies supplied by the selected modeler or Semantic
Area, including packages selected with `--modeler-root` or `--area-root`.

- **On macOS**, use trusted policies. A policy can exhaust memory before
  the evaluator reaches its time, output or file limits.
- **On Linux**, the evaluator also limits virtual address space. Use Linux
  when a hard memory bound is required. The address-space limit does not
  guarantee an equivalent amount of heap space for a policy.

See the
[policy execution contract](https://github.com/hirendra-rathor/continuous-assurance/blob/main/src/continuous_assurance/contract_validation/design.md#policy-execution-limits)
for blocked checks.
