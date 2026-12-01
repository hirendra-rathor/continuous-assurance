<!--
One system-specific participant in one role. Use the title to distinguish participants with different contributions or authority.
-->
# {{subject_title}}

<!--
The participant has a supported stake in the modeled system and an identified contribution or expected outcome.

Required: true
-->
## role-and-contribution

<!--
Choose the role supported by this participant's responsibility relative to the modeled system.

Type: string
Required: true
Values: domain:participant-role
Minimum: 1
-->
### role-kind

{{choose a value}}

<!--
Describe this participant’s overall responsibility toward the modeled system. Place a narrower activity that illustrates the role in its contribution.

Type: string
Required: true
Minimum: 1
-->
### role

{{role_account}}

<!--
Describe what this participant supplies, uses, changes or expects the system to preserve. Name the system-specific objects or outcomes involved.

Type: string
Required: true
Minimum: 1
-->
### contribution

{{contribution_account}}
