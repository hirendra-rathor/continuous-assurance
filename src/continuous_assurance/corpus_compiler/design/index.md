# Corpus Compiler Design

The compiler constructs a graph from selected, captured corpus declarations and
governing definitions. Review the package boundaries and failure paths before
changing projection behavior; use the verification view to identify the
evidence that must change with it.

| Diagram | Review purpose | Governing source |
| --- | --- | --- |
| [Compilation](compilation.mmd) | Follow capture, decoding, registries, materialization, reference resolution, and the three result states. | [Projection and validation criteria](corpus-compilation-criteria.md), [exchange contract](../../../../contracts/continuous-assurance/corpus-interfaces.md) |
| [Verification](verification.mmd) | Check positive, rejection, determinism, and consumer evidence at the package boundary. | [Verification obligations](corpus-compilation-criteria.md#verification-obligations) |

[main.md](main.md) specifies the compiler's additional component requirements.
The [operating guide](../../../../docs/api/read-and-compile-system-models.md) shows Python calls
and result inspection. Full integrity evaluation and publication are separate
capabilities; these diagrams do not establish their implementation.
