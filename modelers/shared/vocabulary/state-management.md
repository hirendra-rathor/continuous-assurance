# State Management Glossary

Distinguish state purpose, storage, and lifetime when those differences matter
to the selected account. One state subject can have several representations with
different roles, storage, and lifetimes.

Apply [Vocabulary Use](main.md) when discovering, describing, or reviewing
these subjects. The entries supply open descriptive vocabulary; the selected
Semantic Model and Representation Profile govern the retained account.

## State Roles

| Term | Meaning and recognition |
| --- | --- |
| Authoritative state | Supplies the governing value for a named subject and operation. Authority is scoped; it does not follow merely from durable storage. |
| Derived state | Is computed or selected from another identified state or source. Derivation and authority for a particular use are separate questions. |
| Cache | Retains information or computation results for reuse. Its refresh and invalidation conditions determine what a consumer can conclude about currency. |
| Index | Organizes references or records to support lookup by selected keys. An index can point into cached or authoritative data without inheriting either role. |
| Buffer | Holds data temporarily while it is accumulated, transferred, or consumed. Reuse to avoid recomputation is the distinct cache role. |
| Work queue | Retains pending work under selection, ordering, or retry rules. Enqueueing does not establish successful processing or durable retention. |
| Execution context | Holds the bindings and intermediate state needed for a bounded execution. It differs from a long-lived user session or authoritative domain record. |

## Storage And Lifetime Qualifiers

| Term | Meaning and recognition |
| --- | --- |
| Memory-resident | A representation is retained in a process's runtime memory. Shared access, ownership, and restart survival require separate evidence. |
| File-backed | A representation is retained in filesystem files or directories. Persistence and concurrency guarantees do not follow from that location alone. |
| Database-backed | A representation is retained through a database boundary. The database and the participant authorized to change its contents can differ. |
| Client-carried | The client retains and returns a representation needed for later interactions. Integrity, confidentiality, and expiry remain distinct properties. |
| Operation- or request-scoped | Lifetime follows one operation or request, including its cleanup boundary. Retries can create several such occurrences for one desired outcome. |
| Session-scoped | Lifetime follows a related sequence of interactions. It can span request contexts and need not equal a transport connection's lifetime. |
| Process-scoped | State is shared across operations within a process, until explicit reset or process termination. Static storage suggests this scope; reset and reuse rules still need inspection. |
| Persistent across invocations | Intended to remain available to later process invocations. The claim is narrower than surviving every crash or storage failure. |

Storage does not establish authority or survival guarantees. Explain refresh
and invalidation for a cache, lookup purpose for an index, and accumulation
or transfer purpose for a buffer where those distinctions matter.
