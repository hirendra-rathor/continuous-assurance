"""Check the structural outputs required by Facet and profile interpretation.

Generic layout validation checks the operation language. These consumer checks
reject grammars that cannot supply the decoder's rule roles or typed outputs,
before an authored document can be blamed for an incompatible definition.
"""

from ..source_layouts.definitions import LayoutDefinitionError


_FIELD_OUTPUTS = {
    "type": "scalar", "required": "boolean", "target": "scalar",
    "values": "scalar", "minimum": "integer", "content": "scalar",
}
_COLUMN_OUTPUTS = {key: value for key, value in _FIELD_OUTPUTS.items() if key != "content"}
_COLUMN_OUTPUTS["description"] = "text"
_CLAIM_OUTPUTS = {
    "key": "scalar", "source": "link", "predicate": "scalar", "target": "link",
    "context": "text", "conditions": "scalar", "evidence": "text",
}


def validate_decoder_layout(layout):
    """Require decoder roles without fixing source labels or heading levels."""
    grammars = layout.get("markdown", {})

    def reject(where, detail):
        raise LayoutDefinitionError(f"Semantic Area decoder requires {where}: {detail}.")

    def rules_for(name):
        if name not in grammars:
            reject(name, "a Markdown grammar")
        return {rule["id"]: rule for rule in grammars[name]["rules"]}

    def rule(rules, grammar, identity, kind, entity, within):
        found = rules.get(identity)
        where = f"{grammar}.{identity}"
        if found is None:
            reject(where, "the named rule")
        if found.get("entity") != entity or found.get("within") != within:
            reject(where, f"entity {entity!r} within {within!r}")
        read = found["read"]
        if read["kind"] != kind or (kind == "table" and read["emit"] != "rows"):
            reject(where, f"{kind} output" + (" emitted as rows" if kind == "table" else ""))
        return read

    def outputs(where, specs, expected, required=()):
        actual = {spec["field"]: spec for spec in specs}
        if missing := set(required) - actual.keys():
            reject(where, f"output fields {sorted(missing)}")
        for name, spec in actual.items():
            if name not in expected or spec["decode"] != expected[name]:
                reject(where, f"supported output fields and decoders {expected}")
        for name in required:
            if not actual[name].get("required"):
                reject(where, f"required output field {name!r}")

    facet = rules_for("facet")
    for identity, entity, within in (
        ("facet", "facet", None), ("aspects", "aspect", "facet"),
        ("fields", "field", "aspects"), ("evidence", None, "aspects"),
    ):
        rule(facet, "facet", identity, "section", entity, within)
    claims = rule(facet, "facet", "relationships", "table", "relationship-claim", "facet")
    outputs("facet.relationships", claims["columns"], _CLAIM_OUTPUTS,
            ("key", "predicate", "target", "conditions", "evidence"))

    template = rules_for("template")
    title = rule(template, "template", "facet-template", "declaration-comment", "facet-template", None)
    aspect = rule(template, "template", "aspects", "declaration-comment", "aspect-definition", "facet-template")
    fields = rule(template, "template", "fields", "declaration-comment", "field-definition", "aspects")
    relationships = rule(template, "template", "relationships", "declaration-comment", None, "facet-template")
    outputs("template.facet-template", title["attributes"].values(), {})
    outputs("template.aspects", aspect["attributes"].values(), {"required": "boolean"})
    outputs("template.fields", fields["attributes"].values(), _FIELD_OUTPUTS, ("type",))
    outputs("template.fields columns", fields["column_attributes"].values(), _COLUMN_OUTPUTS, ("type",))
    outputs("template.relationships", relationships["attributes"].values(), {})

    profile = rules_for("profile")
    bindings = [r for r in profile.values() if r.get("entity") == "template-binding"]
    if len(bindings) != 1:
        reject("profile", "one template-binding rule")
    read = bindings[0]["read"]
    if read["kind"] != "table" or read["emit"] != "rows":
        reject("profile template bindings", "a table emitted as rows")
    outputs("profile template bindings", read["columns"],
            {"id": "scalar", "path": "link", "description": "text"}, ("id", "path"))

    for entity, expected, required in (
        ("field-definition", _FIELD_OUTPUTS, ("type",)),
        ("evidence-definition", {"empty_evidence": "boolean"}, ("empty_evidence",)),
    ):
        selected = [r for r in rules_for("shared-profile").values() if r.get("entity") == entity]
        if len(selected) != 1 or selected[0]["read"]["kind"] != "declaration-comment":
            reject("shared-profile", f"one {entity} declaration-comment rule")
        outputs(f"shared-profile {entity}", selected[0]["read"]["attributes"].values(), expected, required)
