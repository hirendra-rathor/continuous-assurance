# Lifecycle receipt and admission boundary

This component implements the captured binding and receipt requirements in the
[lifecycle contract](../../../contracts/continuous-assurance/model-lifecycle.md).
Agent Tools owns lifecycle mutations; runtime readers consume the same metadata
and receipt checks without authoring, repairing, or running policies.

`LifecycleWorkspace` uses the source and model paths from the shared resolver
and composes the metadata required by the lifecycle layout. Committed-source
observation checks the selected commit, available canonical remote identity, and
the existing source revision/storage guard with checkout-fidelity checks enabled.
The guard fails at the first unusable prerequisite: hidden index flags, converted
line endings, or configured content transformations cannot qualify committed
filesystem reads. Status and index reads disable filesystem-monitor hooks and
untracked-cache shortcuts. A selected source scope does not relax these
whole-repository checks.

Receipts reuse SourceCapture and its readers to bind bytes and symlink evidence.
Candidate capture includes the whole model subtree, apart from names ignored by
the selected Corpus Layout, so a partial checkpoint cannot hide an unmodeled file.
Record checks and reference collection apply the same exclusions before inspecting
files or descending into directories; editor and system metadata cannot alter
qualification or reserve source anchors.

A release-based receipt records the Corpus Layout, modeler revision, and area
releases. A wheel identifies the bundled resources. An external modeler, external tooling
root or editable runtime also supplies content evidence for mutable inputs, including the
selected layout and universal registry. The candidate and semantic records retain independent
digests. When the declared layout uses an aggregate resource digest, the reader checks it
against its governed resources and validator source. Capture identities are portable across
installation paths.
Unusable capture fails before a receipt can establish reuse.

Qualification first checks schemas and record association, recomputes current
receipts, and requires matching independent local provenance before checking
live source/storage admission. This order prevents malformed records from
authorizing work. Applicability checks observe source identity and storage before
comparing resources, so a resource-staleness warning cannot hide an unverifiable
source or a mismatched repository. Compilation remains necessary to prepare
reading views. A failed replacement leaves the existing runtime snapshot and
its retained evidence intact through the snapshot store.

The local validator writes private receipts under the CA home. For Git
worktrees it groups them by clone as specified in the [workspace contract](../../../contracts/continuous-assurance/model-workspace.md#clone-registry-and-private-state).
Each identifies the source worktree and model directory that the validator
checked and retains the digest used to verify the recorded result. Windows trusts
the operator's store without auditing ACL ownership and refuses reparse points
in its path. On POSIX the validation directory and its receipts must be
operator-owned and grant no permissions to other accounts. New directories use
mode `0700` and new receipts use `0600`. Protected ancestor ownership and permissions
prevent another account from replacing this state.
Neither the source nor selected model may contain the store. Keys bind the
source and model paths and directory identities. Case and Unicode variants
share a key only when entry metadata proves that they name the same
directory; bounded capture does not list unrelated ancestor directories to make
that comparison. Moving or copying a model still requires explicit local
verification. These host-specific records never enter portable model receipts.

Read-only lookups do not create the store. Unsafe ownership, modes, or symlinks
cannot supply authority; readers that admit author-reported claims preserve
readable content with the storage diagnostic and no qualification. An unusable
model-check cache causes fresh checks and a warning if their result cannot be
cached. Completion preflights private storage before changing model records and
publishes its required private receipts before completed state. A later storage
failure leaves the attempt incomplete and retryable. Producers use the existing
atomic publisher and protected-state checks. Separate receipts bind a reusable
model check, completed qualification,
and a newly established baseline. `verify-local` reruns actual checks against
stable imported records and writes only private receipts. It verifies a baseline
only when its source revision, complete phase coverage, and full record set match
the current capture, and includes retained maintenance records in fresh checks.
Ordinary validation
without lifecycle completion does not grant recorded qualification.
