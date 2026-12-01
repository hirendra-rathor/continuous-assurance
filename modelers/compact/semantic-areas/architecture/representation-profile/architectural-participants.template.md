<!--
One logical participant with a coherent responsibility boundary. Shared processes or similarly named directories do not determine identity.
-->
# {{subject_title}}

<!--
The participant’s responsibility, boundary, and examined source correspondence explain its contribution.

Required: true
-->
## role-and-scope

<!--
Describe the participant’s contribution in this setting. Identify an outside host that supplies execution even when it initiates the call.

Type: string
Required: true
Minimum: 1
-->
### role

{{role_account}}

<!--
Choose each supported classification once. The scope account identifies the context and interaction for each.

Type: strings
Required: true
Values: architecture:participant-classification
Minimum: 1
-->
### classifications

- {{choose a value}}

<!--
Explain the responsibility boundary in each supported setting. For an external consumer, identify the independent purpose that initiates the interaction.

Type: string
Required: true
Minimum: 1
-->
### scope

{{scope_account}}

<!--
Identify the principal source units that realize the responsibility and their contribution. Additional helpers need no narrative unless they distinguish the participant or a connection.

Type: string
Required: true
Minimum: 1
-->
### implementation-mapping

{{implementation_mapping_account}}
