# Shared tests

Start with the boundary you want to exercise. Within each layer, look for the
component that owns the behavior. End-to-end directories use the name of the
user journey.

| Directory | Boundary | Example |
| --- | --- | --- |
| [unit](unit/) | One implementation responsibility with controlled inputs. | The [lexical matcher](unit/graph_access/test_lexical.py) preserves original offsets while matching Unicode text. |
| [component](component/) | A component through its API, with the internals it needs for that behavior. | [Graph reporting](component/graph_access/test_reporting.py) combines selection, traversal, and pagination over a synthetic graph. |
| [integration](integration/) | Cooperation between real components or an external tool. | [Graph Access](integration/graph_access/test_graph_access.py) queries snapshots built from Git inputs by the compiler and OPA policies. |
| [end_to_end](end_to_end/) | A supported user action through to its observable result. | The [workspace preparation command](end_to_end/workspace_preparation/test_command.py) runs from another working directory and creates or reuses the operator's workspace. |

The root [conftest.py](conftest.py) supplies common corpus fixtures. The
[integration compiler fixtures](integration/compiler/compilation_support.py)
provide disposable Git inputs for compilation and validation journeys.

Pytest uses `e2e` for the `end_to_end/` layer. The `component` marker selects a
test kind, while an owner marker such as `scope_graph_access` selects that
component's suites across layers.

The `contract` pytest marker identifies tests of an agreement, such as a schema,
record format, or compatibility rule. For example, [MCP exchange tests](unit/corpus_mcp/test_mcp_contracts.py)
check payload shapes, and the [source path tests](integration/sources/test_paths.py)
check that the loader and its exchange schema accept the same names.

From a [prepared checkout](../DEVELOPMENT.md#prepare-the-environment), these
commands select the shared journeys, the contract checks, and the Graph Access
component tests.

```sh
uv run --locked pytest tests/end_to_end/
uv run --locked pytest tests/ -m contract
uv run --locked pytest -m 'component and scope_graph_access'
```

[Design Explorer](../apps/design-explorer/tests/), [Corpus MCP Server](../apps/corpus-mcp/tests/),
and [Agent Tools](../apps/agent-tools/tests/) keep their application suites
alongside their code. They include browser, stdio, and agent command journeys.
Design Explorer also keeps its JavaScript tests there. The [OPA integration suite](integration/integrity/test_shared_policy_library.py)
runs shared Rego unit tests stored alongside their policies.

For a new test, register the file and owner in the [suite inventory](../tools/testing/suites.yaml)
with the layer declared by its shared directory; collection rejects conflicting
layer markers. Follow the [classification and checkpoint rules](../tools/testing/design.md#test-classification).
