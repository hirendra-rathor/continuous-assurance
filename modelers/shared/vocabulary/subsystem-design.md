# Subsystem Design Glossary

Use these terms to describe internal component contributions. The
[architectural roles](architecture.md) also apply to components when their
meanings fit. Neither a role nor a source function requires its own Facet.

Apply [Vocabulary Use](main.md) when discovering, describing, or reviewing
these subjects. The entries supply open descriptive vocabulary; the selected
Semantic Model and Representation Profile govern the retained account.

| Term | Meaning and recognition |
| --- | --- |
| Parser | Interprets input according to a grammar and produces a structured representation or a diagnostic. Syntax recognition alone does not establish domain validity. |
| Compiler | Translates a program or language representation into another representation for later execution or processing. The source language need not be a general-purpose language. |
| Interpreter | Executes a program representation by applying its operation semantics. Producing the representation is the compiler's distinct role. |
| Name resolver | Maps a name or reference to its target under lookup rules. Resolution alone does not grant permission to use the target. The word “resolver” alone does not identify this role. |
| Dependency solver | Selects a mutually compatible set of dependencies under constraints. This is broader than looking up a name or fetching package metadata. |
| Transformer | Produces a changed representation according to a transformation rule. A pipeline may compose several transformers with different obligations. |
| Formatter | Produces a representation for presentation according to format rules. Formatting does not necessarily preserve enough information for reconstruction. |
| Serializer / deserializer | Converts between values and an encoded representation with defined interpretation. Round-trip behavior and supported types require their own evidence. |
| Mapper | Establishes correspondence between source and target structures or values. Mapping can be one contribution of a broader adapter. |
| Parameter binder | Associates supplied values with the parameters expected by an operation or provider. Binding is distinct from executing the operation. |
| Validator | Checks a subject against identified constraints and reports or rejects violations. A validation label does not establish authorization, completion of the surrounding work, or complete coverage. |
| Factory | Constructs an instance with selected dependencies or configuration. Construction alone does not establish readiness for all operations. |
| Loader | Obtains an external representation and prepares it for use. Parsing, validation, and resolution are additional roles only where evidenced. |
| Resource manager | Acquires, retains, and releases resources within an owned lifetime, including applicable failure paths. A reference to a resource does not establish ownership. |
| Middleware | Participates in an invocation chain around a downstream operation and may continue, modify, or terminate that invocation. The chain's continuation rules define its scope. |

Distinguish name lookup from dependency solving even when the source calls
both a resolver. Keep a component's concrete job visible beside its role.
For example, “the row mapper converts reader columns into result objects”
explains the contribution more fully than “mapper” alone.
