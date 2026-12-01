"""Resolve identities without selecting a winner or checking area semantics."""

from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass

from ..diagnostics import diagnostic
from ..contract_validation.corpus.content_references import reference_fields


@dataclass(frozen=True)
class NodeReference:
    target: str
    subject: str
    location: dict
    pointer: str


def project_content_references(declaration):
    """Expose explicit typed references with their authored field locations."""
    for pointer, target in reference_fields(declaration.value["content"]):
        yield {"source": declaration.value["id"], "target": target,
               "pointer": pointer, "location": deepcopy(declaration.location_for(pointer))}


def resolve_references(
    nodes: list[dict],
    claims: list[dict],
    edges: list[dict],
    registries: list[dict],
    structural_references: list[NodeReference],
    content_references: list[dict],
    *,
    unavailable_registry_scopes: set[tuple[str, str]],
) -> list[dict]:
    errors = []
    identities, registry_index = defaultdict(list), defaultdict(list)
    for node in nodes:
        identities[node["id"]].append(node)
    for claim in claims:
        identities[claim["id"]].append(claim)
    for identity, declarations in identities.items():
        if len(declarations) > 1:
            for record in declarations:
                errors.append(
                    diagnostic(
                        "corpus.node-declaration-duplicate"
                        if "node_kind" in record
                        else "corpus.claim-identity-duplicate",
                        f"Identity {identity} has {len(declarations)} declarations; no declaration takes precedence.",
                        subject=identity,
                        location=record["location"],
                    )
                )
    for record in registries:
        registry_index[record["category"], record["id"]].append(record)
    for (category, identity), definitions in registry_index.items():
        if len(definitions) != 1:
            for definition in definitions:
                errors.append(
                    diagnostic(
                        "corpus.registry-definition-invalid",
                        f"Registry {category} {identity} is ambiguous.",
                        subject=identity,
                        location=definition["location"],
                    )
                )

    def registered(category, identity, record, pointer):
        # Node kinds use the universal declaration convention. Predicates may
        # be universal or area-qualified; other classifications belong to areas.
        scope = (
            identity.split(":", 1)[0]
            if category != "node-kind" and ":" in identity
            else ""
        )
        if (category, scope) in unavailable_registry_scopes:
            # The governing model already failed. Its missing projection is
            # not evidence that this particular authored kind is undeclared.
            return
        if len(registry_index[category, identity]) != 1:
            errors.append(
                diagnostic(
                    "corpus.kind-unregistered",
                    f"{category} {identity} requires one governing registration.",
                    subject=record.get("id", record.get("source")),
                    location=record.get("location", record.get("origin")),
                    pointer=pointer,
                )
            )

    def reference(target, record, pointer):
        declarations = identities[target]
        if len(declarations) != 1 or "node_kind" not in declarations[0]:
            nodes = sum("node_kind" in declaration for declaration in declarations)
            reason = (
                "resolves to a Relationship Claim; a node is required"
                if len(declarations) == 1
                else f"has {nodes} node declarations among {len(declarations)} declarations; one unambiguous node is required"
            )
            errors.append(
                diagnostic(
                    "corpus.reference-unresolved",
                    f"Reference {target} {reason}.",
                    subject=record.get("id", record.get("source")),
                    location=record.get("location", record.get("origin")),
                    pointer=pointer,
                )
            )

    for node in nodes:
        registered("node-kind", node["node_kind"], node, "/node_kind")
        for field, category in (
            ("facet_kind", "facet-kind"),
            ("aspect_kind", "aspect-kind"),
        ):
            if field in node:
                registered(category, node[field], node, "/" + field)
    for item in content_references:
        reference(item["target"], {"id": item["source"], "location": item["location"]},
                  item["pointer"] + "/$ref")
    for claim in claims:
        registered("predicate", claim["predicate"], claim, "/predicate")
        for field in ("source", "target"):
            reference(claim[field], claim, "/" + field)
        for i, target in enumerate(claim["evidence"]):
            reference(target, claim, f"/evidence/{i}")
    for edge in edges:
        registered("predicate", edge["predicate"], edge, "/predicate")
    for structural_reference in structural_references:
        reference(
            structural_reference.target,
            {"id": structural_reference.subject, "location": structural_reference.location},
            structural_reference.pointer,
        )
    # A registered predicate's endpoint definitions are themselves references to
    # registry identities, not corpus nodes. Cross-area definitions resolve here.
    for record in registries:
        for field, category in (
            ("source_facet_kinds", "facet-kind"),
            ("target_facet_kinds", "facet-kind"),
            ("source_aspect_kinds", "aspect-kind"),
            ("target_aspect_kinds", "aspect-kind"),
        ):
            for i, identity in enumerate(record.get(field, [])):
                registered(category, identity, record, f"/{field}/{i}")
    return errors
