"""Check current Markdown handoffs, shared eligibility, and cited source locators.

Independent checks aggregate diagnostics; an unusable prerequisite records a
skipped category. Semantic sufficiency remains an explicit author/reviewer judgment.
"""

from hashlib import sha256
from pathlib import PurePosixPath
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit

from continuous_assurance.model_lifecycle.workspace import AREA_GROUPS, model_markdown_paths
from continuous_assurance.model_workspace.scope import git_roots
from continuous_assurance.model_workspace.source_revision import canonical_repository_url
from continuous_assurance.source_markdown.headings import document_headings
from continuous_assurance.repository_files import InputError, path_within
from continuous_assurance.source_boundaries.tracked import committed_files
from ..construction.references import markdown, tokens, local_locator, source_reference, _source_lines
from ..errors import ToolError
from ..paths import RepositoryNames, physical_member
from .inventory import hidden_directory

HEADINGS = ["Outcome", "Basis", "Coverage", "Validation", "Unresolved Findings"]



def check_scope_examination(path, attempt):
    """Require explicit current-attempt acknowledgments of every added responsibility/path."""
    additions = attempt["maintenance_basis"].get("scope_additions", {}).get("areas", [])
    if not additions:
        return
    document = markdown(path)
    sections = {heading["id"] for heading in document_headings(document)
                if heading["level"] == 3 and heading["text"] == "Scope additions"}
    table_lines = {token.map[0] + 1 for token in tokens(document)
                   if token.type == "table_open" and token.level == 0}
    examined = set()
    for fact in document["facts"]:
        if (fact["kind"] == "table" and sections.intersection(fact["heading_path"])
                and fact["span"]["start"]["line"] in table_lines
                and [cell["text"] for cell in fact["columns"]] == ["Attempt", "Responsibility", "Path", "Status"]):
            examined.update(tuple(cell["text"] for cell in row["cells"]) for row in fact["rows"])
    for area in additions:
        for location in area["paths"]:
            if (attempt["id"], area["responsibility"], location, "examined") not in examined:
                raise ToolError("lifecycle.scope-examination-missing",
                                f"Record an examined row for attempt {attempt['id']}, responsibility {area['responsibility']!r}, path {location!r} in maintenance.md's Scope additions table.")


def excludes_source(workspace, target):
    """Apply the same hard boundaries to handoffs and Source References."""
    relative = target.relative_to(workspace.source)
    return (path_within(target, workspace.root) or ".git" in relative.parts
            or hidden_directory(relative if target.is_dir() else relative.parent))


def source_locator(workspace, locator, expansions, *, require_source_file=lambda target: None):
    """Check a current handoff's explicit repository-relative supporting-source link."""
    parsed = urlsplit(locator)
    if not parsed.path or parsed.path.startswith("/") or parsed.scheme or parsed.netloc or parsed.query:
        raise ToolError("invalid-source-locator", locator)
    target = physical_member(workspace.source, unquote(parsed.path))
    if excludes_source(workspace, target):
        raise ToolError("source-excluded", locator)
    if not target.exists():
        raise ToolError("missing-source-locator", locator)
    included = {entry["path"] for expansion in expansions.values() for entry in expansion["files"]
                if entry["selection"] == "included"}
    relative = target.relative_to(workspace.source).as_posix()
    names = ({str(parent) for path in included for parent in PurePosixPath(path).parents}
             if target.is_dir() else included)
    relative = RepositoryNames(workspace.source, names).match(relative) or relative
    if target.is_dir() and not parsed.fragment:
        if any(path.startswith(relative.rstrip("/") + "/") or relative == "." for path in included):
            return "resolved"
    elif relative in included and target.is_file():
        require_source_file(target)
        return _source_lines(target, parsed.fragment, locator, require_read=True)
    raise ToolError("source-not-included", locator)


def check(workspace, state, expansions, *, operation, extra_records=()):
    """Aggregate independent handoff, inventory and Facet-evidence passes."""
    require_source_file = _CommittedSourceFiles(workspace)
    diagnostics, skipped = _check_handoffs(workspace, state, expansions, operation, require_source_file, extra_records)
    diagnostics.extend(_check_inventory(expansions))
    source_diagnostics, source_skipped = _check_facet_sources(workspace, expansions, require_source_file)
    diagnostics.extend(source_diagnostics)
    skipped.extend(source_skipped)
    diagnostics = list({tuple(sorted(d.items())): d for d in diagnostics}.values())
    errors = any(d.get("severity", "error") == "error" for d in diagnostics)
    return {"outcome": "fail" if errors else "incomplete" if skipped else "pass",
            "coverage": "partial" if skipped else "complete", "skipped": sorted(set(skipped)),
            "diagnostics": diagnostics}


class _CommittedSourceFiles:
    """Load committed membership lazily, once per record-check operation."""

    def __init__(self, workspace):
        self.workspace = workspace
        self.tracked = None
        self.failure = None

    def __call__(self, target):
        workspace = self.workspace
        if not workspace.binding.get("target_commit"):
            return
        if self.tracked is None and self.failure is None:
            try:
                self.tracked = RepositoryNames(workspace.source, committed_files({"repository": workspace.binding["repository"],
                    "repository_path": workspace.source, "expected_commit": workspace.binding["target_commit"], "paths": git_roots(workspace.binding.get("scope", "."))}))
            except (ToolError, InputError, OSError, ValueError) as exc:
                self.failure = exc
        if self.failure is not None:
            raise self.failure.with_traceback(None)
        relative = target.relative_to(workspace.source).as_posix()
        name = self.tracked.match(relative)
        if name is None:
            raise ToolError("uncommitted-source-evidence", relative + " is not regular-file evidence in the selected commit.")
        return name


def _check_handoffs(workspace, state, expansions, operation, require_source_file, extra_records):
    diagnostics, skipped = [], []
    links = _HandoffLinks(workspace, expansions, current_record=state["attempt"]["record"],
                          operation=operation, require_source_file=require_source_file)
    documents = links.documents
    required = [phase["record"] for phase in state["phases"].values()]
    required.extend((state["attempt"]["record"], *extra_records))
    required = sorted(set(required))
    for path in required:
        try:
            target = physical_member(workspace.root, path)
            if target not in documents:
                documents[target] = markdown(target)
            document = documents[target]
            diagnostics.extend(_check_sections(document, path))
            text = document["text"]
            diagnostics.extend(_check_completed_digest(text, path, state, operation))
            diagnostics.extend(_check_discovery(path, text))
            for locator in _record_locators(document):
                link_diagnostics, link_skipped = links.check(path, locator)
                diagnostics.extend(link_diagnostics)
                skipped.extend(link_skipped)
        except (ToolError, InputError, OSError, ValueError) as exc:
            skipped.append("record:" + path)
            diagnostics.append({"code": getattr(exc, "code", "record-unavailable"), "path": path, "detail": exc.detail if isinstance(exc, ToolError) else str(exc)})
    return diagnostics, skipped


def _check_sections(document, path):
    diagnostics = []
    headings = [h["text"] for h in document_headings(document) if h["level"] == 2]
    if headings != HEADINGS:
        diagnostics.append({"code": "invalid-handoff-sections", "path": path,
                            "detail": "Keep Outcome, Basis, Coverage, Validation, and Unresolved Findings in order."})
    return diagnostics


def _check_completed_digest(text, path, state, operation):
    diagnostics = []
    owner = next((name for name, phase in state["phases"].items() if phase["record"] == path), None)
    if owner is not None and owner != operation and sha256(text.encode("utf-8")).hexdigest() != state["phases"][owner]["record_digest"]:
        diagnostics.append({"code": "completed-record-changed", "path": path,
                            "detail": "Preserve the completed handoff or assessment; put current amendments in the owning workflow record."})
    return diagnostics


def _check_discovery(path, text):
    diagnostics = []
    if path.startswith("construction/"):
        for section in ("### Declared subject scope", "### Examined behavior and limits"):
            if section not in text:
                diagnostics.append({"code": "missing-discovery-account", "path": path, "detail": section})
        required_columns = ("Required subject", "Area and kind", "Required question", "Disposition")
        has_subject_table = any(all(column in line for column in required_columns)
            and "Supporting source" in line
            for line in text.splitlines())
        if not has_subject_table:
            diagnostics.append({"code": "missing-declared-subject-table", "path": path,
                                "detail": "Preserve the pre-examination subject, supporting source, question, and disposition table."})
    return diagnostics


def _record_locators(document):
    locators = [t.attrGet("href") for t in tokens(document) if t.type == "link_open"]
    return list(dict.fromkeys(locators))


class _HandoffLinks:
    """Share parsed documents and source checks across one handoff pass."""

    def __init__(self, workspace, expansions, *, current_record, operation, require_source_file):
        self.workspace = workspace
        self.expansions = expansions
        self.current_record = current_record
        self.operation = operation
        self.require_source_file = require_source_file
        self.documents = {}
        self.adapter = SimpleNamespace(corpus=workspace.root)

    def check(self, path, locator):
        diagnostics, skipped = [], []
        if locator.startswith(".assurance/"):
            # The model-relative prefix is independent of checkout storage.
            locator = locator.removeprefix(".assurance/")
            # The current validation file may be created by this operation.
            if locator == "validation.yaml":
                return diagnostics, skipped
            try:
                local_locator(self.adapter, locator, documents=self.documents)
            except (ToolError, OSError) as exc:
                diagnostics.append({"code": getattr(exc, "code", "record-link-unavailable"), "path": path, "detail": exc.detail if isinstance(exc, ToolError) else str(exc)})
        elif (path == self.current_record
              and not urlsplit(locator).scheme):
            # Completed records retain their original source basis. Only
            # the current owner's entry points describe this candidate.
            try:
                if locator.startswith("#"):
                    local_locator(self.adapter, path + locator, documents=self.documents)
                    return diagnostics, skipped
                selected = {self.operation: self.expansions[self.operation]} if self.operation in self.expansions else self.expansions
                result = source_locator(self.workspace, locator, selected, require_source_file=self.require_source_file)
                if result != "resolved":
                    skipped.append("entry-point:" + locator)
                    diagnostics.append({"code": result, "path": path, "detail": locator, "severity": "warning"})
            except (ToolError, OSError, ValueError) as exc:
                if isinstance(exc, OSError):
                    skipped.append("entry-point:" + locator)
                diagnostics.append({"code": getattr(exc, "code", "source-check-unavailable"), "path": path, "detail": exc.detail if isinstance(exc, ToolError) else str(exc)})
        return diagnostics, skipped


def _check_inventory(expansions):
    diagnostics = []
    for group, expansion in expansions.items():
        diagnostics.extend(expansion["diagnostics"])
        if not expansion["enumeration_complete"]:
            diagnostics.append({"code": "inventory-incomplete", "detail": f"Resolve membership and boundaries for {group}."})
        if not expansion["enumeration_verified"]:
            diagnostics.append({"code": "inventory-basis-stale", "detail": "Refresh shared enumeration against the current source and policy before completion."})
    return diagnostics


def _check_facet_sources(workspace, expansions, require_source_file):
    diagnostics, skipped = [], []
    references = {r["id"]: r for r in workspace.context.get("source_reference", [])}
    for path in sorted(model_markdown_paths(workspace)):
        relative = path.relative_to(workspace.root).as_posix()
        group = AREA_GROUPS.get(path.relative_to(workspace.root / "model").parts[0])
        if group is None or group not in expansions:
            skipped.append("source-group:" + relative)
            continue
        try:
            # Membership remains repository-relative even for a narrower source scope.
            members = {entry["path"]: entry for entry in expansions[group]["files"]}
            source = {"source": "local-files", "repository": workspace.binding["repository"]}
            invocation = SimpleNamespace(repository=workspace.source, source=workspace.source, corpus=workspace.root,
                local_source=True, values={"source": source},
                require_source_file=require_source_file,
                excludes_source=lambda target: excludes_source(workspace, target))
            for token in tokens(markdown(path)):
                if token.type != "link_open" or not token.attrGet("href").startswith("corpus:"):
                    continue
                identity = unquote(token.attrGet("href")[len("corpus:"):])
                reference = references.get(identity)
                if reference is None:
                    continue  # Compilation checks unresolved/model references.
                found, unavailable = _check_source_reference(workspace, invocation, reference, relative, members)
                diagnostics.extend(found)
                skipped.extend(unavailable)
        except (ToolError, InputError, OSError, ValueError) as exc:
            if isinstance(exc, OSError):
                skipped.append("source-document:" + relative)
            diagnostics.append({"code": getattr(exc, "code", "source-check-unavailable"), "path": relative, "detail": exc.detail if isinstance(exc, ToolError) else str(exc)})
    return diagnostics, skipped


def _check_source_reference(workspace, invocation, reference, relative, members):
    diagnostics, skipped = [], []
    identity = reference["id"]
    try:
        # A pinned reference is locally checkable only against the bound committed repository.
        invocation.local_source = reference.get("source") == "local-files"
        invocation.values["source"]["revision"] = workspace.binding.get("target_commit")
        repositories = [r for r in workspace.context["repository"] if r["id"] == workspace.binding["repository"]]
        if not invocation.local_source and not any(
                (url := canonical_repository_url(r.get("url"))) and reference.get("uri", "").startswith(url + "/blob/")
                for r in repositories):
            skipped.append("source:" + identity)
            diagnostics.append({"code": "unsupported-immutable-source-verification", "path": relative,
                "detail": "Immutable evidence is outside the bound local Repository: " + identity, "severity": "warning"})
            return diagnostics, skipped
        result = source_reference(invocation, reference, repositories, members)
        if result != "resolved":
            skipped.append("source:" + identity)
            diagnostics.append({"code": result, "path": relative,
                                "detail": "Evidence is not verified locally: " + identity, "severity": "warning"})
    except (ToolError, InputError, OSError, ValueError) as exc:
        if isinstance(exc, OSError):
            skipped.append("source:" + identity)
        diagnostics.append({"code": getattr(exc, "code", "source-check-unavailable"), "path": relative, "detail": exc.detail if isinstance(exc, ToolError) else str(exc)})
    return diagnostics, skipped
