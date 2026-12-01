# Artifact Lifecycle and Review Protocol

Use this governance foundation together with
`guidance/foundations/core/repository-invariants.md`.

## Purpose And Scope

This protocol tells a human operator and status-aware agents how to change the
lifecycle and review metadata of a repository-managed artifact. It covers
status transitions, review outcomes, actor authority, and the Git branch model
used for revisions. It does not prescribe workflow inputs, outputs, handoffs,
validation steps, source selection, or review-result storage.

The protocol applies only where an artifact or workflow explicitly adopts it by
naming this exact foundation in its governing reading or contract. Merely
loading the instruction selector or another foundation does not adopt the
protocol. Adopting it across existing repository artifacts remains separate
migration work.

## Four Independent Axes

The table defines the shared controlled values. An adopting artifact's contract
owns their machine-readable representation.

| Subject | Axis | Values | Meaning |
| --- | --- | --- | --- |
| Artifact | Lifecycle status | `proposed`, `active`, `deprecated` | Position in the artifact's useful life |
| Artifact | Review status | `pending-review`, `accepted`, `rejected` | Human disposition of the current revision |
| Review | Gate status | `pass`, `fail`, `undetermined` | Reviewer's determination |
| Review | Recommendation | `accept`, `revise`, `split`, `defer`, `reject` | Reviewer's proposed next action |

Workflow-run outcomes such as `completed`, `blocked`, and `failed` classify a
run, not an artifact or review, and remain separate.

If gate status is `pass`, recommendation MUST be `accept`. If recommendation is
`accept`, gate status MUST be `pass`. Together, these rules mean neither
`pass` nor `accept` is valid without the other. A consumer may use a subset of
the four non-`accept` recommendations without changing their meanings.

A recommendation is advisory. It does not itself change the artifact review
status. In particular, `revise`, `split`, and `defer` normally leave the
artifact `pending-review`; `reject` changes it to `rejected` only when the human
operator makes that disposition.

## Status Transitions

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Active: Human activates accepted revision
    Proposed --> Deprecated: Human retires unactivated artifact
    Active --> Proposed: Revision branch changes current artifact
    Active --> Deprecated: Human retires current artifact
    Deprecated --> Proposed: Human authorizes a revival candidate
```

```mermaid
stateDiagram-v2
    [*] --> PendingReview
    PendingReview --> Accepted: Human accepts current revision
    PendingReview --> Rejected: Human rejects current revision
    Accepted --> PendingReview: Material revision
    Rejected --> PendingReview: Material revision or reconsideration
```

Lifecycle and review status are independent, but the normal candidate state is
`proposed` plus `pending-review`, and the normal current state is `active` plus
`accepted`. Deprecation does not erase the last human review disposition.

## Normal Revision On A Branch

`main` is the repository's deployed/current authority. Revision work occurs on
a Git branch, so the current `active` and `accepted` content remains unchanged
on `main` while its replacement is reviewed.

```mermaid
flowchart LR
    M["main: active + accepted"] --> B["branch: proposed + pending-review"]
    B --> R["review gate + recommendation"]
    R --> H{"human decision"}
    H -->|accept| A["branch: active + accepted"]
    A --> V["human verifies final branch state"]
    V --> G["merge to main"]
    H -->|continue work| B
    H -->|reject| X["branch rejected or abandoned"]
```

For a revision of the same artifact and identity:

1. The authoring agent changes the branch copy to `proposed` and
   `pending-review` when it materially revises the accepted content.
2. The reviewer records a gate status and recommendation without changing the
   artifact's lifecycle or review status.
3. The human operator decides whether to accept, reject, or continue the work.
4. On acceptance, the human authorizes the candidate's change to `active` and
   `accepted`. An agent may apply that exact status edit only on the explicit
   human instruction; the agent does not make the acceptance decision. The
   human verifies that only the authorized lifecycle and review-status fields
   changed after the accepted review, verifies the final branch state, and
   merges it.
5. The prior content remains available through Git history; it is not a second
   live artifact and does not receive a separate `deprecated` value.

Any material content change after a review outcome or human acceptance resets
the artifact to `pending-review` and requires another review. The human updates
the branch with current `main` before final acceptance; an integration change
that alters the governed content or its meaning also requires another review.
A human-authorized status-only promotion of the reviewed candidate after
acceptance does not reset it. Any simultaneous meaning-changing edit is a
material content change and does reset it.

An `active` and `accepted` candidate on a branch is merge-ready, not yet
deployed. A rejected or abandoned branch does not change the statuses on
`main`. No content digest, review-binding field, or rebinding operation is part
of this protocol; Git history and final human review of the branch provide the
revision boundary.

## Optional Parallel Successor Revision And Cutover

When both revisions must remain independently addressable, create a successor
with a distinct identity instead of revising the same artifact in place. The
predecessor remains `active` and `accepted` on `main` while the successor moves
through `proposed` and `pending-review` on a branch. At cutover, the human
activates and accepts the successor and deprecates the predecessor in the same
reviewed merge. If the predecessor still serves a distinct route, the change is
not a replacement and both may remain active. This pattern is optional;
ordinary revisions use the simpler in-place branch model above.

## Mutation Authority

| Actor | May change | Must not infer |
| --- | --- | --- |
| Authoring agent | Set a materially revised candidate to `proposed` and `pending-review`; apply an explicit human status instruction | Its own work is `accepted`, `rejected`, `active`, or `deprecated` |
| Reviewer agent | Record review gate status and recommendation | Artifact lifecycle or human review disposition |
| Human operator | Decide artifact review disposition; authorize activation, deprecation, or revival; approve the final merge | That a reviewer recommendation changed artifact status automatically |

Status-aware authoring and reviewing workflows should reference this contract
directly. The human operator owns protocol interpretation, every disposition
decision, and final promotion until a later change deliberately assigns that
authority elsewhere. An agent may perform a mechanical metadata edit when the
human gives the exact instruction allowed by the mutation table; that execution
does not transfer decision authority to the agent.
