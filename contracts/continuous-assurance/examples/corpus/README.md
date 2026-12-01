# Worked Corpus Example

This fictional queue system shows how Perspectives, Facet content, and evidence
fit together, and how dependency declarations can pass local shape checks while
failing corpus validation. Its evidence illustrates the format and establishes
no real-world assurance.

The [context](corpus-context.yaml) declares the Modeled System and Perspectives.
[Source declarations](source.yaml) bind its Repository, and the
[evidence catalogue](source-references.yaml) supplies the fictional source.
Combine these members with the populated Facets under `model/` using the
[example layout and preparation instructions](semantic-areas/README.md#example-layout).
The Architecture decision governs the queue subsystem's responsibility
allocation, while the Domain lifecycle describes waiting work
and retry transitions.

The [example package](modeler.yaml) binds these bounded Semantic Areas as Compact
revision 1 for compiler qualification. It is separate from the shipped modeling
method. Supply this directory as `--modeler-root` when compiling the example.

Both Perspectives use version `0.2.1`, copied from their governing Semantic
Area releases. Architecture names Domain as a dependency; the
selected corpus supplies that member.

## Accepted And Rejected Contexts

Use each file below as `corpus-context.yaml` with the same Facet files. The
rejected examples isolate an incorrect governing version or a missing dependency.

| Context | Scenario | Expected result |
| --- | --- | --- |
| [Accepted context](corpus-context.yaml) | Architecture requires the selected Domain Perspective. | Complete validation passes. |
| [Mismatched area version](rejected/mismatched-area-version.yaml) | Architecture declares version `0.9.0`, while its supplied area release is `0.2.1`. | Validation rejects the context with `corpus.context-invalid`; select and declare the intended governing area release. |
| [Unknown dependency target](rejected/unknown-dependency-target.yaml) | Architecture names `queue-system:missing`, but this corpus declares no Perspective with that identity. | Validation rejects the dependency with `corpus.reference-unresolved`. Declare and select the intended Perspective or correct the target identity. |

The integration test loads these files with the populated Facet files into
disposable Git repositories and checks them through the real compiler and Rego
policies:

```sh
uv run --locked pytest tests/integration/corpus_cli/test_corpus_examples.py
```

Run that command from the tooling repository after its documented development
setup. It validates the examples without changing a personal Assurance Corpus.
