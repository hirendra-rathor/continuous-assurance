# Design Method And Modeling Preferences

Apply this category only when selected by
[Engineering Preference Routing](preference-routing.md). The router owns its
scope, precedence, and exclusions.

## Design Development

### Settle Boundary-Spanning Behavior Before Implementation

When a change coordinates independently owned actors, services, or authority
boundaries, resolve the cross-boundary behavior before allocating components or
choosing implementation technology. Settle the authority, recording,
consumption, sequencing, and exceptional outcomes that constrain implementation
so implementation tasks do not freeze accidental behavior.

### Move From The Happy Path To Deviations

For a new lifecycle or coordination flow, establish the ordinary end-to-end path
first, then add the failure, recovery, abandonment, and concurrency paths that
its operating context can produce. This progression keeps early discussion
coherent without treating the happy path as a complete design.

### Iterate At Distinct Decision Levels

For an ambiguous or multi-stage engineering problem, treat problem framing and
scope, approach, architecture, and execution planning as related but separately
revisable decision levels. Return review to the earliest level whose decision is
actually unsettled rather than reopening earlier settled choices or preserving
later choices built on a changed premise.

### Separate Current Practice From The Target Design

When an automation design depends on understanding an existing manual process,
keep the current-state reference distinct from the target design, using separate
artifacts when both must remain durable. The reference should describe what
happens today without proposed machinery; the target design owns future state,
failure handling, and open implementation decisions.
