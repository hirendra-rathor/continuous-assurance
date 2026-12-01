# Committed source membership

This component checks committed-file membership. Modeling workflows use
[model lifecycle checks](../model_lifecycle/design.md) for admission, validation
and completion. These consumers use the shared Git operations in
`repository_git.py`.

## Shared Git checks and current consumers

The shared mechanics read status, checkout fidelity, and HEAD without fetching,
locking the index, or reading source blobs. The model lifecycle verifier checks the
whole source worktree. The model and private CA state live outside it.
It disables filesystem-monitor and untracked-cache shortcuts for index/status
reads. Hidden index flags, differing committed and working-tree line endings,
and configured filters, identifier expansion, or encoding conversion prevent
verification of committed filesystem evidence. HEAD is checked after status so
a concurrent commit cannot conceal an earlier source change. Stable inputs are
still required; these checks cannot detect a change restored between observations.

`tracked.committed_files` returns regular files from one selected commit's tree,
excluding symlinks and gitlinks. Current record validation caches that set for
all handoff entry points and Source References in one operation. This prevents
a manually supplied inventory or locator from admitting ignored untracked files.
Shared inventory uses one batched index-membership query after committed-source
admission and prunes every dot-prefixed directory before filesystem descent,
including hidden directories unrelated to CA. Regular dotfiles remain
candidates. These inventory exclusions affect evidence eligibility only.
Whole-repository Git checks still account for hidden directories.

## Verification

[Lifecycle tests](../../../apps/agent-tools/tests/test_model_lifecycle.py) exercise
current admission, completion, ignored-file exclusion, and batched inventory
membership. [Record tests](../../../apps/agent-tools/tests/test_lifecycle_records.py)
verify committed locators even when an inventory is manually supplied. Installed
application tests qualify these helpers through the packaged lifecycle path.
