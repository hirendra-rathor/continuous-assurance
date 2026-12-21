# Lifecycle receipt and admission boundary

Agent Tools owns [lifecycle mutations](../../../contracts/continuous-assurance/model-lifecycle.md).
Runtime readers share receipt checks without writing, repairing or running policies.

1. **Source verification.** The lifecycle verifier MUST check the selected
   commit, available canonical remote and storage. It MUST fail fast on
   [checkout fidelity](../source_boundaries/design.md#shared-git-checks-and-current-consumers)
   across the whole repository, even for a selected source scope.
2. **Model coverage.** Receipts MUST bind bytes and symlink evidence for the
   entire model subtree, even at partial checkpoints. Layout exclusions apply
   before descent, record checks and reference collection so editor or system
   metadata cannot affect qualification or reserve anchors.
3. **Resource identity.** Receipts MUST identify the layout, modeler revision
   and area releases. The wheel identifies bundled resources. External modelers,
   external tooling and editable runtimes require content evidence for mutable
   inputs, including the selected layout and universal registry. The reader MUST
   verify aggregate digests against governed resources and validator source when
   required by layout. Candidate and semantic-record digests remain independent
   and portable across installations. Unusable captures preclude reuse.
4. **Admission order.** The verifier MUST check schemas and record association,
   recompute receipts and require matching independent local provenance. It MUST
   check live source identity and storage before comparing resources so
   staleness cannot mask a source mismatch. Readers still require compilation.
   Rejected replacements are subject to [snapshot preservation](../corpus_runtime/design/snapshot-replacement.md#retain-failure-evidence-without-replacing-active-evidence).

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
