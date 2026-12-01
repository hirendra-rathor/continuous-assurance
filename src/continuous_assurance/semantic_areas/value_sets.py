"""Interpret closed value sets from the selected model grammar's located rows."""

from ..contract_validation.schemas import diagnostic, validate_payload
from ..source_layouts import read_document
from ..source_layouts.results import located_diagnostics
from .model_layout import area_layout


def project_value_sets(repository, document, area_id, *, layout=None, inspection=None):
    """Aggregate independent value-set faults after checking the source boundary."""
    errors = validate_payload(repository, "source-facts", document, definition="document")
    if errors:
        return [], errors
    if validate_payload(repository, "corpus-common", area_id, definition="semanticAreaId"):
        return [], [diagnostic("corpus.value-set-input-invalid", "Projection requires a Semantic Area identity.")]
    if len({fact["id"] for fact in document["facts"]}) != len(document["facts"]):
        return [], [diagnostic("corpus.value-set-input-invalid", "Source facts require unique identities.")]
    layout = area_layout(layout, tooling_root=repository)
    result = inspection if inspection is not None else read_document(layout["markdown"]["model"], document)
    faults = {**result, "diagnostics": [f for f in result["diagnostics"] if f.get("rule", "").startswith("value-")]}
    if any(f.get("rule") == "value-definitions" for f in faults["diagnostics"]):
        return [], located_diagnostics(faults, document["source"]["repository"], "corpus.value-set-input-invalid", document=document)
    errors = located_diagnostics(faults, document["source"]["repository"], "corpus.value-set-definition-invalid", document=document)
    records, identities = [], set()
    row_pointers = {
        row["span"]["start"]["line"]: f"/facts/{index}/rows/{row_index}"
        for index, fact in enumerate(document["facts"])
        for row_index, row in enumerate(fact.get("rows", []))
    }
    for record in result["records"]:
        if record["entity"] != "value-set":
            continue
        identity = record["heading"]
        values = [row["value"] for row in record["data"]["rows"]]
        location = {**document["source"], "span": record["span"]}
        if (not identity.startswith(area_id.removeprefix("area:") + ":")
            or validate_payload(repository, "corpus-common", identity, definition="kindId")
            or identity in identities):
            errors.append(diagnostic("corpus.value-set-definition-invalid",
                "Value sets require distinct area-qualified identities.", location=location,
                pointer=next((f"/facts/{i}" for i, f in enumerate(document["facts"]) if f["span"] == record["span"]), "/facts")))
            continue
        identities.add(identity)
        seen = set()
        for value, span in zip(values, record["row_spans"], strict=True):
            if value in seen:
                errors.append(diagnostic(
                    "corpus.value-set-definition-invalid", "A closed value set requires unique values.",
                    location={**document["source"], "span": span},
                    pointer=row_pointers[span["start"]["line"]],
                ))
            seen.add(value)
        records.append({"category": "value-set", "id": identity, "area": area_id,
                        "values": values, "location": location})
    return ([], errors) if errors else (sorted(records, key=lambda r: r["id"]), [])
