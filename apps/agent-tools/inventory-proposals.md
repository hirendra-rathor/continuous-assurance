# Draft a source inventory policy

When preparing the first policy for a bound source checkout, the inventory creator
can use file conventions to draft its classifications. Select the prepared
interpreter through the [operating guide](operations.md) and choose a temporary
policy path outside managed model storage. The CLI resolves the model from the
source worktree.

1. **Committed and working files.** For a draft restricted to committed files,
   [begin the owning attempt](model-lifecycle-operations.md#prepare-and-begin)
   first, then use a clean checkout at its bound target commit. Before a target is
   bound, or in a dirty checkout or at another revision, the draft describes working
   files and may include ignored local files.

2. **Create the draft.** To preserve an existing operator policy's selectors,
   priorities, and rules for files that do not exist yet, supply the valid policy
   with `--overrides`.
   Empty or malformed override files are rejected. Conventions fill only paths
   unmatched by the operator policy. Use `--replace` only to overwrite a previous
   draft.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler inventory propose --source-root "$SOURCE_ROOT" \
     --output /absolute/temporary/source-policy.yaml --max-bytes 24000
   ```

   The response reports selector counts and unresolved exceptions, including unusable
   filenames. Additional response pages read the saved draft. Inventory refresh still
   enforces hard source boundaries.

3. **Review the classifications and exclusions.** The proposer groups paths by file
   conventions and records the matched rules and reasons. Unrecognized or
   conflicting roles stay unresolved. Ordinary documentation and assets inside test
   directories are proposed as test fixtures. Repository README and legal-notice
   files keep their exclusions, as do stronger dependency and generated-content
   rules. Inspect these exceptions and review the suggested exclusions for
   lockfiles, vendored code and dependency environments against the selected group’s
   eligibility rules.

4. **Apply the reviewed policy and query membership.** When revising an existing
   policy, follow the
   [recorded-decision requirement](model-lifecycle-operations.md#shared-inventory)
   before applying it to the owning attempt. Once the creator has reviewed and
   edited the draft, pass that file to the owning attempt and query the checked
   membership.

   ```sh
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle inventory-refresh --source-root "$SOURCE_ROOT" \
     --attempt "$ATTEMPT" --exclusive --policy /absolute/temporary/source-policy.yaml
   "$CA_PYTHON" -I -m continuous_assurance modeler lifecycle inventory-query --source-root "$SOURCE_ROOT" \
     --group "$GROUP" --view summary
   ```

5. **Unobserved entries during committed refresh.** If a committed refresh reports
   `unobserved-inventory-entry`, the named exact selector has no matching committed
   file or committed exclusion boundary. For selectors naming local untracked files,
   remove them or replace them with globs for optional files or directory-pruning
   rules for excluded trees. To regenerate a draft without local entries, run the
   proposer in a clean checkout at the bound target commit.
