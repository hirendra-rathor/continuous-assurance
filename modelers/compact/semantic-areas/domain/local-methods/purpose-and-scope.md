# Purpose and Scope

Use this method to answer: What activity does the system support, for whom,
and within what scope?

## Information Needed

- **Boundaries, responsibilities, and results.**
  Completed Architecture accounts of the system boundary and participant
  responsibilities, together with State and Subsystem accounts of offered work,
  exchanges, and state that help identify useful results and their consumers.
- **Entry points and use of the result.**
  Where work enters the selected system, which result becomes available, and how
  a consumer uses it.
- **Source support for usefulness and scope.**
  Connections among commands, event handlers, library calls, workers, and output
  operations that support the proposed usefulness and boundary. A system name or
  documentation about it cannot supply a missing source basis.

## Criteria for Identifying and Recording the Subject

- **Recognizing a domain purpose.**
  A domain purpose has a recurring need, an affected or benefiting role, and
  a useful outcome.

- **The system and the need it serves.**
  In `purpose`, introduce the system by name and its recognizable software
  category when inspected behavior supports that description. Explain who
  encounters the need, what they supply, and what the system enables them
  to do. Identify a different beneficiary when the evidence supports one.

- **Domain scope and exclusions.**
  In `scope-and-exclusions`, name the activity or system directly and
  describe the subjects and situations it covers in the system's vocabulary.
  A repository, executable, or deployment boundary alone cannot establish
  that domain boundary.

- **When to separate purposes or name an exclusion.**
  Several entry points may serve one purpose. Different outcomes or
  beneficiaries warrant separate purposes when they change what belongs inside
  the account. The same test applies to an administrative operation. An
  exclusion belongs in the account when it prevents confusion with an adjacent
  responsibility.

- **Entry-point tracing and missing evidence.**
  Following or comparing entry points is warranted only to support usefulness
  and boundary, settle an ambiguity, or establish a required connection. If only
  an internal mechanism is visible, retain its source reference and the unresolved
  purpose in the construction record under the [shared source-basis rules](../../discovery-and-review.md#source-basis-and-unfinished-knowledge).
  A beneficiary needs evidence.

- **How an intention refines a purpose.**
  Purpose and context owns `is-refined-by-intention` to the modeled intention's
  Intended outcome. The claim states which desired effect refines the organizing
  purpose and scope, with evidence and limits. The intention retains its own
  meaning.

- **When the purpose inquiry can close.**
  The inquiry can close when the purpose is recognizable and required
  connections are supported. Surveying alternative uses or environments solely
  to broaden the account exceeds that scope.

## Subject Naming

1. **What the system is for.** Name the activity or useful outcome that explains
   why the system exists, such as “Account activity inspection for auditors.” A
   product label or a list of implementation steps leaves that purpose implicit.

2. **When to qualify the title.** Include the beneficiary or domain boundary
   when it distinguishes this purpose from another.
