# System Model Operation

Perform exactly one authorized operation on the selected prepared model. The
agent interprets source, authors claims, and judges semantic adequacy using the
selected modeler's workflow. Existing tools provide preparation, inspection,
records, and deterministic validation. They do not generate the model or decide
semantic completion.

## Bind And Perform The Operation

Use the absolute interpreter and resource root selected by the coordinator. Run
product operations through `"$CA_PYTHON" -I -m continuous_assurance` to keep the
modeled checkout off the import path. Run Python scripts that need runtime
packages with `"$CA_PYTHON" -I` as well. Workflow names such as
`lifecycle begin` and `construction guidance` are subcommands of `modeler`.
Reuse documented or already successful arguments. Consult the selected
operation’s `--help` when its syntax is unknown.

Read `modelers/shared/prepared-model-inputs.md` from the resource root and apply
its preflight before evidence examination or model writes.

1. **Source coverage for a new model.** As the first construction worker, settle
   coverage whenever a new model's request leaves it open or names a
   responsibility without source locations. Defer operation guidance bundles
   while inspecting just enough source structure to establish that boundary.
   Select the whole repository directly when it forms one small, cohesive
   system. Send the resolved scope or responsibility-to-location mapping to the
   coordinator and proceed. When plausible boundaries differ materially, wait
   for the developer's choice before binding or inventorying. Reuse those
   locations during discovery.

2. **Workspace and operation binding.** For fresh construction, use the agreed
   workspace arguments to prepare and begin the first group as one call. Relay
   any dirty-source consent request before writing. Other assignments include a
   prepared workspace.

   Bind the workspace's ready result, initialized context, source scope and
   stability assurance, selected modeler resources, operation, and
   operation-specific scope. Use the calling source worktree and the model root
   returned by CA. For a source outside Git, pass the supplied
   `--model-directory MODEL` on each operation. Use the same inputs in the app,
   Codex CLI, or Anthropic Claude CLI. With fully supplied inputs, proceed
   without an extra confirmation.

3. **Worker authority and unresolved decisions.** Delegated subject discovery
   supplies authority to derive and record the group's scope under the selected
   workflow. It does not require a separate Human approval before examination.
   Use the coordinator's stated single-writer assumption while its conditions
   hold. Send only choices unresolved by the assignment and governing
   instructions to the coordinator through the available channel.

   If no exchange is possible, treat missing inputs or a later required decision
   as a blocked invocation under the selected workflow. Preserve any active
   attempt's checkpoint and fixed semantic record, then return the missing
   decision, attempt and record paths, and remaining obligations. The
   coordinator can obtain the answer and resume that owning attempt. Do not
   infer a Human decision or report completion merely because the worker must
   return.

4. **Workflow entrypoint and inputs.** Read the entrypoint below relative to the
   ready result's `modeler_root`, then only the resources it requires. Use its
   phase guidance tools to deliver missing context. An operation does not invoke
   the next one.

   | Operation | Entrypoint |
   | --- | --- |
   | Construct | `workflows/system-model-construction/main.md` |
   | Reconcile | `workflows/system-model-reconciliation/main.md` |
   | Independent review | `workflows/system-model-review/main.md` |
   | Maintain after source changes or add coverage | `workflows/system-model-maintenance/main.md` |

   - Construction takes one Perspective group and its questions and limits.
   - Reconciliation takes existing constructed scope and retained construction
     records. It checks identities, references, and consistency against the
     construction source basis. It does not maintain a model after source
     changes.
   - Review takes the declared acceptance scope, current reconciliation or
     maintenance evidence, a new review identity, and the preceding assessment
     in the fixed `review.md`. Only a fresh reviewer who did not author,
     reconcile or maintain the candidate can conduct the review.

5. **Lifecycle and records.** Follow `modelers/shared/model-lifecycle.md`. Use
   the returned `started.attempt` for the first group, or begin the owning
   attempt under the declared single-writer assumption. Retain semantic Markdown
   at fixed paths and publish completion through the tool after checks.
   Maintenance proves B and analyzes aggregate B-to-T changes before edits,
   preserves cumulative coverage amendments, and advances the baseline only
   after whole-scope completion.

   Version mismatches require explicit update/rebuild. Do not create legacy
   inputs, per-group inventories, report histories, or timestamped maintenance
   directories.

6. **Evidence reads and patch context.** Use paths established by inventory or
   bounded search and base patches on the current relevant text. Complete reads
   that determine a later call's arguments before issuing that call. Batch only
   independent calls. Size parallel evidence reads so their combined output and
   wrapper text fit the host's response limit. When displaying excerpts, retain
   the complete results in tool memory or a temporary file outside the source
   and model. Reuse them for later questions about the same source or Facet
   while its contents are current. After a patch rejection, refresh the affected
   region before revising the patch.

7. **Model writes and multiline content.** Create a missing Facet or fixed
   semantic record within the operation's write boundary. Use lifecycle commands
   for tool-owned records, including `lifecycle reference` for
   `model/source-references.yaml`. Pass multiline content through structured
   tool arguments or a quoted heredoc to preserve it without nested
   command-string escaping.

Follow the selected workflow's write boundary and return its candidate and
record paths, outcome, validation references, remaining findings, and next owner
action. Keep construction, reconciliation, deterministic conformance,
independent semantic review, and Human acceptance distinct. This modeling
operation does not acquire corpora, administer repositories or submodules,
commit, push, merge, or decide publication. Distribution and installation are
separate operator work.
