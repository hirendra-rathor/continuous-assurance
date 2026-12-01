"""Decode one Facet document using captured system context and model fields."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from ..diagnostics import diagnostic, ordered_diagnostics
from ..source_markdown.headings import document_headings
from ..source_markdown.normalization import document_tokens
from ..source_markdown.positions import SourceText
from .section_positions import SectionIndex
from ..semantic_areas.models import ModelDefinition
from ..semantic_areas.names import SLUG, endpoint_node_kind
from .structure import StructureError, SystemContext
from ..source_markdown.structure import structural_name
from .values import decode_evidence
from ..source_layouts import read_document
from ..source_layouts.results import located_diagnostics
from ..semantic_areas.model_layout import area_layout


@dataclass(frozen=True)
class LocatedDeclaration:
    value: dict
    location: dict
    heading_id: str | None
    # JSON Pointers identify typed content, including nested record cells.
    locations: dict[str, dict] = field(default_factory=dict)
    # Reading extent is independent of the narrower declaration/diagnostic span.
    content_location: dict | None = None

    def location_for(self, pointer: str) -> dict:
        """Use the nearest authored field when an indexed item has no own span."""
        while pointer not in self.locations and pointer:
            pointer = pointer.rpartition("/")[0]
        return self.locations.get(pointer, self.location)




def decode_structural_declarations(
    document: dict,
    *,
    context: SystemContext,
    model: ModelDefinition,
    template: bool = False,
    inspection=None,
) -> tuple[list[LocatedDeclaration], list[dict]]:
    """Aggregate independent errors; an invalid Aspect produces no declaration.

    Input source facts must have passed the source-fact boundary. Model and
    context definitions are validated before this operation. Invalid identity
    or document structure prevents dependent decoding; usable sibling Aspects
    and relationship rows still contribute declarations and diagnostics.
    """
    errors, declarations = [], []
    source = SourceText(document["text"])
    tokens = document_tokens(document)
    headings = document_headings(document, tokens=tokens)
    grammar = area_layout(model.layout)["markdown"]["facet"]
    parsed = inspection if inspection is not None else read_document(grammar, document)
    rules = {rule["id"]: rule for rule in grammar["rules"]}
    faults_by_code = {}
    for fault in parsed["diagnostics"]:
        rule = fault.get("rule")
        if fault["code"] == "layout.identity-invalid" and (
            (rule == "aspects" and rules[rule].get("unique_by") == ["name"])
            or (rule == "fields" and rules[rule].get("unique_by") == ["parent", "name"])
        ):
            # The semantic decoder diagnoses these duplicates at their owning
            # headings, including nested fields, with declaration pointers.
            continue
        if (rule == "evidence" and fault["code"] == "layout.count-invalid"
                and rules[rule]["count"] == {"min": 1, "max": 1}):
            # Missing and repeated Evidence already have distinct diagnostics.
            # Other layout cardinalities still require a structural diagnostic.
            continue
        code = "corpus.document-structure-invalid"
        if rule == "relationships":
            code = "corpus.relationship-table-invalid"
            if fault.get("field") == "conditions":
                errors.append(diagnostic(
                    "corpus.conditions-unsupported",
                    "Nonempty condition collections have no accepted Markdown encoding.",
                    pointer="/conditions", location={**document["source"], "span": fault["span"]},
                ))
                continue
            if fault["code"] == "layout.identity-invalid" and rules[rule].get("unique_by") == ["key"]:
                errors.append(diagnostic(
                    "corpus.relationship-key-invalid",
                    "Claim keys are unique lowercase slugs within the Facet.",
                    pointer="/key", location={**document["source"], "span": fault["span"]},
                ))
                continue
        faults_by_code.setdefault(code, []).append(fault)
    for code, faults in faults_by_code.items():
        errors.extend(located_diagnostics(
            {"diagnostics": faults}, document["source"]["repository"], code, document=document,
        ))
    by_line = {h["span"]["start"]["line"]: h for h in headings}
    classified = {section["heading_line"]: section for section in parsed["sections"]}

    section_index = SectionIndex(document, headings, source=source, tokens=tokens)
    origin = {
        **document["source"],
        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}},
    }

    def locate(span):
        return {**document["source"], "span": span}

    def error(code, message, heading=None, pointer="", span=None):
        errors.append(
            diagnostic(
                code,
                message,
                location=locate(span or heading["span"]) if span or heading else origin,
                pointer=pointer,
            )
        )

    if document["source"]["repository"] != context.repository:
        error(
            "corpus.context-invalid",
            "The document repository differs from its selected system context.",
        )
        return [], errors
    try:
        facet, kind, perspective = context.facet_address(document["source"]["path"])
    except StructureError as exc:
        error(exc.code, str(exc))
        return [], errors
    if model.id != f"area:{kind.split(':')[0]}" or kind not in model.facets:
        error(
            "corpus.kind-unregistered",
            f"Facet kind {kind} is not in the selected Semantic Model.",
        )
        return [], errors
    if facet not in context.targets:
        error(
            "corpus.reference-unresolved",
            f"Containing Facet {facet!r} has no unambiguous identity in the selected corpus.",
            pointer="/id",
        )
        return [], errors
    titles = [by_line[s["heading_line"]] for s in parsed["sections"] if s["entity"] == "facet"]
    if (
        len(titles) != 1
        or headings[0] != titles[0]
        or document["text"][: source.raw_offset(titles[0]["span"]["start"])].removeprefix("\ufeff").strip()
    ):
        error(
            "corpus.document-structure-invalid",
            "A Facet file starts with exactly one title selected by its layout.",
        )
        return [], errors
    title = titles[0]
    declarations.append(
        LocatedDeclaration(
            {
                "form": "facet",
                "id": facet,
                "facet_kind": kind,
                "owner": perspective,
                "content": {"title": title["text"]},
                "heading": {
                    "name": structural_name(title["text"]),
                    "text": title["text"],
                    "level": title["level"],
                    "location": locate(title["span"]),
                },
            },
            locate(title["span"]),
            title["id"],
            {"/id": origin, "/content/title": locate(title["span"])},
            locate({"start": source.position(0), "end": source.position(len(source.text))}),
        )
    )
    aspects = model.facets[kind]
    sections = sorted((by_line[s["heading_line"]] for s in parsed["sections"]
                       if s["entity"] in {"aspect", "relationship-claim"}), key=lambda h: h["span"]["start"]["line"])
    seen = set()

    def offset(heading):
        return source.raw_offset(heading["span"]["start"])

    first = offset(sections[0]) if sections else len(source.text)
    if source.text[source.raw_offset(title["span"]["end"]) : first].strip():
        error(
            "corpus.content-unassigned",
            "Content after the title must start an Aspect or Relationships section.",
            title,
        )
    resolve = lambda href, target: context.resolve(
        href, source=document["source"]["path"], target_kind=target
    )
    for index, heading in enumerate(sections):
        name = structural_name(heading["text"])
        if index + 1 < len(sections):
            next_heading = sections[index + 1]
            end = offset(next_heading)
            # Reading stops before indentation on the next section's line.
            extent_end = source.line_starts[next_heading["span"]["start"]["line"] - 1]
        else:
            end = extent_end = len(source.text)
        start = source.raw_offset(heading["span"]["end"])
        body = source.text[start:end]
        if name in seen:
            error(
                "corpus.declaration-duplicate",
                f"Section {name!r} is declared more than once after normalization.",
                heading,
            )
            continue
        seen.add(name)
        section = classified[heading["span"]["start"]["line"]]
        if section["entity"] == "relationship-claim":
            cursor = start
            tables = section_index.tables.get(heading["id"], [])
            gaps = []
            for table in tables:
                table_start = source.raw_offset(table["span"]["start"])
                if start <= table_start < end:
                    gaps.append((cursor, table_start))
                    cursor = min(end, source.raw_offset(table["span"]["end"]))
            gaps.append((cursor, end))
            for first, last in gaps:
                text = source.text[first:last]
                if text.strip():
                    error(
                        "corpus.content-unassigned",
                        "Relationships content must belong to the declared claim table.",
                        span={"start": source.position(first + len(text) - len(text.lstrip())),
                              "end": source.position(first + len(text.rstrip()))},
                    )
            values, failures = _relationships(heading, document, context, model, parsed)
            declarations.extend(values)
            errors.extend(failures)
            continue
        if name not in aspects:
            error(
                "corpus.kind-unregistered",
                f"Aspect kind {kind}:{name} is not in the selected model.",
                heading,
            )
            continue
        definition = aspects[name]
        before = len(errors)
        fields = [by_line[s["heading_line"]] for s in parsed["sections"]
                  if s["parent"] == heading["span"]["start"]["line"]
                  and s["level"] == heading["level"] + 1
                  and (s["entity"] == "field" or s["rule"] == "evidence")]
        fields.sort(key=lambda h: h["span"]["start"]["line"])
        if body[: offset(fields[0]) - start if fields else len(body)].strip():
            error(
                "corpus.content-unassigned",
                "Aspect content must belong to a field or Evidence selected by its layout.",
                heading,
            )
        values, evidence, locations, supplied = {}, None, {}, set()
        for field_index, field_heading in enumerate(fields):
            field_section = classified[field_heading["span"]["start"]["line"]]
            field_name = "evidence" if field_section["rule"] == "evidence" else structural_name(field_heading["text"])
            field_key = field_name.replace("~", "~0").replace("/", "~1")
            pointer = (
                "/evidence" if field_name == "evidence" else f"/content/{field_key}"
            )
            if field_name in supplied:
                error(
                    "corpus.field-duplicate",
                    f"Field {field_name!r} is repeated after normalization.",
                    field_heading,
                    pointer,
                )
                continue
            supplied.add(field_name)
            field_start = source.raw_offset(field_heading["span"]["end"])
            field_end = (
                offset(fields[field_index + 1])
                if field_index + 1 < len(fields)
                else end
            )
            text = source.text[field_start:field_end]
            locations[pointer] = locate(field_heading["span"])
            try:
                if field_name == "evidence":
                    evidence = decode_evidence(text, resolve)
                    if not evidence and not definition.allow_empty_evidence:
                        raise StructureError(
                            "corpus.evidence-required",
                            "The selected model requires supporting evidence.",
                        )
                elif field_name not in definition.fields:
                    raise StructureError(
                        "corpus.field-unknown",
                        f"Field {field_name!r} is not defined for this Aspect.",
                    )
                else:
                    from .section_content import decode_section

                    values[field_name] = decode_section(
                        document,
                        field_heading,
                        field_end,
                        definition.fields[field_name],
                        resolve,
                        headings,
                        index=section_index,
                        template=template,
                    )
                    section_index.record_locations(
                        values[field_name], pointer, field_end, locations
                    )
            except StructureError as exc:
                for fault in exc.errors:
                    section_index.locate_error(
                        field_heading, field_end, fault,
                        items_pointer="" if field_name == "evidence" else "/_items",
                    )
                    error(fault.code, str(fault), field_heading, pointer + fault.pointer, fault.location["span"])
        for field_name, field_definition in definition.fields.items():
            if field_definition.required and field_name not in supplied:
                field_key = field_name.replace("~", "~0").replace("/", "~1")
                error(
                    "corpus.field-required",
                    f"Required field {field_name!r} is missing.",
                    heading,
                    f"/content/{field_key}",
                )
        if "evidence" not in supplied:
            error(
                "corpus.evidence-required",
                "Supply an Evidence field for this Aspect.",
                heading,
                "/evidence",
            )
        structural_fault = any(heading["span"]["start"]["line"] <= fault.get("line", 1)
                               < (sections[index + 1]["span"]["start"]["line"] if index + 1 < len(sections) else len(source.line_starts) + 1)
                               for fault in parsed["diagnostics"])
        if len(errors) == before and not structural_fault:
            declarations.append(
                LocatedDeclaration(
                    {
                        "form": "aspect",
                        "id": f"{facet}:{name}",
                        "aspect_kind": f"{kind}:{name}",
                        "owner": facet,
                        "content": values,
                        "heading": {
                            "name": name,
                            "text": heading["text"],
                            "level": heading["level"],
                            "location": locate(heading["span"]),
                        },
                        "evidence": evidence,
                    },
                    locate(heading["span"]),
                    heading["id"],
                    locations,
                    locate({
                        "start": {"line": heading["span"]["start"]["line"], "column": 1},
                        "end": source.position(extent_end),
                    }),
                )
            )
    for name, definition in aspects.items():
        if definition.required and name not in seen:
            error(
                "corpus.aspect-required", f"Required Aspect {name!r} is missing.", title
            )
    return declarations, ordered_diagnostics(errors)


def _relationships(heading, document, context, model, parsed):
    errors, declarations = [], []
    facet, _, _ = context.facet_address(document["source"]["path"])
    resolve = lambda href, target: context.resolve(
        href, source=document["source"]["path"], target_kind=target
    )
    seen = set()
    for record in parsed["records"]:
        if record["entity"] != "relationship-claim" or record["heading_line"] != heading["span"]["start"]["line"]:
            continue
        location = {**document["source"], "span": record["span"]}
        locations = {"/" + name: {**document["source"], "span": span}
                     for name, span in record["field_spans"].items()}
        value = record["data"]
        pointer = ""
        try:
            pointer = "/key"
            key = value["key"]
            if not re.fullmatch(SLUG, key) or key in seen:
                raise StructureError(
                    "corpus.relationship-key-invalid",
                    "Claim keys are unique lowercase slugs within the Facet.",
                )
            seen.add(key)
            pointer = "/predicate"
            if value["predicate"] not in model.predicates:
                raise StructureError(
                    "corpus.predicate-unregistered",
                    f"Predicate {value['predicate']!r} is not in the selected model.",
                )
            predicate = model.predicates[value["predicate"]]
            if (
                "source" not in value
                and endpoint_node_kind(predicate.source_kinds[0]) != "facet"
            ):
                raise StructureError(
                    "corpus.relationship-table-invalid",
                    "Omitting Source requires a predicate whose source is a whole Facet; add a Source column for Aspect endpoints.",
                )
            pointer = "/conditions"
            if value["conditions"] != "None.":
                raise StructureError(
                    "corpus.conditions-unsupported",
                    "Nonempty condition collections have no accepted Markdown encoding.",
                )
            pointer = "/source" if "source" in value else "/predicate"
            source = resolve(
                value["source"]
                if "source" in value else f"corpus:{facet}",
                predicate.source_kinds,
            )
            pointer = "/target"
            target = resolve(
                value["target"], predicate.target_kinds
            )
            pointer = "/evidence"
            evidence = decode_evidence(value["evidence"], resolve, cell=True)
            payload = {
                "form": "relationship",
                "id": f"{facet}:relationships/{key}",
                "predicate": value["predicate"],
                "source": source,
                "target": target,
                "conditions": [],
                "evidence": evidence,
            }
            if "context" in value:
                payload["context"] = value["context"].strip()
            declarations.append(
                LocatedDeclaration(payload, location, heading["id"], locations)
            )
        except StructureError as exc:
            errors.append(
                diagnostic(
                    exc.code,
                    str(exc),
                    pointer=pointer,
                    location=locations.get(pointer, location),
                )
            )
    return declarations, errors
