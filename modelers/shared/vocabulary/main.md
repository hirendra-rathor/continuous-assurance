# Vocabulary Use

Available modeler workflows use these glossaries to make supported roles and
structures recognizable across systems. The shared meanings help readers compare
accounts while each modeler retains its own investigation scope and Semantic
Area contracts. Load the glossary for the perspective being examined through
its local methods, and reuse guidance already available in the agent's context.

| Perspective | Vocabulary |
| --- | --- |
| Domain | [Concept forms and participant roles](domain.md) |
| Architecture | [Participant responsibilities](architecture.md) |
| Subsystem Design | [Component contributions](subsystem-design.md) |
| Subsystem Interfaces | [Interface forms, carriers, and exchanges](subsystem-interfaces.md) |
| State Management | [State roles, storage, and lifetimes](state-management.md) |
| Verification | [Test scopes, methods, oracles, and substitutes](verification.md) |

## Discover And Describe

Use a shared term when inspected behavior satisfies its meaning and the term
helps explain the subject. Combine the term with the system-specific name and
concrete job: “The storage adapter translates object operations into provider
requests.” Let the described behavior explain why the term fits; add a definition
only when unfamiliar usage would otherwise be unclear. A class name, package
name, or familiar diagram shape alone does not establish the role. Support the
description with the evidence required by the selected area, and qualify an
uncertain interpretation in its existing qualification fields.

Several roles may apply to one subject. Keep independent dimensions explicit:
interface form differs from transport and encoding; state role differs from
storage and lifetime; test scope differs from checking method, oracle, and use
of substitutes. Use only the descriptions supported by the examined scope.
Neither a vocabulary entry nor a combination of entries requires another Facet
or a more detailed decomposition.

Use the existing descriptive fields and explanations. Glossary entries are not
new Facet kinds, Aspect kinds, controlled field values, or registered predicates.
The selected Semantic Model, profile, and local methods retain their ownership
and coverage rules. A term may help describe a subject in another perspective
when its meaning fits; its placement in a glossary does not transfer that
subject's claim ownership.

The vocabulary is open. Use a familiar domain term when the evidence supports
its meaning, including when the glossary has no entry for it. A broader
glossary term can still explain how the subject participates. When neither
a familiar name nor a glossary entry fits, describe what the subject
represents or does in this system. Explain an unfamiliar local term where
you introduce it. Preserve a source alias when it helps the reader recognize
the same subject. Additions to the shared glossary require a recurring
distinction across systems and a separately authorized vocabulary revision.

## Name The Subject

Choose the name a practitioner would recognize for the subject the evidence
establishes. When both a domain name and a broader classification fit, prefer
the one that identifies this particular subject. The Facet kind's local
method determines whether the title names a role, concept, activity, state,
or proposition. Check the title against the full scope of the account. If a
candidate excludes a supported participant or use, adopting it would change
the modeled subject.

Titles appear in diagrams and navigation as well as in full accounts. Read the
title as it appears there. For each modifier, identify the distinction a
reader would lose if it were removed. Keep qualifiers that distinguish the
subject from its neighbors or preserve its supported scope. Use the shorter
practitioner name when it identifies the same subject just as clearly.

Check what the nouns, verbs, and modifiers in a title imply. A name that
suggests persistence, authority, isolation, or successful checking needs
evidence for that property or outcome. Leave supporting mechanisms and
qualifications in the account unless they distinguish the subject itself.

Use consistent terminology in the title, account, and visible reference labels.
A shortened reference may omit words when the intended subject and distinction
remain clear. For a new subject, choose a concise filename from the same meaning.
A title-only revision keeps the existing filename and address. Change an address
only when the Human or governing workflow authorizes that migration, then update
its consumers under the corpus contract. Matching names alone never establish
that two subjects are the same.

## Keep The Account Concise

Let the selected modeler and area contracts determine the depth of the account.
For navigation, retain the subject's recognizable meaning, responsibility or
purpose, and the distinctions needed to understand its relationships. A role
label alone may leave that meaning unclear, but using a vocabulary term does not
require a fuller behavioral account. Investigate and describe guards, bounds,
transformations, or occurrence mechanics only when the selected questions or
retained claims need them. For example, a claim about a retry failure outcome
may need the retry limit; identifying a retrying component does not require that
claim. Required relationship examination and source support still apply.

State each qualification's specific applicability or support limit and its
consequence. Avoid repeating the glossary's general exclusions in every Facet.
Narrow a claim when that removes a misleading implication, while keeping
required fields, explicit gaps, and material uncertainty. Where the profile
permits references, link to an owning explanation instead of repeating its
detail; each consuming claim still retains the qualifications and evidence it
requires.

## Reconcile And Review

Read each title beside its Facet kind and account, then compare related titles
and reference labels. Check that the wording identifies the modeled subject,
fits the kind, and remains clear at diagram scale. Flag any part of a title
that implies an unsupported property or outcome. Check that participant
titles name the responsible role and reference labels distinguish the
intended subject from its neighbors. During authorized model revision, correct
them using the local naming guidance; during review-only work, report them for
the author to resolve. A title change does not by itself justify changing the
subject's meaning or combining it with another subject.

Check the meaning of applied terms against the supported behavior and their
recognition boundaries. During authorized model revision, correct or qualify an
unsupported classification, a conflicting use of the same term, or an omitted
distinction that changes what a reader can conclude. During review-only work,
report the finding for the author to resolve. A glossary definition supplies
terminology, not evidence that the modeled system has the described behavior.

Check concise wording against its source support and any account being revised.
Flag a lost detail when it changes identity, applicability, behavior, or outcome;
remove definitions or caveats that add no subject-specific information during
authorized revision.
Neither additional labels nor fewer words demonstrate a better account.

Accept reasonable differences in grouping, detail, and system-specific naming
when the accounts remain consistent about responsibilities, interfaces, state,
and outcomes. Review materially contradictory claims rather than requiring
identical decompositions. Do not require every subject to receive a label or
every glossary entry to appear in a model. Vocabulary coverage and entry counts
are not completion criteria.
