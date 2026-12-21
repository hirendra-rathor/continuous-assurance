# Committed source membership

These checks apply to lifecycle admission, validation and completion.

## Shared Git checks and current consumers

1. **Whole worktree.** The model and private CA state MUST remain outside the
   worktree. The lifecycle verifier MUST inspect status, checkout fidelity and
   HEAD without fetching, locking the index or reading blobs. It disables
   filesystem monitors and untracked caches and MUST reject hidden index flags,
   line-ending changes, filters, identifier expansion and encoding conversion.
2. **Observation order.** The verifier MUST check HEAD after status so a
   concurrent commit cannot conceal an earlier change. Inputs must remain stable
   because these checks cannot detect a change undone between observations.
3. **Independent locator checks.** Record validation MUST check every handoff
   entry point and Source Reference against the regular files in the selected
   commit. Each operation reuses one file set, excluding symlinks and gitlinks.
   A supplied inventory cannot authorize ignored untracked files.
4. **Evidence discovery.** After admission, the shared inventory MUST establish
   index membership in one batched query. It skips dot-prefixed directories
   before descent but retains regular dotfiles. Whole-worktree checks still
   include hidden directories.

## Verification

Tests MUST cover [admission, completion and batched membership](../../../apps/agent-tools/tests/test_model_lifecycle.py),
[ignored locators in supplied inventories](../../../apps/agent-tools/tests/test_lifecycle_records.py)
and the installed lifecycle path.
