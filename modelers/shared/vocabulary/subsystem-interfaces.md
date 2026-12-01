# Subsystem Interfaces Glossary

Describe interface form, carrier, encoding, and exchange meaning independently.
One boundary can offer GraphQL over HTTP with JSON payloads and request–response
interactions. Each description needs support at that boundary.

Apply [Vocabulary Use](main.md) when discovering, describing, or reviewing
these subjects. The entries supply open descriptive vocabulary; the selected
Semantic Model and Representation Profile govern the retained account.

## Interface Forms

| Term | Meaning and recognition |
| --- | --- |
| Callable API | Exposes operations through a language-level calling contract. Process and network boundaries are separate facts. |
| Extension or callback interface | Lets a host invoke consumer-supplied behavior under an extension contract. Calling direction and capability-provision roles need not coincide. |
| Command-line interface | Accepts commands/options through process invocation and exposes exit and output behavior. A shell is not required. |
| Resource-oriented HTTP API / REST-style API | Organizes access around resources and HTTP operation semantics. The bounded label does not assert full REST constraint compliance. |
| GraphQL interface | Offers operations against a GraphQL schema and execution contract. HTTP, WebSocket, and SSE describe other aspects of its delivery. |

## Transports And Carriers

| Term | Meaning and recognition |
| --- | --- |
| HTTP | Carries interactions using HTTP methods, status, headers, and bodies. HTTP use alone does not establish a REST-style API. |
| WebSocket | Carries messages through an established WebSocket connection. Direction, message meaning, and application-level delivery guarantees remain separate. |
| Server-sent events (SSE) | Carries a server-to-client event stream over HTTP. It differs from the bidirectional message channel offered by WebSocket. |
| Standard streams | Uses a process's standard input, output, or error channels to carry data or diagnostics. Framing and encoding still need description. |
| In-process message channel | Transfers messages between cooperating execution units through a local channel. It does not imply a distributed broker. |

## Exchange Forms

| Term | Meaning and recognition |
| --- | --- |
| Request–response | Relates a request to a response without requiring synchronous execution. A response may report rejection or partial progress; it need not establish completion of the surrounding activity. |
| Command | Requests an action or change to a subject. A source type named `Command` may also carry a query; intended effect determines the classification. |
| Query | Requests information without requesting a change to the subject being queried. Incidental logging, caching, or other effects remain possible. |
| Notification | Reports an occurrence or changed condition without requiring a new request for each notice. Receipt does not establish recipient action. |
| Result stream | Delivers successive results under an iteration or stream contract. It can be local and synchronous; transport and completion rules are independent. |

Name an encoding, such as JSON, alongside the form and carrier when it helps
explain interpretation. Encoding names are extensible; they do not replace
the interface or exchange description.
