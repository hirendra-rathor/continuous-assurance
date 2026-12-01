# Domain Glossary

Use these terms to describe domain concepts and participants by their meaning
and contribution. The system's own names remain primary; an implementation type
is evidence to interpret, not a domain definition.

Apply [Vocabulary Use](main.md) when discovering, describing, or reviewing
these subjects. The entries supply open descriptive vocabulary; the selected
Semantic Model and Representation Profile govern the retained account.

## Concept Forms

| Term | Meaning and recognition |
| --- | --- |
| Specification | Describes desired characteristics or constraints of a subject. A specification is distinct from the observed state of its realization. |
| Managed resource | An identifiable subject whose availability, allocation, or lifecycle the system manages. A temporary implementation variable is insufficient. |
| Artifact | A meaningful work product that can be consumed, retained, or exchanged independently of the activity that produced it. File storage is optional. |
| Structured value or record | Information whose fields and interpretation matter as a unit. This label does not imply independent identity or a managed lifecycle. |
| Collection | A domain-relevant group of subjects with meaningful membership or selection. A container class alone does not establish a domain collection. |
| Dependency | A requirement on another subject or contribution under stated conditions. The kind of dependency remains explicit; a source import is not automatically a runtime dependency. |
| Request | An expression asking another participant for work or information. Submission, acceptance, and completion are separate events. |
| Session | Related interactions sharing a context over a bounded lifetime. Its lifetime can span several requests and need not match a process. Ending the session does not necessarily complete the surrounding work. |

## Participant Roles

| Term | Meaning and recognition |
| --- | --- |
| Requester | Initiates a request for work or information. Initiation alone supplies neither authority nor ownership of the requested work. |
| Capability provider | Offers a useful contribution under a contract. The provider can delegate mechanisms while retaining its offered responsibility. |
| Capability consumer | Uses a provider's contribution to accomplish its own work. Consumption does not merge the participants' responsibilities. |
| Extension provider | Supplies optional behavior through a supported extension boundary. The participant is identified by its contribution, not by requiring a particular plugin class. |
| Observer | Obtains or receives information about another subject without thereby controlling it. Observation can lag the subject's authoritative state. |

Participant roles are relative to a named contribution. One participant can
provide a capability while consuming another. Use a general concept form only
when it adds meaning beside the system-specific concept name.
