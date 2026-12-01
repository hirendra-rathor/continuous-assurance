<!--
Name the component that performs one independently useful local job. Several source units can realize that responsibility.
-->
# {{subject_title}}

<!--
The component has a bounded local role and examined implementation locations; its architectural owner remains a separate identity.

Required: true
-->
## role-and-implementation

<!--
Select who supplies the implementation of this component's responsibility.

Type: string
Required: true
Values: subsystem-design:component-role
Minimum: 1
-->
### role-kind

{{choose a value}}

<!--
Explain when the component is needed, what it does, and the result another participant or operation can use. Combine these points in a short account.

Type: string
Required: true
Minimum: 1
-->
### role

{{role_account}}

<!--
Name the principal source symbols and the part each plays. For an external dependency, identify the call, binding, or override that establishes the consumed contribution.

Type: string
Required: true
Minimum: 1
-->
### implementation-mapping

{{implementation_mapping_account}}
