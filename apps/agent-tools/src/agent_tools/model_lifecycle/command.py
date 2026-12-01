"""Expose fixed-record lifecycle operations with bounded read responses."""
from pathlib import Path

from ..errors import ToolError
from ..files import _budget, _size, page_entries
from ..paths import physical_member, load_yaml, read_text, selected_file
from continuous_assurance.repository_files import path_within
from continuous_assurance.model_workspace.scope import extend, read_scope_file
from continuous_assurance.model_lifecycle import resources_receipt
from continuous_assurance.model_lifecycle.progress import progress
from continuous_assurance.model_lifecycle.workspace import GROUPS, PHASES
from .lifecycle import Lifecycle, check_schema, validation_outcome
from . import inventory, references


LLM_IDENTITY_OPTIONS = "Supply both --provider and --llm, or neither."


def add_command(commands):
    command = commands.add_parser("lifecycle", help="Track modeling work from initial attempt through validation and completion")
    operations = command.add_subparsers(dest="lifecycle_operation", required=True)
    names = ("verify-local", "progress", "begin", "checkpoint", "validate", "finish", "fail", "abandon", "inventory-refresh", "inventory-query", "diagnostics", "record-write", "reference", "collect-references", "maintenance-plan")
    for name in names:
        command = operations.add_parser(name)
        command.add_argument("--source-root", type=Path, required=True)
        command.add_argument("--modeler-root", type=Path)
        command.add_argument("--model-directory", type=Path, help="Model directory for a source outside Git, or the registered directory of a clone.")
        if name not in {"progress", "inventory-query", "diagnostics", "maintenance-plan"}:
            command.add_argument("--exclusive", action="store_true", help="Declare that this run assumes a single writer to the model")
        if name in {"inventory-refresh", "inventory-query", "diagnostics", "maintenance-plan", "validate"}:
            command.add_argument("--max-bytes", type=int, default=12000)
        if name in {"inventory-refresh", "inventory-query", "diagnostics", "maintenance-plan"}:
            command.add_argument("--limit", type=int, default=25)
            command.add_argument("--cursor")
        if name not in {"verify-local", "progress", "begin", "inventory-query", "diagnostics", "maintenance-plan"}:
            command.add_argument("--attempt", required=True)
        if name in {"begin", "maintenance-plan"}:
            command.add_argument("--add-scope", type=Path, help="Add the responsibilities in this YAML file during maintenance.")
        if name == "begin":
            command.add_argument("--operation", required=True, choices=(*PHASES, "maintenance"))
            command.add_argument("--producer", required=True, help="Identify the worker responsible for this attempt.")
            llm_identity = command.add_argument_group("Optional LLM identity", LLM_IDENTITY_OPTIONS)
            llm_identity.add_argument("--provider", help="Provider of the model used by the worker.")
            llm_identity.add_argument("--llm", help="Name of the model used by the worker.")
            command.add_argument("--independence")
            command.add_argument("--target")
            command.add_argument("--local", action="store_true")
            command.add_argument("--accept-dirty", action="store_true", help="The user agreed to model uncommitted files.")
            command.add_argument("--resume")
            command.add_argument("--recovery")
            command.add_argument("--policy", type=Path)
            command.add_argument("--groups", nargs="+", help="Explicit reconciliation/review group scope; default is the constructed groups")
        if name in {"checkpoint", "finish", "fail"}:
            command.add_argument("--action", required=True)
        if name == "finish":
            command.add_argument("--self-review", required=True, choices=("pass", "fail", "incomplete"))
            command.add_argument("--review-identity")
            command.add_argument("--supersedes")
        if name == "abandon":
            command.add_argument("--reason", required=True)
        if name == "inventory-refresh":
            command.add_argument("--policy", type=Path)
            command.add_argument("--decision")
        if name == "inventory-query":
            command.add_argument("--view", choices=("files", "groups", "boundaries", "summary"), default="files")
            command.add_argument("--group", choices=GROUPS)
            command.add_argument("--selection", choices=("included", "excluded", "unresolved"))
            command.add_argument("--category")
            command.add_argument("--prefix")
        if name == "record-write":
            command.add_argument("--content", type=Path, required=True, help="Transient UTF-8 Markdown input outside managed storage")
        if name == "reference":
            command.add_argument("--path", required=True)
            command.add_argument("--start", type=int)
            command.add_argument("--end", type=int)
            command.add_argument("--identity", help="Explicit existing identity when repairing a citation")
        if name == "maintenance-plan":
            command.add_argument("--target", help="Full target commit. Defaults to the current checkout.")
            command.add_argument("--policy", type=Path)


def read_policy(tool, path, *, scope=None):
    """Distinguish an omitted policy from an explicitly supplied invalid document."""
    if path is None:
        return None
    value = load_yaml(selected_file(path))
    inventory.validate(value, scope=tool.workspace.binding["scope"] if scope is None else scope, tooling=tool.workspace.tooling)
    return value


def maintenance_rows(entries, context, max_bytes):
    """Keep a widely cited file pageable without duplicating consumer evidence."""
    # Leave room for the operation, counters and fixed-length continuation token.
    room = max_bytes - _size(context) - 256
    for entry in entries:
        if _size(entry) <= room or not entry["consumers"]:
            yield entry
            continue
        consumers = entry["consumers"]
        row = {**entry, "consumers": [], "consumer_offset": 0}
        overhead = _size({**row, "consumer_offset": len(consumers)})
        size = overhead
        for index, consumer in enumerate(consumers):
            cost = _size(consumer) + 1
            if row["consumers"] and size + cost > room:
                yield row
                row = {**row, "consumers": [], "consumer_offset": index}
                size = overhead
            row["consumers"].append(consumer)
            size += cost
        yield row


def check_summary(checks):
    """Keep page context independent of the number of diagnostics and skipped items."""
    return {name: {"outcome": check["outcome"], "coverage": check["coverage"],
                   "diagnostic_count": len(check["diagnostics"]), "skipped_count": len(check["skipped"])}
            for name, check in checks.items()}


def run(args):
    tool = Lifecycle(args.source_root, exclusive=getattr(args, "exclusive", False), modeler_root=args.modeler_root, model_directory=args.model_directory)
    operation = args.lifecycle_operation
    if operation == "verify-local":
        from .local_verification import verify
        return verify(tool)
    if operation == "progress":
        result = {"operation": "lifecycle.progress", **progress(tool.state), "source_scope": tool.workspace.binding["scope"]}
        attempt = tool.state.get("attempt", {})
        if attempt.get("outcome") in {"in-progress", "failed"} and attempt.get("maintenance_basis", {}).get("scope_additions"):
            result["qualified_scope"] = tool.state["last_success"]["scope"]
            result["pending_scope"] = attempt["scope"]
        return result
    additions = read_scope_file(args.add_scope, tool.workspace.tooling) if getattr(args, "add_scope", None) else None
    scope = tool.workspace.binding["scope"]
    if additions:
        scope, _ = extend(scope, additions)
    if operation == "begin":
        if args.resume:
            scope = tool.state.get("attempt", {}).get("scope", scope)
        producer = {"id": args.producer}
        if bool(args.provider) != bool(args.llm):
            raise ToolError("lifecycle.producer-invalid", LLM_IDENTITY_OPTIONS)
        if args.provider:
            producer["llm"] = {"provider": args.provider, "model": args.llm}
        if args.independence:
            producer["independence"] = args.independence
        method = {"id": tool.workspace.modeler.id + "/" + args.operation}
        return tool.begin(args.operation, producer=producer, method=method, target=args.target,
                          resume=args.resume, local=args.local, accept_dirty=args.accept_dirty, recovery=args.recovery,
                          policy=read_policy(tool, args.policy, scope=scope), additions=additions, groups=args.groups)
    if operation == "maintenance-plan":
        from .maintenance import plan
        result = plan(tool, args.target, policy=read_policy(tool, args.policy, scope=scope), additions=additions)
        rows = list(maintenance_rows(result.pop("entries"), result, args.max_bytes))
        return page_entries(rows, query=[result["basis"], args.max_bytes], operation="lifecycle.maintenance-plan",
                            context=result, max_bytes=args.max_bytes, limit=args.limit, cursor=args.cursor)
    if operation == "inventory-refresh":
        result = tool.refresh_inventory(args.attempt, read_policy(tool, args.policy), decision=args.decision)
        diagnostics = result.pop("diagnostics")
        name = result.pop("operation")
        return page_entries(diagnostics, query=result["enumeration_basis"], operation=name, context=result,
                            max_bytes=args.max_bytes, limit=args.limit, cursor=args.cursor)
    if operation == "inventory-query":
        value = load_yaml(physical_member(tool.workspace.root, "source-inventory.yaml"))
        attempt = tool.state.get("attempt", {})
        if not attempt:
            raise ToolError("lifecycle.attempt-mismatch", "Begin the owning group before querying its inventory.")
        observation = attempt["entry"]
        common, groups = tool.inventory_profiles(value, observation, resources_receipt(tool.workspace, tool._loaded()))
        result = groups[args.group] if args.group else common
        return inventory.query(result, view=args.view, group=args.group, selection=args.selection,
                               category=args.category, prefix=args.prefix, limit=args.limit, max_bytes=args.max_bytes, cursor=args.cursor)
    if operation == "diagnostics":
        value = check_schema(tool.workspace, "model-lifecycle-validation",
                             load_yaml(physical_member(tool.workspace.root, "validation.yaml")))
        entries = [{**diagnostic, "check": name, "kind": "diagnostic"}
                   for name, check in value["checks"].items() for diagnostic in check["diagnostics"]]
        entries.extend({"check": name, "kind": "skipped", "item": item}
                       for name, check in value["checks"].items() for item in check["skipped"])
        return page_entries(entries, query=inventory.digest(value), operation="lifecycle.diagnostics",
            context={"checks": check_summary(value["checks"])},
            max_bytes=args.max_bytes, limit=args.limit, cursor=args.cursor)
    if operation == "record-write":
        current = tool._owner(args.attempt)
        path = selected_file(args.content)
        if path_within(path, tool.workspace.root):
            raise ToolError("lifecycle.transient-input-required", "Keep invocation content outside the managed model; only its fixed owner is written.")
        try:
            content = read_text(path)
        except UnicodeError as exc:
            raise ToolError("non-utf8-text", "Record content must be UTF-8 Markdown.") from exc
        tool.write_semantic_record(args.attempt, content)
        return {"operation": "lifecycle.record-write", "record": current["record"]}
    if operation in {"reference", "collect-references"}:
        options = {"collect": True} if operation == "collect-references" else {k: getattr(args, k) for k in ("path", "start", "end", "identity")}
        return references.update(tool, args.attempt, **options)
    if operation == "finish":
        current = tool._owner(args.attempt)
        decision = {"outcome": "complete", "self_review": args.self_review, "action": args.action,
                    "producer": current["producer"], "method": current["method"]}
        decision.update({k: getattr(args, k) for k in ("review_identity", "supersedes") if getattr(args, k)})
        return tool.finish(args.attempt, decision=decision)
    if operation == "validate":
        _budget(args.max_bytes)
        value, _ = tool.validate(args.attempt)
        result = {"operation": "lifecycle.validate", "outcome": validation_outcome(value["checks"], tool.state["attempt"]["entry"]),
                  "checks": check_summary(value["checks"]), "diagnostics": "lifecycle diagnostics"}
        if _size(result) > args.max_bytes:
            raise ToolError("response-budget-too-small", "Validation summary exceeds max-bytes")
        return result
    if operation == "abandon":
        return tool.abandon(args.attempt, reason=args.reason)
    return getattr(tool, operation)(args.attempt, action=args.action)
