# Validate a system model

## Contents

1. **[Check the active model](#1-check-the-active-model)**
2. **[Read the result](#2-read-the-result)**
3. **[Investigate a failed check](#3-investigate-a-failed-check)**

<a name="validate-current-files"></a>

## 1. Check the active model

After the **Design Graph** skill builds or updates a **system model**,
use `ca validate-model` to check the model’s structure and the relationships
between its parts. For example, it can detect a circular dependency between
two concepts even when both references point to existing definitions.

The command checks the current model files, including uncommitted changes.
Wait for the assistant to finish and keep the model unchanged during validation.

Activate the toolkit environment on
[macOS or Linux](install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](install-toolkit-on-windows.md#activate-the-toolkit-environment).
[Install jq](https://jqlang.org/download/) if needed, then run the following
command at the root of the source repository to see a short summary.

```sh
ca validate-model --format json | jq -c "{outcome, coverage}"
```

<a name="interpret-a-full-validation-result"></a>

## 2. Read the result

A successful validation produces this summary.

```json
{"outcome":"pass","coverage":"complete"}
```

Look for both values. `complete` means the toolkit finished every applicable
check. `pass` means the model satisfied them.

To confirm which version of the software the model describes,
[check the baseline](build-and-maintain-a-design-graph.md#check-the-result).
For a shared model, [verify the baseline locally](manage-system-model-workspaces.md#verify-a-shared-system-model)
before requesting an update.

## 3. Investigate a failed check

If the result differs or no summary appears, run the command on its own
to see the full report.

```sh
ca validate-model
```

- **The toolkit can’t find the model.** [Check which model is active](manage-system-model-workspaces.md#1-find-the-active-model)
  for this source checkout. If you’re working from another directory,
  supply the path to the source checkout with `--source-root`. For source
  outside Git, also supply the model directory with `--model-directory`.
- **The report identifies a model error.** Give the assistant the diagnostic
  code, message and file location. Ask it to investigate the issue with the
  **Design Graph** skill, then repeat validation after the update.
- **A check couldn’t run.** Follow the diagnostic to resolve the problem
  before retrying. If you use a custom modeler, review the
  [policy execution limits](../api/validate-a-committed-system-model.md#policy-execution-limits).
