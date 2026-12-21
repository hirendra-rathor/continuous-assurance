# Committed source membership

Apply these checks to lifecycle admission, validation and completion.

## Shared Git checks and current consumers

1. **Verify the whole worktree.** Keep the model and private CA state
   outside it. Inspect status, checkout fidelity and HEAD without fetching,
   locking the index or reading blobs. Disable filesystem monitors and
   untracked caches. Reject hidden index flags, line-ending changes, filters,
   identifier expansion and encoding conversion.
2. **Check HEAD after status.** A concurrent commit could otherwise conceal
   an earlier change. Require stable inputs because these checks cannot
   detect a change undone between observations.
3. **Verify locators independently.** Check every handoff entry point and
   Source Reference against regular files in the selected commit, excluding
   symlinks and gitlinks. Reuse that set within one operation. A supplied
   inventory cannot authorize ignored untracked files.
4. **Limit evidence discovery.** After admission, batch index membership in
   one query. Skip dot-prefixed directories before descent but retain regular
   dotfiles. Whole-worktree checks still include hidden directories.

## Verification

Check [admission, completion and batched membership](../../../apps/agent-tools/tests/test_model_lifecycle.py),
[ignored locators in supplied inventories](../../../apps/agent-tools/tests/test_lifecycle_records.py)
and the installed lifecycle path.
