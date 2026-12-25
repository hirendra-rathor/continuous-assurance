# Validate a committed system model

## Contents

1. **[Select the model and commit](#1-select-the-model-and-commit)**
2. **[Save the validation report](#2-save-the-validation-report)**
3. **[Evaluate the result in CI](#3-evaluate-the-result-in-ci)**
4. **[Check policy execution limits](#4-check-policy-execution-limits)**

<a name="validate-a-committed-corpus"></a>

## 1. Select the model and commit

Use `ca validate` when a continuous integration (CI) job needs to show
which version of a **system model** passed validation. The command runs
the same checks as [`ca validate-model`](../user/validate-a-system-model.md)
and records the Git commit that contains the model files.

In the [shared workspace example](../user/manage-system-model-workspaces.md#associate-a-shared-model),
the team commits the Flask and Click models to `assurance-models`. The
commit you validate belongs to `assurance-models`. The Flask source
commit identifies the version of the software the model describes.
The CI job can validate the model without checking out the Flask source
repository.

Activate the toolkit environment on
[macOS or Linux](../user/install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](../user/install-toolkit-on-windows.md#activate-the-toolkit-environment).
Check out the revision under review in `assurance-models`. From the root
of that checkout, confirm that `git status --short` prints nothing, then
find the commit ID and the context file for the Flask model.

```sh
git status --short
git rev-parse HEAD
git ls-files "flask/*/corpus-context.yaml" "flask/*/source.yaml"
```

```text
0017f34d7509e4e29d7b873eb1bed1309e1cb2d0
flask/model/corpus-context.yaml
flask/model/source.yaml
```

| Option | How to choose the value |
| --- | --- |
| `--corpus-root` | Use `.` when the job runs at the root of `assurance-models`. Otherwise, supply the full path to that checkout. |
| `--revision` | `HEAD` selects the checked-out commit. To check that CI selected the intended revision, supply the expected commit ID instead. It must match `HEAD`. |
| `--repository-id` | Open `flask/model/source.yaml` and use the value of `repository` under `binding`. Here it’s `repo:flask`. |
| `--context` | Use the path to `corpus-context.yaml` relative to the repository root. Use forward slashes and omit any leading `./`. |

## 2. Save the validation report

Run one command per model. The context identifies the modeler package.
To use another installation of that package, review the
[policy execution limits](#policy-execution-limits) and pass the package
directory with `--modeler-root`.

Keep the checkout clean throughout validation.
Save the JSON report outside the checkout so the output file won’t appear
as an untracked change. In Windows Command Prompt, replace each trailing
`\` with `^`.

```sh
ca validate --corpus-root . --revision HEAD \
  --repository-id repo:flask --context flask/model/corpus-context.yaml \
  --format json > ../flask-validation.json
```

<a name="interpret-a-full-validation-result"></a>

## 3. Evaluate the result in CI

Preserve the exit status of `ca validate` and capture stderr in the job
log. Only exit status `0` establishes a complete pass.

| Exit status | What the job should do |
| --- | --- |
| `0` | Keep the report with the commit under review. |
| `1` | Fail the check and retain the report. Inspect the diagnostics and any blocked checks before retrying. |
| `2` | Fail the check and inspect stderr. The command produced no report. For `corpus.source-changed`, restore a clean, stable checkout and rerun. |

Use [jq](https://jqlang.org/download/) to summarize a saved report.

```sh
jq -c "{outcome, coverage, revision: (.inputs.repositories[] | select(.revision) | .revision)}" ../flask-validation.json
```

```json
{"outcome":"pass","coverage":"complete","revision":"0017f34d7509e4e29d7b873eb1bed1309e1cb2d0"}
```

Compare `revision` with the commit ID from section 1. The report also records
the selected modeler and Semantic Area releases. After an area upgrade,
[review affected relationships](../../product/design/versioning-specification.md#partial-maintenance-and-area-upgrades)
even in unchanged files.

Terminal reports escape control characters, embedded newlines and
bidirectional formatting. JSON preserves the original diagnostic values.
For programmatic validation, see the
[Python API](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/api/read-and-compile-system-models.md#validate-a-selection).

<a name="policy-execution-limits"></a>

## 4. Check policy execution limits

Validation runs Rego policies supplied by the selected modeler or
Semantic Area, including packages selected with `--modeler-root` or
`--area-root`. Only run policies you trust.

- **On macOS**, a policy can exhaust memory before the evaluator reaches
  its time, output or file limits.
- **On Linux**, the evaluator also limits virtual address space. Use Linux
  when the job requires a hard memory bound. The amount of available heap
  memory can be smaller than the address space limit.

See the [policy execution contract](https://github.com/hirendra-rathor/continuous-assurance/blob/main/src/continuous_assurance/contract_validation/design.md#policy-execution-limits)
for conditions that block a check.
