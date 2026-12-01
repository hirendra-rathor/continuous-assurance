"""Propose reviewable source conventions using the existing inventory contract.

One enumeration supplies a caller-named draft. Conflicts and unknown content
remain unresolved; only inventory-refresh can retain checked eligibility.
"""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path

from continuous_assurance.yaml_loader import load_yaml_bytes
from continuous_assurance.file_boundary import entry_stat, regular_stream
from .errors import ToolError
from .construction.context import require_schema
from .files import page_entries
from .paths import (RepositoryNames, directory, load_yaml, open_member, publish_record,
                    record_destination, selected_file)
from continuous_assurance.repository_files import bounded_file_read, path_within
from continuous_assurance.model_workspace.scope import directory_root, extend, git_roots, read_scope_file
from continuous_assurance.source_boundaries.tracked import committed_files
from continuous_assurance.model_workspace.checkout import observe_checkout
from .model_lifecycle import inventory
from .model_lifecycle.selectors import literal, matches, select
from .model_lifecycle.lifecycle import yaml_text


def rule(identity, priority, category, selection, globs, reason):
    return {"id": identity, "priority": priority, "category": category,
            "selection": selection, "globs": globs, "reason": reason}


def suffixes(*values):
    return ["**/*." + value for value in values]


def document_names(*bases):
    return ["**/" + name + ending for base in bases
            for name in dict.fromkeys((base, base.lower(), base.title()))
            for ending in ("", ".txt", ".md", ".rst", ".adoc", ".asciidoc", ".rtf")]


# Strong context (tests, documentation, dependencies) outranks file formats.
# Generic implementation roots are deliberately weaker than test filenames.
RULES = (
    rule("dependency-environment", 90, "other", "excluded",
         ["**/node_modules/**", "venv/**", "**/__pycache__/**"],
         "Dependency environment or interpreter cache; review the source boundary."),
    rule("lockfile", 80, "other", "excluded",
         ["**/*.lock", "**/package-lock.json", "**/npm-shrinkwrap.json", "**/pnpm-lock.yaml", "**/go.sum", "**/go.work.sum"],
         "Dependency lockfile; include with a source classification if a required question needs it."),
    rule("vendored-root", 70, "production-source", "excluded",
         ["**/vendor/**", "**/third_party/**"],
         "Vendored implementation; review whether a required question needs it."),
    rule("repository-notes", 55, "other", "excluded",
         document_names("README", "LICENSE", "COPYING", "NOTICE",
             "LICENSE-APACHE", "LICENSE-MIT", "LICENSE-BSD", "LICENSE-exception",
             "LICENSE.APACHE", "LICENSE.BSD", "LICENSE_1_0", "COPYING.LESSER"),
         "Repository README or legal notice; review relevance to required questions."),
    rule("documentation", 45, "other", "excluded",
         suffixes("md", "rst", "adoc", "asciidoc", "rtf", "man")
         + document_names("AUTHORS", "CONTRIBUTORS", "CONTRIBUTING", "CHANGELOG", "CHANGES",
                          "ChangeLog", "Changelog", "HISTORY", "NEWS", "ACKS", "THANKS", "TODO"),
         "Documentation is a navigation hint, not implementation evidence."),
    rule("repository-metadata", 55, "other", "excluded",
         ["**/" + name for name in (
             ".gitignore", ".gitattributes", ".gitmodules", ".git-blame-ignore-revs",
             ".mailmap", ".ignore", ".dockerignore", ".npmignore", ".prettierignore",
             ".eslintignore", "_gitignore", ".DS_Store", "OWNERS", "OWNERS_ALIASES", "CODEOWNERS",
             "SECURITY_CONTACTS")],
         "Repository ownership, ignore rules, or desktop metadata; review relevance to required questions."),
    rule("test-directory", 50, "test-source", "included",
         ["**/" + name + "/**" for name in (
             "tests", "test", "Tests", "spec", "__tests__", "__snapshots__", "testdata",
             "testing", "testonly", "intTest", "integrationTest", "dockerTest", "integration-test")]
         + ["**/*.Tests/**", "**/*.Tests.*/**", "**/*.Test/**", "**/*-tests/**", "**/src/it/**"],
         "Conventional test source or fixture directory."),
    rule("test-name", 50, "test-source", "included",
         ["**/test_*.py", "**/*_test.py", "**/*_test.go", "**/*_test.rs", "**/*_test.c",
          "**/*_test.cc", "**/*-test.cc", "**/*-test.cpp", "**/*Test.java", "**/*Tests.java",
          "**/*Test.kt", "**/*Tests.kt", "**/*Tests.cs", "**/*Test.cs"]
         + ["**/*." + kind + "." + suffix for kind in ("test", "spec")
            for suffix in ("js", "jsx", "ts", "tsx", "mjs", "cjs", "mts", "cts")]
         + ["**/snapshots/*.snap"],
         "Conventional test filename or test snapshot."),
    rule("asset-or-binary", 30, "other", "excluded",
         suffixes("png", "jpg", "jpeg", "gif", "svg", "ico", "icns", "webp", "psd", "fig",
                  "pdf", "mp3", "mp4", "mov", "woff", "woff2", "ttf", "eot", "exe", "dll",
                  "so", "dylib", "a", "o", "jar", "whl", "zip", "gz", "snk", "p12", "jks",
                  "asc", "key", "pem", "crt", "cer", "csr", "wasm", "mo"),
         "Media, packaged binary, or cryptographic material; review whether a required question needs it."),
    rule("build-definition", 25, "production-source", "included",
         ["**/Dockerfile", "**/Dockerfile.*", "**/Dockerfile_*", "**/Makefile", "**/Makefile.*",
          "**/GNUmakefile", "**/CMakeLists.txt", "**/requirements*.txt", "**/*-requirements.txt",
          "**/requirements*.in", "**/*-requirements.in", "**/constraints*.txt", "**/Pipfile",
          "**/Gemfile", "**/Vagrantfile", "**/go.mod", "**/go.work", "**/PublicAPI.*.txt", "**/py.typed",
          "**/META-INF/services/*", "**/META-INF/spring/*", "**/META-INF/spring.factories"],
         "Recognized build, dependency, type, or runtime registration definition; review relevance."),
    rule("implementation-directory", 20, "production-source", "included",
         ["src/**", "lib/**", "app/**"],
         "Conventional implementation directory; review files without a recognized format."),
    rule("runtime-or-configuration", 10, "production-source", "included",
         suffixes("py", "pyi", "pyw", "go", "js", "mjs", "cjs", "es", "ts", "mts", "cts", "tsx", "jsx",
                  "java", "kt", "kts", "groovy", "rs", "c", "h", "cc", "cpp", "cxx", "hh", "hpp", "hxx",
                  "cs", "m", "mm", "S", "s", "asm", "rb", "sh", "bash", "zsh", "csh", "fish", "nu", "xsh",
                  "bat", "cmd", "ps1", "psm1", "yaml", "yml", "toml", "json", "json5", "jsonl", "sql",
                  "xml", "xsd", "proto", "graphql", "graphqls", "gram", "asdl", "inc", "def", "rc",
                  "ini", "cfg", "conf", "config", "properties", "plist", "manifest", "ldif", "po", "pot",
                  "cmake", "mk", "m4", "ac", "am", "gradle", "dockerfile", "csproj", "fsproj", "vbproj",
                  "vcxproj", "props", "targets", "proj", "sln", "slnx", "filters", "dbml", "DotSettings",
                  "pbxproj", "xcscheme", "xcworkspacedata", "xctestplan", "storyboard", "wprp",
                  "html", "htm", "css", "scss", "sass", "less", "styl", "sss", "pcss", "wxss",
                  "vue", "svelte", "astro", "ejs", "hbs", "j2", "jinja", "jinja2", "tmpl", "tpl",
                  "mustache", "jsp", "ftl", "ftlh", "pug", "ipynb", "sed")
         + ["**/" + name for name in (
             ".editorconfig", ".coveragerc", ".prettierrc", ".eslintrc", ".babelrc", ".browserslistrc",
             ".nvmrc", ".node-version", ".python-version", ".python-versions",
             ".go-version", ".sdkmanrc", ".env.example", ".env.sample", ".htaccess", ".clang-format", ".clang-tidy",
             ".cmake-format", "CNAME", "robots.txt", "_headers", "_redirects")]
         + ["**/*." + suffix + ".in" for suffix in ("h", "c", "py", "cmake", "pc", "yaml", "yml", "xml")],
         "Recognized implementation, template, build, schema, or configuration format; review relevance."),
)


def proposal(tool, *, rules=None, overrides=None, scope=None):
    draft = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": []}
    scope = scope if scope is not None else tool.workspace.binding["scope"]
    default_rules = rules is None
    rules = RULES if default_rules else rules
    if overrides is not None:
        inventory.validate(overrides, scope=scope, tooling=tool.workspace.tooling)
        draft["file_groups"] = deepcopy(overrides["file_groups"])
        if overrides.get("prune"):
            draft["prune"] = deepcopy(overrides["prune"])
        if overrides.get("group_selection"):
            draft["group_selection"] = deepcopy(overrides["group_selection"])
    names, directory_names, committed = None, None, False
    target = tool.workspace.binding.get("target_commit")
    if target:
        checkout = observe_checkout(tool.workspace.source)
        committed = bool(checkout.get("commit") and not checkout.get("dirty") and
                         (checkout["commit"] == target or scope != tool.workspace.binding["scope"]))
        # A committed live observation already supplies each path's Git spelling.
        if not committed:
            names = RepositoryNames(tool.workspace.source, committed_files({
                "repository": tool.workspace.binding["repository"], "repository_path": tool.workspace.source,
                "expected_commit": target, "paths": git_roots(scope)}))
            directories = {str(parent) for path in names.names for parent in Path(path).parents}
            directory_names = RepositoryNames(tool.workspace.source, directories)
    observed = inventory.observe(draft, repository=tool.workspace.source, scope=scope,
                                 model=tool.workspace.root, tooling=tool.workspace.tooling,
                                 directory_names=directory_names, committed=committed)
    grouped = defaultdict(list)
    for item in observed:
        # A clean committed proposal must remain usable in a fresh checkout.
        # Local and dirty drafts still describe the caller's working files.
        if item.get("committed") is False:
            continue
        path = (Path(directory_root(scope)) / item["path"]).as_posix()
        path = item.get("committed_path", path)
        if item["kind"] in {"directory", "unknown"} and directory_names is not None:
            path = directory_names.match(path) or path
        try:
            literal(path, scope, root=item["kind"] in {"directory", "unknown"})
        except ToolError as exc:
            draft["boundaries"].append({"path": path, "disposition": "unresolved", "reason": exc.detail})
            continue
        if item["kind"] in {"directory", "unknown"}:
            draft["boundaries"].append({"path": path, "disposition": "unresolved" if item.get("boundary") == "unreadable" else "excluded",
                                        "reason": item.get("detail", item.get("boundary", "Observed source boundary."))})
            continue
        kind = item["kind"]
        if names is not None and kind == "regular-file":
            path = names.match(path) or path
        # Keep authored selectors, including future matches. Generated exact paths
        # must not outrank the operator's broader rules during later expansion.
        chosen = select(draft["file_groups"], path, inventory.FIELDS)
        if chosen is not None:
            if "category" not in chosen:
                draft["boundaries"].append({"path": path, "disposition": "unresolved",
                    "reason": "Conflicting operator selectors require an explicit policy decision."})
            continue
        selected = Path(path).relative_to(directory_root(scope)).as_posix() if default_rules else path
        candidates = [r for r in rules if matches(r, selected)]
        if kind == "regular-file" and not item.get("boundary"):
            try:
                with open_member(tool.workspace.source, path) as stream:
                    header = stream.read(4096).lower()
                if any(marker in header for marker in (b"automatically generated", b"code generated", b"@generated")):
                    candidates.append(rule("generated-header", 60, "generated", "excluded", [], "Generated marker in the first 4096 bytes; review the generator and required questions."))
                if default_rules and header.startswith(b"#!"):
                    candidates.append(rule("script-shebang", 10, "production-source", "included", [],
                                           "Executable script shebang; review language and relevance."))
            except OSError:
                candidates = []
        if candidates:
            priority = max(r["priority"] for r in candidates)
            candidates = [r for r in candidates if r["priority"] == priority]
        decisions = {(r["category"], r["selection"]) for r in candidates}
        if len(decisions) == 1:
            category, selection = next(iter(decisions))
            basis = "Rules: " + ", ".join(sorted(r["id"] for r in candidates))
            reason = " ".join(sorted({r["reason"] for r in candidates}))
        else:
            category, selection = "uncertain", "unresolved"
            basis = "Conflicting rules: " + ", ".join(sorted(r["id"] for r in candidates)) if candidates else "No recognized convention."
            reason = "Supply an explicit classification and selection after examination."
        if kind != "regular-file" or item.get("boundary"):
            category, selection, basis, reason = "other", "excluded", "Observed filesystem boundary.", "Nonregular files and hard boundaries cannot supply source evidence."
        grouped[(kind, category, selection, basis, reason)].append(path)
    for (kind, category, selection, basis, reason), paths in sorted(grouped.items()):
        draft["file_groups"].append({"paths": sorted(paths), "kind": kind, "category": category,
                                    "selection": selection, "classification_basis": basis, "selection_reason": reason})
    inventory.validate(draft, scope=scope, tooling=tool.workspace.tooling)
    return draft


def propose(tool, output, *, replace=False, overrides=None, max_bytes=12000, limit=100, cursor=None, scope=None):
    scope = scope if scope is not None else tool.workspace.binding["scope"]
    output = Path(output)
    with record_destination(directory(output.parent), output.name) as (parent, target):
        if path_within(target, tool.workspace.root):
            raise ToolError("inventory.external-draft-required", "Select a draft outside managed model storage.")
        return _propose_at(tool, parent, target, replace, overrides, max_bytes, limit, cursor, scope)


def _propose_at(tool, parent, output, replace, overrides, max_bytes, limit, cursor, scope):
    if cursor:
        with regular_stream(parent, output.name) as stream:
            draft = load_yaml_bytes(bounded_file_read(stream))
        inventory.validate(draft, scope=scope, tooling=tool.workspace.tooling)
    else:
        if not replace:
            try:
                entry_stat(parent, output.name)
            except FileNotFoundError:
                pass
            else:
                raise ToolError("existing-result", "The draft exists; use --replace to replace it explicitly.")
        draft = proposal(tool, overrides=overrides, scope=scope)
    entries = [{"category": g["category"], "selection": g["selection"],
                "selectors": {name: len(g.get(name, [])) for name in ("paths", "directories", "globs")},
                "classification_basis": g["classification_basis"], "selection_reason": g["selection_reason"]}
               for g in draft["file_groups"]]
    entries.extend({"path": p, "exception": g["classification_basis"]}
                   for g in draft["file_groups"] if g["selection"] == "unresolved" for p in g.get("paths", []))
    entries.extend({"path": b["path"], "exception": b["reason"]}
                   for b in draft["boundaries"] if b["disposition"] == "unresolved")
    result = page_entries(entries, query=[str(output), scope, draft], operation="inventory.propose",
        context={"policy_path": str(output), "draft_written": True, "inventory_updated": False,
                 "enumeration_complete": False}, max_bytes=max_bytes, limit=limit, cursor=cursor)
    require_schema(result, "inventory-proposal", "workflow-tools")
    if not cursor:
        publish_record(parent, output, yaml_text(draft), replace=replace)
    return result


def add_command(commands):
    command = commands.add_parser("inventory", help="Propose source inventory classifications.").add_subparsers(dest="operation", required=True).add_parser("propose")
    command.add_argument("--source-root", type=Path, required=True)
    command.add_argument("--modeler-root", type=Path)
    command.add_argument("--model-directory", type=Path, help="Model directory for a source outside Git, or the registered directory of a clone.")
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--replace", action="store_true")
    command.add_argument("--overrides", type=Path)
    command.add_argument("--add-scope", type=Path, help="Draft a target policy for these additional responsibilities.")
    command.add_argument("--max-bytes", type=int, default=12000)
    command.add_argument("--limit", type=int, default=100)
    command.add_argument("--cursor")


def run(args):
    from .model_lifecycle.lifecycle import Lifecycle
    tool = Lifecycle(args.source_root, modeler_root=args.modeler_root, model_directory=args.model_directory)
    scope = tool.workspace.binding["scope"]
    if args.add_scope:
        scope, _ = extend(scope, read_scope_file(args.add_scope, tool.workspace.tooling))
    overrides = None
    if args.overrides is not None:
        overrides = load_yaml(selected_file(args.overrides))
        inventory.validate(overrides, scope=scope, tooling=tool.workspace.tooling)
    return propose(tool, args.output, replace=args.replace, overrides=overrides, scope=scope,
                   max_bytes=args.max_bytes, limit=args.limit, cursor=args.cursor)
