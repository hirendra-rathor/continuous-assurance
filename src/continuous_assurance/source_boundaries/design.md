# Committed source membership

These checks apply to lifecycle admission, validation and completion.

## Shared Git checks and current consumers

1. **Whole worktree.** The model and private CA state MUST remain outside the
   worktree. The lifecycle verifier MUST inspect status, checkout fidelity and
   HEAD without fetching, locking the index or reading blobs. It MUST disable
   filesystem monitors and untracked caches for index and status reads. It
   MUST reject hidden index flags, line-ending changes, filters, identifier
   expansion and encoding conversion.
2. **Observation order.** The verifier MUST check HEAD after status so a
   concurrent commit cannot conceal an earlier change. Inputs must remain stable
   because these checks cannot detect a change undone between observations.
3. **Independent locator checks.** Lifecycle validation and local verification
   of imported records use the same record validator. For committed sources,
   it MUST check every handoff entry point and Source Reference against the
   regular files in the selected commit. It MUST reuse that set within each
   operation, excluding symlinks and gitlinks. A supplied inventory cannot
   authorize ignored untracked files.
4. **Evidence discovery.** After admission, the shared inventory MUST establish
   index membership in one batched query. It skips dot-prefixed directories
   before descent but retains regular dotfiles. Whole-worktree checks still
   include hidden directories.

## Verification

Tests MUST cover [admission, completion and batched membership](../../../apps/agent-tools/tests/test_model_lifecycle.py),
[ignored locators in supplied inventories](../../../apps/agent-tools/tests/test_lifecycle_records.py)
and the installed lifecycle path.
