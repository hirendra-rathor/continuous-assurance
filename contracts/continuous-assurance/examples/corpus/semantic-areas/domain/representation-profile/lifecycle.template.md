<!--
Describe the lifecycle identified by this title.
-->
# Work retry lifecycle

<!--
One distinguishable condition in the lifecycle.

Required: true
-->
## State

<!--
Name of the condition the State represents.

Type: string
Required: true
Minimum: 1
-->
### Label

Waiting

<!--
Whether this State completes the lifecycle.

Type: boolean
Required: true
-->
### Terminal

false

<!--
One permitted change enabled by an event.

Required: false
-->
## Transition

<!--
Starting State in the same Lifecycle; it must be nonterminal.

Type: reference
Required: true
Target: domain:lifecycle:state
-->
### From

[Waiting](#state)

<!--
Resulting State in the same Lifecycle.

Type: reference
Required: true
Target: domain:lifecycle:state
-->
### To

[Waiting](#state)

<!--
Event enabling the change.

Type: string
Required: true
Minimum: 1
-->
### Trigger

A retry request keeps the work waiting for another processing attempt.
