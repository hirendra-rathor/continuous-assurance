# Operational Safety And Integrations Preferences

Apply this category only when selected by
[Engineering Preference Routing](preference-routing.md). The router owns its
scope, precedence, and exclusions.

## Automation Control And Recovery

Use this section when designing an automation protocol or system. It governs the
behavior, state, and recovery mechanisms the design should provide; it is not an
instruction to operate the resulting automation.

### Design Retry By Cost And Safety

Define retry policy by operation or operation class rather than applying one
count to an entire run. Require reconciliation of actual external state before
a retry, allow automatic retry only for safe or idempotent work, and be more
conservative with expensive assistant executions than with cheap transport
operations.

### Design An Explicit Human Recovery Path

Represent a state that cannot proceed without human judgment or authority as an
explicit recovery action rather than a terminal outcome or an unbounded
automatic loop. Distinguish that state from ordinary waiting on a dependency
that can still complete on its own.

### Define Preservation Semantics For Failure And Abandonment

Define failure, supersession, and abandonment semantics that retain authored
work, decisions, logs, and external evidence unless deletion is separately
authorized and proven safe. Prefer cancellation or archival with a disposition
over erasing history needed for recovery or audit.

### Schedule Non-Urgent Maintenance

For maintenance with no event-time deadline, prefer a simple scheduled
reconciliation or cleanup mechanism over an event-driven design that adds state
and failure paths without changing the outcome. A destructive cleanup path must
still require current evidence that the exact target is safe to remove.

## Integration Identity And Authority

Use this section when designing identity and authority for an automation
protocol or system that will mutate external services. It governs the
credentials and integration surfaces the design should require.

### Specify Explicit Machine Identities

Specify narrowly scoped automation identities rather than personal credentials
for recurring or unattended service mutations. Make attribution across service
and commit surfaces an explicit part of the design rather than an accidental
consequence of a shared login.

### Choose Identity-Aware Integration Surfaces

Choose an application or connector interface when it gives the automation
identity clearer authority, attribution, and durable object links than a local
CLI session. A design with a separate automation identity should not depend on a
personal command-line credential as its fallback integration surface.
