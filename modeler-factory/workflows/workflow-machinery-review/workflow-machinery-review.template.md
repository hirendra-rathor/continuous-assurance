<!--
Use this template through `main.md` in this directory when a named consumer
requires a durable workflow-machinery review result. Retain the common scope
and handoff sections plus only the selected mode section. A `diagnose` result
contains no recommendations, a `recommend` result changes no target, and an
`implement` result records only human-accepted recommendations and their
authorized edits.
-->

# Workflow Machinery Review

## Scope

- Mode: `<diagnose | recommend | implement>`
- Review object and type:
- Exact target paths:
- Paired objective, result boundary, reviewer gate and recommendation, and
  separate human disposition, when applicable:
- Consumer and decision supported:
- Governing instruction order:
- Evidence or accepted-recommendation boundary:
- Write boundary:

## Diagnosis

<!-- DIAGNOSE MODE ONLY. Classify basis as direct evidence, inference, missing
evidence, or candidate reusable improvement. Do not recommend a disposition. -->

| Finding | Exact target | Basis and evidence | Problem and impact |
| --- | --- | --- | --- |
| `D-001` |  |  |  |

## Recommendations

<!-- RECOMMEND MODE ONLY. Preserve the accepted diagnosis finding identifiers.
Do not edit the target or treat a recommendation as human authorization. -->

Overall recommendation: `<accept | revise | split | defer | reject-or-retire>`

| Finding | Canonical owner | Affected consumers | Proposed change or disposition | Expected effect and residual risk | Human decision |
| --- | --- | --- | --- | --- | --- |
| `D-001` |  |  |  |  |  |

## Implementation

<!-- IMPLEMENT MODE ONLY. Every row must cite an exact human-accepted
recommendation. Record partial or blocked work rather than broadening it. -->

| Recommendation | Changed path or region | Implemented result | Validation |
| --- | --- | --- | --- |
|  |  |  |  |

## Handoff

- Mode result:
- Validation performed, when applicable:
- Human decisions still required:
- Residual risks or deferred dependencies:
- Exact next human decision:
