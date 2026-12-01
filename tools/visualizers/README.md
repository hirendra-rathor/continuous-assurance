# Review Visualizers

Shared review mechanics live under `continuous_assurance._tools.visualizers`,
so the installed distribution owns their imports and assets. This checkout
directory contains adapters that interpret repository artifacts.

## Package boundaries

| Package | Responsibility |
| --- | --- |
| [`core/`](../../src/continuous_assurance/_tools/visualizers/core/) | HTTP lifecycle, static mounts, the derived review-document contract, and representation-neutral browser utilities; owned by the installed runtime |
| [`graph/`](../../src/continuous_assurance/_tools/visualizers/graph/) | Graph layout, geometry, viewport interaction, and graph-surface styles; owned by the installed runtime |
| `fact_graph/` | FactGraph analysis and browser modules shared by the current-state and diff applications |
| `fact_graph_viewer/` | Current FactGraph adapter and application composition |
| `fact_graph_diff_viewer/` | Git-backed FactGraph comparison adapter and application composition |
| `scenario_graph_viewer/` | ScenarioGraph and FactGraph-reference adapter and application composition |
| [`mermaid/`](../../src/continuous_assurance/_tools/visualizers/mermaid/) | Renders captured Mermaid source for Design Explorer’s document reader and interactive explanation graphs |
| [`apps/design-explorer/`](../../apps/design-explorer/README.md) | Design Explorer for reading a system model and its reusable definitions |
| `behavior_model_viewer/` | Integrity-gated Behavior-Model projection adapter and semantic-steering review application |
| `schema_vocabulary_explorer/` | Runtime schema, package, reference, and controlled-value adapter and application composition |

Dependencies point toward the shared layers:

```text
application -> domain package -> core
application -> graph -----------> core
application --------------------> core
```

An application must not import another application. Shared code moves to the
narrowest package whose semantics fit every consumer; representation-neutral
behavior belongs in `core`, graph behavior in `graph`, and FactGraph-specific
behavior in `fact_graph`.

## Application seam

Each server declares its index, static mounts, exact JSON routes, health
metadata, and expected client-error types. The shared runtime owns safe static
file resolution, JSON responses, health dispatch, request logging, threaded
serving, port fallback, and process lifecycle.

Each artifact adapter remains authoritative for domain interpretation. Browser
modules likewise keep domain labels, filters, inspector fields, and projection
rules in the application or domain package. The shared layers own mechanics
such as fetching, escaping, search presentation, layout, geometry, and pointer
interaction.

The review-document contract is a derived transport boundary, not a new source
of domain truth. Its `data` fields preserve adapter-specific information and
its `presentation` fields carry renderer hints. Validate documents at the
exchange boundary so duplicate occurrences and broken references fail close
to the adapter that produced them.

## Adding a visualizer

1. Put source interpretation in a small application-owned adapter.
2. Compose the shared server and only the static layers the application uses.
3. Keep the application bootstrap as orchestration; split cohesive state,
   rendering, inspection, search, commands, and interaction modules when those
   responsibilities become independently reviewable.
4. Add focused adapter, HTTP, module, and regression tests. Add a Design Explorer
   route when the input contract fits that application; reserve a separate
   `Makefile` entrypoint for a genuinely independent runtime.
5. Promote a behavior only after its semantics are shared by another
   application. Prefer cohesive modules over either monoliths or line-count
   driven fragmentation.

Run the applications from the repository root:

```sh
make fact-graph-viewer
make fact-graph-diff-viewer
make scenario-graph-viewer
ca browse
make behavior-model-viewer \
  BEHAVIOR_MODEL_VALIDATION_MODE=full \
  BEHAVIOR_MODEL_PROJECTION=/exact/input/projection.yaml \
  BEHAVIOR_MODEL_CANDIDATE=/exact/input/behavior-models.yaml \
  BEHAVIOR_MODEL_CANDIDATE_REPO_PATH=studies/example/candidates/behavior-models.yaml \
  BEHAVIOR_MODEL_WORKSPACE=/exact/input/workspace.yaml \
  BEHAVIOR_MODEL_RECORDS=/exact/input/record-chain.yaml
make schema-vocabulary-explorer
```

The Behavior-Model viewer also supports an explicit `candidate-bound` mode for
read-only graph review from only the durable projection and its exact candidate.
That reduced-input mode proves candidate-to-projection parity but does not claim
workflow freshness and does not offer checkpoint or steering export.

## Design Explorer

Run `ca browse` from a source checkout to read its selected assurance model or
inspect model definitions. The definitions are available even when the checkout
has no readable model.

See the Explorer
[design and contract index](../../apps/design-explorer/README.md#design-and-contracts)
for supported HTTP interfaces, the [operating procedures](../../apps/design-explorer/operations.md)
for configuration, and the [verification instructions](../../apps/design-explorer/AGENTS.md#verification)
for qualification commands.

## Schema and vocabulary explorer

The schema and vocabulary explorer is built from current repository sources
when the process starts. `make check-schema-vocabulary-explorer` exercises the
same discovery and validation boundary without starting a server or writing a
generated manifest.
