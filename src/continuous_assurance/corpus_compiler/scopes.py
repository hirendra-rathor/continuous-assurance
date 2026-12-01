"""Record compilation coverage for declared Perspectives and their source files."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from ..corpus_preparation.contexts import read_context_inventory
from ..contract_validation.repository.semantic_area import manifest_members
from ..source_models import FileSelection
from ..repository_files import AREA_REPOSITORY
from ..source_layouts import classify_path


@dataclass(frozen=True)
class PerspectiveCompilation:
    perspective: str
    dependencies: tuple[str, ...]
    files: tuple[FileSelection, ...]
    source_complete: bool
    complete: bool
    diagnostics: tuple[dict, ...]


def _path_perspective(layout, path):
    # An invalid leaf does not erase its enclosing Perspective directory.
    for prefix in (path, *path.parents):
        member = classify_path(layout, prefix.as_posix())
        if member is not None:
            return member["captures"].get("perspective")
    return None


class SpanIndex:
    """A balanced interval tree prunes disjoint source spans, including nesting."""

    def __init__(self, spans):
        spans.sort()

        def build(first, last):
            if first == last:
                return None
            middle = (first + last) // 2
            start, end, owner = spans[middle]
            left, right = build(first, middle), build(middle + 1, last)
            maximum = max(end, left[3] if left else end, right[3] if right else end)
            return start, end, owner, maximum, left, right

        self.root = build(0, len(spans))

    def _owners(self, node, position):
        if node is None or node[3] <= position:
            return
        start, end, owner, _, left, right = node
        yield from self._owners(left, position)
        if start <= position:
            if position < end:
                yield owner
            yield from self._owners(right, position)

    def owners(self, position):
        return set(self._owners(self.root, position))


class ScopedFindings:
    """Classify each finding once; merge by original position to preserve order."""

    def __init__(self, index, diagnostics):
        self.diagnostics = tuple(diagnostics)
        self.positions = defaultdict(list)
        for position, finding in enumerate(self.diagnostics):
            for owner in index.owners(finding):
                self.positions[owner].append(position)

    def for_owners(self, owners):
        positions = {position for owner in owners for position in self.positions.get(owner, ())}
        return tuple(self.diagnostics[position] for position in sorted(positions))


class ScopeIndex:
    """Attribute findings using declared context spans and structural file paths.

    A finding with no attributable source or subject affects every Perspective.
    Findings on shared context and tooling resources remain shared prerequisites.
    """

    def __init__(self, loaded, tooling_root, *, contexts=None):
        self.perspectives = {}
        self.spans = []
        self.assets = {}
        # Captured selection identifies roots even when their context cannot be
        # interpreted. Their failures must not contaminate independent systems.
        self.systems = set(loaded.systems)
        self.registries = set(loaded.registries) | {
            binding for pair in loaded.registry_bindings for binding in pair
        }
        if contexts is None:
            contexts = read_context_inventory(
                tooling_root, {capture.source: capture for capture in loaded.files},
                loaded.systems, layouts=dict(loaded.layouts),
            ).contexts
        self.roots = tuple(contexts)
        self.namespace_owners = {}
        perspective_areas, dependencies = {}, {}
        for context in self.roots:
            for index, perspective in enumerate(context.value.get("perspective", [])):
                identity = perspective["id"]
                self.namespace_owners.setdefault(context.value["namespace"], set()).add(identity)
                perspective_areas.setdefault(identity, set()).add(perspective["semantic_area"])
                dependencies.setdefault(identity, set()).update(
                    dependency["target"] for dependency in perspective["depends_on"]
                )
                location = context.locations[f"/perspective/{index}"]
                start, end = location["span"]["start"], location["span"]["end"]
                self.spans.append((FileSelection(location["repository"], location["path"]),
                                   (start["line"], start["column"]),
                                   (end["line"], end["column"]), identity))
        # Colliding declarations cannot choose metadata by iteration order.
        # Their union retains every requested dependency for diagnostic scope;
        # missing graph declarations keep the ambiguous Perspective unavailable.
        self.perspectives = {
            identity: {"depends_on": [{"target": target} for target in sorted(targets)]}
            for identity, targets in sorted(dependencies.items())
        }
        # A rejected context cannot supply a namespace. Other schema-valid
        # contexts can still identify its repository as part of their system.
        repositories = {}
        for context in self.roots:
            for system in context.value.get("modeled_system", []):
                repositories.setdefault(system["id"], set()).update(system["repositories"])
        self.repository_owners = {}
        for context in self.roots:
            owners = self.namespace_owners.get(context.value["namespace"], set())
            for repository in repositories.get(context.value["system"], ()):
                self.repository_owners.setdefault(repository, set()).update(owners)
        self.uninterpreted_roots = self.systems - {context.source for context in self.roots}
        areas = {area.id: area for area in loaded.areas}
        self.known_areas = set(areas)
        self.area_owners = {}
        for identity, area_ids in perspective_areas.items():
            pending, visited = list(area_ids), set()
            while pending:
                area_id = pending.pop()
                if area_id in visited:
                    continue
                visited.add(area_id)
                self.area_owners.setdefault(area_id, set()).add(identity)
                if area_id in areas:
                    pending.extend(d["target"] for d in areas[area_id].definition.get("dependencies", []))
        # Declared member paths still identify owners when capture fails.
        for area in loaded.areas:
            owners = self.area_owners.get(area.id, set())
            for binding in (area.manifest,
                            *(member for _, member in area.members)):
                self.assets.setdefault(binding, set()).update(owners)
            if area.definition:
                package = PurePosixPath(area.manifest.path).parent
                for role, member, _ in manifest_members(area.definition):
                    root = package.parent if role == "shared_profile" else package
                    binding = FileSelection(area.manifest.repository, str(root / member["path"]))
                    self.assets.setdefault(binding, set()).update(owners)

        self._perspective_trie = {}
        for identity in self.perspectives:
            branch = self._perspective_trie
            for part in identity.split(":"):
                branch = branch.setdefault(part, {})
            branch[None] = identity
        self._spans_by_file = {}
        for binding, start, end, owner in self.spans:
            self._spans_by_file.setdefault(binding, []).append((start, end, owner))
        self._span_trees = {
            binding: SpanIndex(spans) for binding, spans in self._spans_by_file.items()
        }

    def _span_owners(self, binding, position):
        tree = self._span_trees.get(binding)
        return tree.owners(position) if tree is not None else set()

    def partition(self, diagnostics):
        return ScopedFindings(self, diagnostics)

    def owners(self, finding):
        subject = finding.get("subject", "")
        if subject in self.known_areas or subject in self.area_owners:
            return self.area_owners.get(subject, set())
        subjects = set()
        branch = self._perspective_trie
        for part in subject.split(":"):
            branch = branch.get(part)
            if branch is None:
                break
            if None in branch:
                subjects.add(branch[None])
        subjects.update(self.area_owners.get(subject, set()))
        location = finding.get("location")
        if location:
            binding = FileSelection(location["repository"], location["path"])
            if binding in self.assets:
                return subjects | self.assets[binding]
            if binding.repository == AREA_REPOSITORY:
                return subjects
            if binding in self.registries:
                return subjects or set(self.perspectives)
            start = location["span"]["start"]
            position = (start["line"], start["column"])
            spans = self._span_owners(binding, position)
            if spans:
                return subjects | spans
            if any(binding.is_within_system(root) for root in self.uninterpreted_roots):
                subjects.update(self.repository_owners.get(binding.repository, ()))
            local, paths = set(), set()
            for context in self.roots:
                if not binding.is_within_system(context.source):
                    continue
                namespace = context.value["namespace"]
                local.update(self.namespace_owners.get(namespace, set()))
                if context.layout is None:
                    continue
                relative = PurePosixPath(binding.path).relative_to(
                    PurePosixPath(context.source.path).parent
                )
                perspective = _path_perspective(context.layout, relative)
                if perspective is not None:
                    identity = f'{namespace}:{perspective}'
                    if identity in self.perspectives:
                        paths.add(identity)
            if paths or local:
                return subjects | (paths or local)
            if binding in self.systems or (
                binding.path.endswith(".md")
                and any(binding.is_within_system(context) for context in self.systems)
            ):
                return subjects
        return subjects or set(self.perspectives)

    def findings(self, diagnostics, perspective):
        return tuple(d for d in diagnostics if perspective in self.owners(d))

    def compilation(self, loaded, facts, graph, diagnostics, source_diagnostics):
        documents = {FileSelection(**d["source"]) for d in facts["documents"]}
        counts = Counter(n["id"] for n in graph["nodes"] if n["node_kind"] == "perspective")
        records = []
        files_by_owner = defaultdict(list)
        for source in loaded.corpus_files:
            for owner in self.owners({"location": {
                **source.binding(), "span": {"start": {"line": 1, "column": 1}}
            }}):
                files_by_owner[owner].append(source)
        findings = self.partition(diagnostics)
        source_findings = self.partition(source_diagnostics)
        for identity, perspective in sorted(self.perspectives.items()):
            files = tuple(files_by_owner[identity])
            faults = findings.for_owners((identity,))
            source_faults = source_findings.for_owners((identity,))
            # Every selected file must have parsed, and incomplete upstream
            # capture must carry attributable evidence before scopes can differ.
            source_complete = (set(files) <= documents and not source_faults
                               and (facts["complete"] or bool(source_diagnostics)))
            records.append(PerspectiveCompilation(
                identity, tuple(d["target"] for d in perspective["depends_on"]), files,
                source_complete, source_complete and counts[identity] == 1 and not faults, faults,
            ))
        return tuple(records)
