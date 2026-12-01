# Repository Test Selection

This package selects and runs repository validation from changed paths and
declared component consumers. It selects affected tests during development,
broader checks for pull requests, and the full suite for the `main` checkpoint.

## Source Layout

| Source | Responsibility |
| --- | --- |
| `suites.yaml`, `suites.schema.yaml`, `inventory.py` | Test ownership, classifications, consumer dependencies, and inventory validation. |
| `selection.py` | Git comparisons and checkpoint scope. |
| `pytest_plugin.py` | Collection checks, generated markers, and shard membership. |
| `__main__.py` | Command execution and retained evidence. |
| `coverage_report.py` | Coverage combination across CI shards and retry attempts. |

## Development And Review

- [Development guide](../../DEVELOPMENT.md#validation-checkpoints): run checkpoints and investigate failures.
- [Validation requirements](design.md): maintain classification, selection, and evidence guarantees.
- [Selection flow](test-selection.mmd): review how inputs determine execution and evidence.
- The [selection tests](../../tests/component/validation/test_validation_selection.py) and [execution tests](../../tests/integration/validation/test_validation_execution.py) exercise planning, collection, and checkpoint behavior.
