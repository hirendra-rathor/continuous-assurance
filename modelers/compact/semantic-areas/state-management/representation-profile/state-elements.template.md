<!--
One state subject independently useful for understanding subsystem responsibilities or interfaces. Several representations may describe it; its coarse shape does not enumerate occurrence keys or every field.
-->
# {{subject_title}}

<!--
The state meaning and purpose identify the information, resource, or condition used by the system. Scope distinguishes subjects or connections when needed.

Required: true
-->
## state-definition

<!--
Explain the information, resource, or condition and the purpose it serves for the modeled responsibilities or interfaces.

Type: string
Required: true
Minimum: 1
-->
### state-description

{{state_description_account}}

<!--
The inspected representations and operations locate how this state appears and is used in source without claiming a complete lifecycle or enforcement account.

Required: true
-->
## state-implementation

<!--
Describe each logical structure and immediately map it to the principal type, collection, file, table or other representation the source establishes.

Type: string
Required: true
Minimum: 1
-->
### structure-and-representation

{{structure_and_representation_account}}

<!--
Name the operations responsible for creating, changing, deriving, or reading the state and briefly state their role. Do not narrate every accessor or mutation path; complete the required maintenance and use relationships.

Type: string
Required: true
Minimum: 1
-->
### state-operations

{{state_operations_account}}
