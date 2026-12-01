---
id:
workflow_reviewed:
highest_status: candidate
evidence: []
reviewed_by:
---

# Instruction Capture Title

## Purpose

Use this file to preserve the candidate instructions found during one workflow
review. A workflow review can produce multiple candidate instructions; keep
them together in one instruction-capture file so the human can review the full
feedback set in context.

The file-level `highest_status` is only an index summary. Each candidate
instruction below carries its own lifecycle status.

## Review Scope

- Workflow or workflow pair reviewed:
- Review output:
- Evidence:
- Human reviewer:

## Candidate Instructions

### Candidate 1: Instruction Title

- status: candidate
- canonical_owner:
- applies_to:
- excludes:
- evidence:
- improvement_evidence:
- stale_or_harmful_signal:
- promotion_authorization:
- authorization_source:
- target_when_applied:
- human-review question:

<!-- REPRESENTATION-GUIDANCE CANDIDATES ONLY: retain these fields. -->

- representation_kinds:
- serialization_formats:
- exception_boundary:
- existing_guidance_insufficiency:

State the instruction in one or two direct paragraphs.

Rationale: explain the observed failure mode, human correction, or repeated
review finding that the instruction prevents.

Application: name the workflows, artifact classes, or review situations that
should consume this instruction.

For an `accepted` or `applied` candidate, `promotion_authorization` records
the explicit human or task decision, and `authorization_source` identifies its
exact task, comment, review, or other durable locator. File-level
`reviewed_by` metadata does not substitute for candidate-local authorization.
