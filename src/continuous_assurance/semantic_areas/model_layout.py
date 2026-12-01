"""Interpret layout records as Semantic Model kind and predicate definitions.

The selected grammar owns headings, tables and columns. This reader owns kind
identity, ownership and endpoint meaning, preserving each authored row location.
"""

import re
from pathlib import Path

from ..diagnostics import diagnostic
from ..repository_files import ToolingConfigurationError
from ..source_layouts import load_layout, read_document
from ..source_layouts.definitions import table_variants
from ..source_layouts.results import located_diagnostics
from ..source_markdown.structure import column_name, scalar_cell
from .models import AspectDefinition, FacetKindDefinition, PredicateDefinition
from .names import SLUG, endpoint_node_kind
from .decoder_layout import validate_decoder_layout


def _endpoint_kinds(value):
    """Read explicit alternatives while retaining one node family per side."""
    kinds = tuple(scalar_cell(item) for item in value.split(","))
    if len(kinds) != len(set(kinds)):
        raise ValueError("kinds must be distinct.")
    families = {endpoint_node_kind(kind) for kind in kinds}
    if len(families) != 1:
        raise ValueError("kinds must all be Facet kinds or all be Aspect kinds.")
    return kinds


def area_layout(layout=None, *, tooling_root=None):
    """Supply the current grammar to standalone definition operations.

    Production callers pass the definition selected from a captured manifest.
    Standalone operations must supply a layout or an explicit tooling root.
    Installed packages cannot discover external contracts from their module path.
    """
    if not layout:
        if tooling_root is None:
            raise ToolingConfigurationError("Supply a selected Semantic Area Layout or an explicit tooling_root.")
        root = Path(tooling_root)
        layout = load_layout(root, root / "contracts/continuous-assurance/semantic-area-layout-labels.yaml")
    validate_decoder_layout(layout)
    return layout


def _rejected_kind_ids(document, grammar, inspection, area):
    """Retain readable identities from rows rejected before semantic decoding.

    Only a located row fault with an unambiguous identity column can establish
    this prerequisite. Missing or malformed identities remain unknown endpoints.
    """
    rules = {rule["id"]: rule for rule in grammar["rules"]
             if rule.get("entity") in {"facet-kind", "aspect-kind"} and rule["read"]["kind"] == "table"}
    rows = {row["span"]["start"]["line"]: (table, row)
            for table in document["facts"] if table["kind"] == "table" for row in table["rows"]}
    rejected = {"facet-kind": set(), "aspect-kind": set()}
    for fault in inspection["diagnostics"]:
        rule = rules.get(fault.get("rule"))
        if rule is None or fault["code"] not in {"layout.value-invalid", "layout.identity-invalid"}:
            continue
        pair = rows.get(fault["line"])
        if pair is None:
            continue
        table, row = pair
        labels = [column_name(column["text"]) for column in table["columns"]]
        if len(labels) != len(set(labels)) or len(row["cells"]) != len(labels):
            continue
        read = rule["read"]
        identity_column = next(i for i, column in enumerate(read["columns"]) if column["field"] == "id")
        identity_labels = {variant[identity_column] for variant in table_variants(read)}
        positions = [i for i, label in enumerate(labels) if label in identity_labels]
        if len(positions) != 1:
            continue
        identity = scalar_cell(row["cells"][positions[0]]["text"])
        suffix = SLUG if rule["entity"] == "facet-kind" else f"{SLUG}:{SLUG}"
        if re.fullmatch(rf"{re.escape(area)}:{suffix}", identity):
            rejected[rule["entity"]].add(identity)
    return rejected["facet-kind"], rejected["aspect-kind"]


def read_model_layout(document, *, area_id, layout=None, inspection=None):
    layout = area_layout(layout)
    result = inspection if inspection is not None else read_document(layout["markdown"]["model"], document)
    relevant = {**result, "diagnostics": [f for f in result["diagnostics"] if not f.get("rule", "").startswith("value-")]}
    errors = located_diagnostics(relevant, document["source"]["repository"], "corpus.model-definition-invalid", document=document)
    facets, facet_kinds, predicates, aspects, bindings = {}, {}, {}, {}, {}
    predicates_by_label = {}
    area = area_id.removeprefix("area:")
    rejected_facets, rejected_aspects = _rejected_kind_ids(document, layout["markdown"]["model"], result, area)
    facet_identity = rf"{re.escape(area)}:{SLUG}"
    aspect_identity = rf"{facet_identity}:{SLUG}"

    def location(record):
        return {**document["source"], "span": record["span"]}

    def error(message, record, field=None):
        errors.append(diagnostic("corpus.model-definition-invalid", message, location={
            **document["source"], "span": record.get("field_spans", {}).get(field, record["span"])}))

    for record in result["records"]:
        if record["entity"] != "facet-kind":
            continue
        data = record["data"]
        identity = data["id"]
        if not re.fullmatch(facet_identity, identity) or identity in facets:
            error("Facet definitions require unique area-qualified kind identities.", record)
            if re.fullmatch(facet_identity, identity):
                rejected_facets.add(identity)
            continue
        facets[identity] = {}
        bindings[record["line"]] = identity
        facet_kinds[identity] = FacetKindDefinition(
            data.get("label") or data["section"], data["concern"], data["boundary"], location(record), data["section"])
    for record in result["records"]:
        if record["entity"] != "aspect-kind":
            continue
        data = record["data"]
        identity = data["id"]
        facet = bindings.get(record.get("binding", {}).get("line"))
        if facet is None:
            if re.fullmatch(aspect_identity, identity):
                rejected_aspects.add(identity)
            continue
        if not re.fullmatch(rf"{re.escape(facet)}:{SLUG}", identity) or identity in aspects or identity.endswith(":relationships"):
            error("Aspect inventories require distinct qualified kinds, meaning, and multiplicity.", record)
            if re.fullmatch(aspect_identity, identity):
                rejected_aspects.add(identity)
            continue
        aspects[identity] = facets[facet][identity.rsplit(":", 1)[1]] = AspectDefinition(
            {}, description=data["meaning"], multiplicity=data["multiplicity"], location=location(record))
    for record in result["records"]:
        if record["entity"] != "predicate":
            continue
        data = record["data"]
        identity = data["id"]
        if not re.fullmatch(rf"{re.escape(area)}:{SLUG}", identity) or identity in predicates:
            error("Predicate definitions require unique area-qualified names.", record)
            continue
        before = len(errors)
        endpoints = {}
        unusable_endpoint = False
        for side in ("source", "target"):
            try:
                endpoints[side] = _endpoint_kinds(data[side + "_kind"])
            except ValueError as exc:
                error(f"{side.title()} endpoint {exc}", record, side + "_kind")
                continue
            for endpoint in endpoints[side]:
                if (endpoint in rejected_facets or endpoint in rejected_aspects
                    or endpoint_node_kind(endpoint) == "aspect" and endpoint.rsplit(":", 1)[0] in rejected_facets):
                    unusable_endpoint = True
                    continue
                if endpoint.startswith(area + ":") and endpoint not in aspects and endpoint not in facets:
                    error(f"{side.title()} kind {endpoint!r} is not registered in this model.", record, side + "_kind")
        if unusable_endpoint or len(errors) != before:
            continue
        label = data.get("label")
        if label:
            matching = predicates_by_label.setdefault(" ".join(label.split()), [])
            for previous, sources, targets in matching:
                source = next((kind for kind in endpoints["source"] if kind in sources), None)
                target = next((kind for kind in endpoints["target"] if kind in targets), None)
                if source and target:
                    error(f"Predicates {previous} and {identity} share label {label!r} from {source} to {target}.",
                          record, "label")
            matching.append((identity, set(endpoints["source"]), set(endpoints["target"])))
        predicates[identity] = PredicateDefinition(endpoints["source"], endpoints["target"], data["meaning"],
            data["cardinality"], data["scope"] != "same-perspective", data["scope"] == "cross-repository",
            data["cycles"], location(record), label=label)
    return facets, predicates, facet_kinds, errors
