<!--
One independently meaningful boundary contract or surface with coherent endpoint roles. A source file or transport alone does not define it.
-->
# {{subject_title}}

<!--
The interface boundary and endpoint roles establish who supplies and who uses the offered work or information, without asserting a complete protocol.

Required: true
-->
## interface-definition

<!--
Select the most specific supported form for the consumer-facing contract.

Type: string
Required: true
Values: subsystem-interfaces:interface-kind
Minimum: 1
-->
### interface-kind

{{choose a value}}

<!--
List each supported process locality once. When the source leaves placement open, omit this field.

Type: strings
Required: false
Values: subsystem-interfaces:process-locality
Minimum: 1
-->
### process-locality

- {{choose a value}}

<!--
Describe the independently meaningful crossing, its purpose, and the scope that makes it one interface.

Type: string
Required: true
Minimum: 1
-->
### purpose-and-boundary

{{purpose_and_boundary_account}}

<!--
Name the provider and consumer roles and their supported participant bindings. Identify unresolved bindings explicitly; roles remain local labels, not new participant identities.

Type: string
Required: true
Minimum: 1
-->
### providers-and-consumers

{{providers_and_consumers_account}}
