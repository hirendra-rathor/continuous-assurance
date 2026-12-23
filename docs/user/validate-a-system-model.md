# Validate a system model

Choose the files to check. The source repository contains the software being
modeled. The *corpus* is the collection of model files being checked. A team
may keep them in a separate Git repository.

| Task | Command | What a successful check establishes |
| --- | --- | --- |
| Check the active model on disk | `ca validate-model` | Current files pass the applicable source, compilation and graph checks. |
| Check a committed model in CI | `ca validate` | The selected model commit passes the same full checks. |
| Check selected committed Markdown files | [`ca check`](check-system-model-files.md) | The requested structural and reference checks found no errors. Coverage is partial. |

## Validate current files

Activate the [installed environment](install-toolkit.md). Keep files stable
during the check. For a supplied modeler or Semantic Area package, first
review the [policy execution limits](#policy-execution-limits).

```sh
ca validate-model
```

- **From the source worktree**, the command uses the registered model and its
  declared repository and modeler. From another directory, add
  `--source-root /path/to/source`. For a source outside Git, also supply
  `--model-directory /path/to/model`.
- **For an explicit model directory**, use `ca validate-model --corpus-root /path/to/model --repository-id repo:example`.
  Substitute the repository identity declared by the model. The filesystem
  selection includes untracked and ignored files. The default context is
  `model/corpus-context.yaml`.
- **For a machine-readable report**, add `--format json`. Check for both
  `outcome: pass` and `coverage: complete`. Read the captured source,
  modeler and area selections before applying a result to other work.

## Interpret a full validation result

| Exit status | What to do |
| --- | --- |
| `0` | The selected inputs passed. To retain qualification for a modeling attempt, use the [lifecycle validation step](../../apps/agent-tools/model-lifecycle-operations.md#author-and-validate). |
| `1` | Inspect the diagnostics, completed checks and blocked checks. Correct the reported model or selection and repeat validation. |
| `2` | No accepted report was produced. Check stderr for usage, installation, filesystem, evaluator or inconsistent capture errors. Standard output is empty. |

A pass establishes conformance for the captured inputs. Use
[local verification](manage-system-model-workspaces.md#verify-a-shared-system-model)
to confirm an imported maintenance baseline and
[independent review](build-and-maintain-a-design-graph.md#prepared-operations-and-independent-review)
to assess meaning and evidence. The operator decides publication.

Terminal reports from all three commands escape control characters, embedded
newlines and bidirectional formatting so source text cannot forge report lines.
For example, `\x1b` denotes an escape and `\n` an embedded newline. Operational
errors occupy one physical line on stderr. JSON preserves the diagnostic values.

## Validate a committed corpus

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

## Policy execution limits

Validation runs Rego policies supplied by the selected modeler or Semantic
Area, including packages selected with `--modeler-root` or `--area-root`.
On macOS, use trusted policies. Time, output and file limits apply, but a
policy can exhaust memory before termination. When a hard memory bound is
required, use Linux. Its address-space limit bounds virtual memory and does
not guarantee an equivalent policy heap. See the
[policy execution contract](https://github.com/hirendra-rathor/continuous-assurance/blob/main/src/continuous_assurance/contract_validation/design.md#policy-execution-limits)
for blocked checks.

## Maintenance and area upgrades

Validate changed and retained content together to check references across the
selected scope. After an area release changes, review affected Perspectives
and dependent knowledge even in unchanged files. See the
[area upgrade rules](../../product/design/versioning-specification.md#partial-maintenance-and-area-upgrades).

For programmatic checks, see [Python validation and compilation](https://github.com/hirendra-rathor/continuous-assurance/blob/main/docs/api/read-and-compile-system-models.md#validate-a-selection).
