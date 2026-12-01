"""Compose captured system context, model definitions, and Facet decoding."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

from ..semantic_areas.resolution import resolve_model_definition
from ..corpus_markdown.structural_declarations import (
    LocatedDeclaration,
    decode_structural_declarations,
)
from ..corpus_markdown.structure import (
    ReferenceTarget,
    StructureError,
    SystemContext,
)
from ..diagnostics import diagnostic, document_location, ordered_diagnostics
from ..repository_files import TOOLING_REPOSITORY, AREA_REPOSITORY
from ..source_models import FileSelection, CapturedFile
from ..source_layouts import read_document, classify_path
from .contexts import ContextInventory, PreparedContext, read_context_inventory
from .context_nodes import check_node, context_records as declared_context_records


@dataclass(frozen=True)
class PreparedSources:
    declarations: tuple[LocatedDeclaration, ...]
    diagnostics: tuple[dict, ...]
    usable: bool
    declarations_complete: bool
    contexts: tuple[PreparedContext, ...] = ()


def prepare_checked_sources(
    repository: Path,
    payload: dict,
    *,
    corpus_files=None,
    area_models=None,
    area_bindings=None,
    definitions=None,
    context_layouts=None,
    context_inventory: ContextInventory | None = None,
):
    """Return usable declarations and aggregate independent structural failures.

    The caller has validated the source-fact envelope. Invalid context or model
    definitions stop the documents they govern; other selected systems continue.
    Each selected area requires a captured manifest binding for its profile and
    templates. Missing bindings are selection errors, not profile failures.
    """
    errors = []
    documents = {
        (d["source"]["repository"], d["source"]["path"]): d
        for d in payload["documents"]
    }
    selected = (
        {
            key
            for key in documents
            if key[0] not in {TOOLING_REPOSITORY, AREA_REPOSITORY}
            and dict(repository=key[0], path=key[1])
            not in payload["inputs"]["registries"]
        }
        if corpus_files is None
        else {(s.repository, s.path) for s in corpus_files}
    )
    prepared_definitions = definitions
    definitions = {}
    selected_releases = {
        area["id"]: area["version"] for area in payload["inputs"]["areas"]
    }
    for area in payload["inputs"]["areas"]:
        area_binding = (area_bindings or {}).get(area["id"])
        if area_binding is None:
            errors.append(diagnostic(
                "corpus.area-selection-invalid",
                f"Selected area {area['id']} requires a captured area_bindings entry for its manifest, profile, and templates.",
                subject=area["id"],
                location={**area["manifest"], "span": {
                    "start": {"line": 1, "column": 1},
                    "end": {"line": 1, "column": 1},
                }},
            ))
            continue
        model_path = str(
            PurePosixPath(area["manifest"]["path"]).parent / area_binding.definition["model"]["path"]
        )
        binding = (area_models or {}).get(area["id"])
        key = (
            (binding.repository, binding.path)
            if binding
            else (area["manifest"]["repository"], model_path)
        )
        document = documents.get(key)
        if document is None:
            errors.append(
                diagnostic(
                    "corpus.model-definition-invalid",
                    f"Selected model {model_path} is not captured.",
                    subject=area["id"],
                    location={"repository": key[0], "path": key[1], "span": {
                        "start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1},
                    }},
                )
            )
            continue
        model, _, failures = (
            prepared_definitions.resolve(area["id"], document)
            if prepared_definitions is not None
            else resolve_model_definition(
                document,
                tooling_root=repository,
                area_id=area["id"],
                version=area["version"],
                area=area_binding,
                documents=documents,
            )
        )
        errors.extend(failures)
        if model:
            definitions[area["id"]] = model

    contexts, nodes, targets, locations, dependencies, roles = [], {}, {}, {}, {}, {}
    context_records, node_contexts, role_contexts = [], {}, {}
    candidates, collisions = {}, set()
    if context_inventory is None:
        captures = {
            FileSelection(**item["source"]): CapturedFile(
                FileSelection(**item["source"]), item["text"].encode("utf-8")
            ) for item in payload.get("metadata", [])
        }
        context_inventory = read_context_inventory(
            repository, captures,
            (FileSelection(**binding) for binding in payload["inputs"].get("systems", [])),
            layouts=context_layouts,
        )
    errors.extend(context_inventory.diagnostics)
    for prepared_context in context_inventory.contexts:
        if not prepared_context.members_usable:
            continue
        binding = prepared_context.source.binding()
        value, layout = prepared_context.value, prepared_context.layout
        origin = document_location(prepared_context.source)
        try:
            root = str(PurePosixPath(binding["path"]).parent)
            if any(
                c.repository == binding["repository"]
                and (
                    PurePosixPath(root).is_relative_to(c.root)
                    or PurePosixPath(c.root).is_relative_to(root)
                )
                for c in contexts
            ):
                raise ValueError(
                    "Selected system roots in one repository must not overlap."
                )
            context = SystemContext(
                binding["repository"], root, value["namespace"], targets, dependencies, layout
            )
            records = list(declared_context_records(value))
            local_roles = {}
            for document in value["documents"]:
                path = document["path"]
                if (
                    not path.endswith(".md")
                    or path.startswith("/")
                    or any(part in {"", ".", ".."} for part in path.split("/"))
                ):
                    raise ValueError(
                        "Supporting and navigation paths must be canonical Markdown paths beneath the system root."
                    )
                member = classify_path(layout, path)
                captures = member.get("captures", {}) if member else {}
                if (
                    member and member.get("entity") == "facet"
                    and f"area:{captures['perspective']}" in definitions
                    and f"{captures['perspective']}:{captures['facet_kind']}"
                    in definitions[f"area:{captures['perspective']}"].facets
                ):
                    raise ValueError(
                        "A registered Facet path cannot be assigned a supporting or navigation role."
                    )
                role_key = (binding["repository"], str(PurePosixPath(root) / path))
                if role_key in local_roles:
                    raise ValueError(
                        "Select one role per supporting or navigation document."
                    )
                local_roles[role_key] = document["role"]
            contexts.append(context)
            context_records.append((context, value, origin))
            roles.update(local_roles)
            role_contexts.update({key: context for key in local_roles})
            for pointer, node in records:
                location = prepared_context.locations.get(pointer, origin)
                candidates.setdefault(node["id"], []).append((context, value["system"], node, location))
        except (ValueError, TypeError, yaml.YAMLError, RecursionError) as exc:
            errors.append(
                diagnostic("corpus.context-invalid", str(exc)[:512], location=origin)
            )
    # Inventory every declaration before resolving any identity. A collision
    # removes all candidates, while each root's unrelated records remain usable.
    for identity, records in sorted(candidates.items()):
        if len(records) > 1:
            collisions.add(identity)
            errors.extend(diagnostic(
                "corpus.declaration-duplicate",
                f"Identity {identity} is declared more than once in the selected corpus.",
                subject=identity, location=location,
            ) for _, _, _, location in records)
            continue
        context, system, node, location = records[0]
        nodes[identity] = node
        node_contexts[identity] = (context, system)
        locations[identity] = location
        perspective = identity if node["node_kind"] == "perspective" else None
        targets[identity] = ReferenceTarget(node["node_kind"], perspective, node_kind=node["node_kind"])
    # Validate the shared inventory to a fixed point: rejecting a root removes
    # its records, which may invalidate another root's shared prerequisites.
    while True:
        invalid_nodes = set()
        for identity, node in nodes.items():
            context, system = node_contexts[identity]
            try:
                check_node(node, context, system, selected_releases, nodes)
            except (ValueError, TypeError) as exc:
                errors.append(
                    diagnostic(
                        "corpus.context-invalid",
                        str(exc)[:512],
                        location=locations[identity],
                    )
                )
                invalid_nodes.add(identity)
        for identity in invalid_nodes:
            nodes.pop(identity)
            targets.pop(identity)
            locations.pop(identity)
            node_contexts.pop(identity)
        namespaces, usable_records, rejected = {}, [], set()
        for context, value, origin in context_records:
            system = nodes.get(value["system"])
            message = None
            if (
                system is None
                or system["node_kind"] != "modeled-system"
                or value["source_binding"]["repository"] not in system["content"]["repositories"]
            ):
                message = "The selected Modeled System must be declared and include its bound source repository."
            elif (
                context.namespace in namespaces
                and namespaces[context.namespace] != value["system"]
            ):
                message = "A system namespace must identify one Modeled System across selected repositories."
            if message:
                errors.append(
                    diagnostic("corpus.context-invalid", message, location=origin)
                )
                rejected.add(id(context))
            else:
                namespaces[context.namespace] = value["system"]
                usable_records.append((context, value, origin))
        for identity, (context, _) in list(node_contexts.items()):
            if id(context) in rejected:
                nodes.pop(identity)
                targets.pop(identity)
                locations.pop(identity)
                node_contexts.pop(identity)
        for key, context in list(role_contexts.items()):
            if id(context) in rejected:
                roles.pop(key)
                role_contexts.pop(key)
        context_records = usable_records
        if not invalid_nodes and not rejected:
            break
    contexts = [context for context, _, _ in context_records]
    selected_contexts = {
        FileSelection(**binding)
        for binding in payload["inputs"].get("systems", [])
    }
    if not contexts and not selected_contexts:
        errors.append(
            diagnostic(
                "corpus.context-invalid",
                "Select a captured corpus-context.yaml for each system root.",
            )
        )
    for identity, node in nodes.items():
        if node["node_kind"] != "perspective":
            continue
        counts = Counter(d["target"] for d in node["content"]["depends_on"])
        accepted = set()
        for dep in node["content"]["depends_on"]:
            target = nodes.get(dep["target"])
            if (
                counts[dep["target"]] != 1
                or dep["target"] == identity
                or target is None
                or target["node_kind"] != "perspective"
            ):
                errors.append(
                    diagnostic(
                        "corpus.context-invalid",
                        f"Perspective {identity} requires one distinct selected Perspective {dep['target']}.",
                        location=locations[identity],
                    )
                )
            else:
                accepted.add(dep["target"])
        dependencies[identity] = frozenset(accepted)
    pending = dict(dependencies)
    while pending:
        leaves = {
            identity
            for identity, deps in pending.items()
            if not deps.intersection(pending)
        }
        if not leaves:
            errors.extend(
                diagnostic(
                    "corpus.context-invalid",
                    "Perspective dependencies contain a cycle: "
                    + ", ".join(sorted(pending))
                    + ".",
                    subject=identity,
                    location=locations[identity],
                )
                for identity in sorted(pending)
            )
            # Edges remaining in this cycle-dependent subgraph cannot authorize
            # references. Dependencies already removed as leaves remain usable.
            for identity in pending:
                dependencies[identity] -= pending.keys()
            break
        pending = {
            identity: deps
            for identity, deps in pending.items()
            if identity not in leaves
        }

    governed = []
    for key in sorted(selected):
        document = documents.get(key)
        if document is None or key in roles:
            continue
        context = next(
            (
                c
                for c in contexts
                if key[0] == c.repository
                and PurePosixPath(key[1]).is_relative_to(c.root)
            ),
            None,
        )
        origin = {
            **document["source"],
            "span": {
                "start": {"line": 1, "column": 1},
                "end": {"line": 1, "column": 1},
            },
        }
        try:
            if context is None:
                # A selected root already has a located prerequisite diagnostic.
                # Its documents cannot supply independent structural findings.
                if any(FileSelection(*key).is_within_system(binding)
                       for binding in selected_contexts):
                    continue
                raise StructureError(
                    "corpus.context-invalid",
                    "This corpus document has no usable selected system context.",
                )
            facet, kind, perspective = context.facet_address(key[1])
            model = definitions.get("area:" + kind.split(":")[0])
            if perspective not in nodes or model is None:
                raise StructureError(
                    "corpus.area-selection-invalid",
                    "The Facet requires a selected Perspective and usable Semantic Model.",
                )
            if kind not in model.facets:
                raise StructureError(
                    "corpus.kind-unregistered",
                    f"Facet kind {kind} is not registered in the selected model.",
                )
            additions = {
                facet: ReferenceTarget(kind, perspective, *key, node_kind="facet")
            }
            inspection = read_document(model.layout["markdown"]["facet"], document)
            for record in inspection["records"]:
                name = record["name"]
                if record["entity"] == "aspect" and name in model.facets[kind]:
                    additions[f"{facet}:{name}"] = ReferenceTarget(
                        f"{kind}:{name}", perspective, *key, name, "aspect")
            for identity, target in additions.items():
                if identity in targets or identity in collisions:
                    collisions.add(identity)
                    targets.pop(identity, None)
                    errors.append(
                        diagnostic(
                            "corpus.declaration-duplicate",
                            f"Identity {identity} is declared more than once in the selected corpus.",
                            location=origin,
                        )
                    )
                else:
                    targets[identity] = target
            governed.append((document, context, model, inspection))
        except StructureError as exc:
            errors.append(diagnostic(exc.code, str(exc), location=origin))
    declarations = [
        LocatedDeclaration({"form": "node", **node}, locations[identity], None)
        for identity, node in sorted(nodes.items())
        if identity not in collisions
    ]
    for document, context, model, inspection in governed:
        found, failures = decode_structural_declarations(
            document, context=context, model=model, inspection=inspection
        )
        declarations.extend(d for d in found if d.value["id"] not in collisions)
        errors.extend(failures)
    # Inventoried headings permit forward references; invalid target content must
    # not leave apparently resolved references in an otherwise usable result.
    declared = {d.value["id"] for d in declarations}
    for declaration in declarations:
        for pointer, identity in _references(declaration.value):
            if identity not in declared:
                errors.append(
                    diagnostic(
                        "corpus.reference-unresolved",
                        f"Reference target {identity} has no valid declaration.",
                        pointer=pointer,
                        location=declaration.location_for(pointer),
                    )
                )
    return PreparedSources(tuple(declarations), tuple(ordered_diagnostics(errors)),
                           True, not errors, context_inventory.contexts)


def _references(value, pointer=""):
    if isinstance(value, dict):
        if set(value) == {"$ref"}:
            yield pointer, value["$ref"]
        else:
            for key, item in value.items():
                if (
                    not pointer
                    and key == "evidence"
                    and value.get("form") in {"aspect", "relationship"}
                ):
                    yield from (
                        (pointer + "/evidence/" + str(i), identity)
                        for i, identity in enumerate(item)
                    )
                elif (
                    not pointer
                    and key in {"source", "target"}
                    and value.get("form") == "relationship"
                ):
                    yield pointer + "/" + key, item
                else:
                    escaped = key.replace("~", "~0").replace("/", "~1")
                    yield from _references(item, pointer + "/" + escaped)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _references(item, pointer + "/" + str(index))
