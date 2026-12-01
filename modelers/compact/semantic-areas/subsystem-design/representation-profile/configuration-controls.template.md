<!--
One meaningful setting or coupled group with a coherent interpretation and use. File boundaries and every constant do not create controls.
-->
# {{subject_title}}

<!--
The control identifies a setting, the behavior it changes, and its consumers without requiring default, precedence, conversion, or validation analysis.

Required: true
-->
## configuration-description

<!--
State the setting’s meaning and the behavior it selects or qualifies. Do not require a default, range, or effective-value calculation.

Type: string
Required: true
Minimum: 1
-->
### configuration

{{configuration_account}}

<!--
Identify where the setting enters the implementation and the components or capabilities using it. Follow binding far enough to establish those connections; describe precedence, conversion, or guards only when a retained claim depends on them.

Type: string
Required: true
Minimum: 1
-->
### usage-and-effect

{{usage_and_effect_account}}
