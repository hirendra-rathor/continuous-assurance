"""Validate structural fields and retain their authored reference locations."""

from copy import deepcopy
from pathlib import Path

from ..contract_validation.schemas import schema_validator
from ..diagnostics import diagnostic
from .references import NodeReference


class StructuralEdges:
    """One compilation's edge builder; schema acquisition is independent of size."""

    def __init__(self, tooling_root: Path):
        self.edges: list[dict] = []
        self.references: list[NodeReference] = []
        self.errors: list[dict] = []
        self._seen: set[tuple[str, str, str]] = set()
        self._validator = schema_validator(
            tooling_root, "graph-facts", definition="structuralEdge"
        )

    def reject(self, node, pointer, message=None):
        self.errors.append(
            diagnostic(
                "corpus.structural-field-invalid",
                message
                or "The declared structural field must supply complete identities and dependencies appropriate to the declaring node kind without coercion.",
                subject=node["id"],
                location=node["location"],
                pointer=pointer,
            )
        )

    def add(
        self,
        node,
        predicate,
        target,
        pointer,
        *,
        reverse=False,
        accepts=None,
        reference_pointer=None,
    ):
        value = {
            "predicate": predicate,
            "source": target if reverse else node["id"],
            "target": node["id"] if reverse else target,
            "origin": deepcopy(node["location"]),
        }
        if predicate == "depends-on" and node["node_kind"] == "semantic-area":
            value["accepts"] = accepts
        if not self._validator.is_valid(value):
            self.reject(node, pointer)
            return
        key = (value["predicate"], value["source"], value["target"])
        if key in self._seen:
            self.reject(
                node,
                pointer,
                f"Structural field repeats the {predicate} edge from {value['source']} to {value['target']}.",
            )
            return
        self._seen.add(key)
        self.edges.append(value)
        self.references.append(
            NodeReference(
                target, node["id"], node["location"], reference_pointer or pointer
            )
        )

    def dependencies(self, node, values, pointer):
        """Keep pointers in the owning manifest or node, including its target field."""
        if not isinstance(values, list):
            self.reject(node, pointer)
            return
        for index, dependency in enumerate(values):
            item_pointer = f"{pointer}/{index}"
            fields = {"target", "accepts"} if node["node_kind"] == "semantic-area" else {"target"}
            if not isinstance(dependency, dict) or set(dependency) != fields:
                self.reject(node, item_pointer)
            else:
                self.add(
                    node,
                    "depends-on",
                    dependency["target"],
                    item_pointer,
                    accepts=dependency.get("accepts"),
                    reference_pointer=item_pointer + "/target",
                )

    def from_node(self, node):
        kind, content = node["node_kind"], node["content"]
        if kind in ("facet", "aspect"):
            self.add(node, "contains", node["owner"], "/owner", reverse=True)
        elif "owner" in node:
            # Context ownership has no universal containment extraction rule.
            self.references.append(
                NodeReference(node["owner"], node["id"], node["location"], "/owner")
            )
        if kind == "aspect":
            for index, target in enumerate(node["evidence"]):
                self.add(node, "grounded-by", target, f"/evidence/{index}")
        if kind == "modeled-system" and "repositories" in content:
            if not isinstance(content["repositories"], list):
                self.reject(node, "/content/repositories")
            else:
                for index, target in enumerate(content["repositories"]):
                    self.add(
                        node,
                        "provides-source-for",
                        target,
                        f"/content/repositories/{index}",
                        reverse=True,
                    )
        if kind == "perspective":
            for field, predicate in (
                ("system", "models"),
                ("semantic_area", "applies"),
            ):
                if field in content:
                    self.add(node, predicate, content[field], "/content/" + field)
            if "depends_on" in content:
                self.dependencies(node, content["depends_on"], "/content/depends_on")
