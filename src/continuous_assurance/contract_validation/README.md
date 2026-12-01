# Contract Validation

This package checks reusable repository definitions and modeled corpus knowledge.
Both groups use the shared schema engine and include Python and Rego checks.

## Source Layout

| Module | Subject and behavior |
| --- | --- |
| [schemas.py](schemas.py) | Shared engine that validates a supplied value against a selected schema and returns diagnostics. Both repository and corpus checks use it. |
| [schema_uris.py](schema_uris.py), [schema_references.py](schema_references.py), [formats.py](formats.py) | Resolve canonical schema IDs, walk references in schema keywords, and check date-time values. The repository schema command and installed applications share these rules. |
| [repository/semantic_area.py](repository/semantic_area.py) | Semantic Area manifests, package membership, readable files, and dependency declarations; invokes policy binding checks after their prerequisites pass. |
| [repository/policy_bindings.py](repository/policy_bindings.py) | Bound Rego modules and entrypoints; runs OPA check/build without evaluating corpus facts. |
| [repository/area_documents.py](repository/area_documents.py) | Model definitions, profile coverage, and populated template shapes, using the shared authoring kit and Markdown front end. |
| [policy_evaluation.py](policy_evaluation.py) | Captures manifest-bound policies for the supplied-facts convenience API, then delegates execution to the captured-bundle runtime. |
| [policy_runtime.py](policy_runtime.py) | Evaluates captured modules with deterministic OPA capabilities; validates diagnostic ownership and records completed and blocked entrypoints separately from semantic findings. |
| [corpus/facet_files.py](corpus/facet_files.py) | Supplied graph facts; checks ownership, identity and kind scopes, and one Facet with all its Aspects per file. |
| [corpus/source_facts.py](corpus/source_facts.py) | Source-fact envelopes, selected-input bindings, heading ancestry, and source spans. |
| [corpus/source_checks.py](corpus/source_checks.py) | Checks supplied source facts before asking [Corpus Preparation](../corpus_preparation/declarations.py) to inventory and resolve declarations across documents. |
| [corpus/authoring.py](corpus/authoring.py) | Composes committed source loading, Markdown normalization, and authoring checks into source facts and a validation result with partial coverage. |

## Requirements And Development

[design.md](design.md) contains additional validator requirements and the review
diagram. [AGENTS.md](AGENTS.md) routes test selection. The
[operating guide index](../../../docs/README.md) provides authoring and integrity
procedures for external corpora.
