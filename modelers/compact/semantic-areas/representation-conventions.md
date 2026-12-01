# Representation Conventions

Profiles express the system’s design for Human review and Assistant explanation. Use
the selected Semantic Model and Facet template with the [Corpus Markdown
Convention](../../../contracts/continuous-assurance/corpus-markdown-convention.md)
and [Perspective authoring
guide](../../../contracts/continuous-assurance/authoring/perspective/main.md).
Preserve the selected Facet template's heading structure, field encodings and tables,
including when a script writes agent-authored content into several Facet files.

## Aspect Declarations

Write Aspect and field headings as lowercase names with hyphens between words,
including `evidence` and `relationships`. Keep subject titles and field prose in
their ordinary authored form. Design Explorer presents structural names in sentence
case without changing their identities or reference fragments.

Retain each required Aspect for a supported subject. Required fields explain enough
to recognize the subject, its purpose or responsibility, and its connections at the
scope established by its evidence. A brief sentence can complete a field; required
fields do not require a detailed behavioral account. Keep unfinished subjects
without source support in the construction record rather than unsupported Facets.

## Field Encoding

The [shared field profile](shared-fields.profile.md) supplies the declarations
and examples that each local template uses. Consult the selected area's manifest
for applicability. Use the [Corpus Markdown field encodings](../../../contracts/continuous-assurance/corpus-markdown-convention.md#aspect-content)
for both local and shared fields.

Where a template declares `Values`, choose from the named set in the area's
Semantic Model. Replace the field placeholder with the choice supported by
the subject's evidence. For a list, give each supported value its own item.

Keep a reference only when its target adds context beyond the registered
relationships. An empty References section (`None.`) records that the author
supplied no references. A claim of examined absence needs its own support.

The structural reader accepts empty Evidence so it can read reusable examples
and retain an unsupported Aspect as a reference target. The area's policy
reports `support-required` on that Aspect. References from other accounts can
still resolve while the author supplies the missing evidence.

## Relationship Table

After the last Aspect, add this section to the owning Facet for its supported
claims. Use the area's registered predicates and endpoint kinds. State the
connected proposition, its applicability, supported extent and limits in
Context. Write `None.` in Conditions and cite at least one supporting Source
Reference in Evidence. Record an unresolved correspondence in the subject
account or construction record. An empty table leaves examination status open.

```markdown
## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
```

Reuse the header and seven-column delimiter row exactly as shown.

## Accounts and Gaps

Every retained Aspect has substantive subject fields and source evidence. The model
context establishes source reconstruction; do not author knowledge-state or
entry-point fields, or repeat statements about unavailable Human input.

Keep a scope or condition beside the meaning or connection it qualifies. Do not
investigate variants, occurrence mechanics, or implementation details merely to
fill an account. Optional qualifications carry only additional
subject-specific uncertainty or missing correspondence. Omit that field when it adds
nothing. Verification has no qualifications field: a material condition on
classification or intended targeting belongs in `test-description` or `intended-focus`. Do not prepare a separate limits
account or investigation guide.

Apply the [source-basis
rules](discovery-and-review.md#source-basis-and-unfinished-knowledge) to unsupported
subjects and the [evidence rules](discovery-and-review.md#evidence) to retained
claims. Construction records distinguish unfinished examination from examined
absence; removing a content field does not complete unfinished work.

## Source Conformance

Apply the [shared structural
rules](../../../contracts/continuous-assurance/corpus-markdown-convention.md). Source
policies reject legacy declaration fences and select documents by their Perspective
directory. Graph policies aggregate independent content, support, reference, and
relationship faults. Checks using available endpoints continue on a partial graph;
inventory-dependent checks wait for usable prerequisites. Shared integrity validation
owns missing endpoints. Semantic review assesses meaning, evidence support, scope,
and usefulness for the Human’s review.

When validation reports the same formatting defect in several Facets, repair
every affected Facet and any reused snippet or script that produced the defect
before validating again.
