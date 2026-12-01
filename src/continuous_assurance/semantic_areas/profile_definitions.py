"""Interpret located profile declarations from the selected Semantic Area Layout.

The layout reads comments and tables. This package binds kinds and interprets
field types, reference targets, value sets and object ownership.
"""

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, replace
import posixpath
from urllib.parse import unquote, urlsplit

from ..diagnostics import diagnostic, ordered_diagnostics
from ..source_layouts import read_document
from ..source_layouts.results import located_diagnostics
from ..source_markdown.structure import column_name, scalar_cell
from .model_layout import area_layout
from .names import VARIABLE_TITLE
from .profile_fields import read_field, read_shared_profile


@dataclass(frozen=True)
class TemplateBindings:
    by_kind: dict[str, dict]
    diagnostics: tuple[dict, ...]
    inspection: dict
    unavailable: frozenset[str] = frozenset()


def template_bindings(profile, templates, *, profile_path=None, layout=None, inspection=None):
    """Resolve each logical template link once and retain usable located mappings."""
    result = inspection or read_document(area_layout(layout)["markdown"]["profile"], profile)
    errors = located_diagnostics(result, profile["source"]["repository"],
                                 "corpus.profile-definition-invalid", document=profile)
    records = [record for record in result["records"] if record["entity"] == "template-binding"]
    kinds = Counter(record["data"]["id"] for record in records)
    resolved, unavailable = [], set()

    def reject(record, message):
        errors.append(diagnostic("corpus.profile-definition-invalid", message,
                                 location={**profile["source"], "span": record["span"]}))

    for record in records:
        kind, href = record["data"]["id"], record["data"]["path"]
        try:
            link = urlsplit(href)
            path = posixpath.normpath(posixpath.join(
                posixpath.dirname(profile_path or profile["source"]["path"]), unquote(link.path)))
            if link.scheme or link.netloc or link.path.startswith("/") or path not in templates:
                raise ValueError("Unbound template")
        except ValueError:
            reject(record, f"Facet template link {href} must name a captured manifest-bound layout.")
            unavailable.add(kind)
            continue
        if templates[path] is None:
            unavailable.add(kind)
            continue
        resolved.append((kind, templates[path], record))
    identities = Counter((d["source"]["repository"], d["source"]["path"]) for _, d, _ in resolved)
    bindings = {}
    for kind, document, record in resolved:
        if kinds[kind] != 1:
            reject(record, "Each Facet kind requires one template link and one mapping.")
            unavailable.add(kind)
        elif identities[(document["source"]["repository"], document["source"]["path"])] != 1:
            reject(record, "A template must describe one Facet kind.")
            unavailable.add(kind)
        else:
            bindings[kind] = document
    return TemplateBindings(bindings, tuple(ordered_diagnostics(errors)), result, frozenset(unavailable))


def inspect_templates(layout, templates):
    """Check mapped template syntax independently of model usability."""
    inspections, errors = {}, []
    for document in templates.values():
        if document is None:
            continue
        source = document["source"]
        key = (source["repository"], source["path"])
        if key not in inspections:
            parsed = inspections[key] = read_document(area_layout(layout)["markdown"]["template"], document)
            errors.extend(located_diagnostics(parsed, source["repository"],
                                             "corpus.profile-definition-invalid", document=document))
    return inspections, errors


def _shared_fields(layout, document, cache, inspection):
    cache = cache if cache is not None else {}
    origin = document["source"]
    key = (origin["repository"], origin["path"], layout["version"])
    if key not in cache:
        inspection = inspection or read_document(layout["markdown"]["shared-profile"], document)
        cache[key] = read_shared_profile(document, inspection)
    return cache[key]


def bind_profile(model, profile, templates, *, value_sets=None, profile_path=None,
                 shared_document=None, shared_names=(), shared_cache=None, shared_inspection=None, bindings=None,
                 input_diagnostics=(), template_inspections=None):
    """Join captured structural declarations to their model meanings."""
    errors, result = list(input_diagnostics), deepcopy(model)
    layout = area_layout(model.layout or None)

    def error(message, document, record=None):
        span = record["span"] if record else {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}}
        errors.append(diagnostic("corpus.profile-definition-invalid", message,
            location={**document["source"], "span": span}))

    if profile is None:
        if not errors:
            errors.append(diagnostic("corpus.profile-definition-invalid", "A profile requires captured Markdown text."))
        return None, errors
    if not isinstance(profile.get("text"), str):
        error("A profile requires captured Markdown text.", profile)
        return None, errors
    bindings = bindings or template_bindings(profile, templates, profile_path=profile_path, layout=layout)
    errors.extend(bindings.diagnostics)
    selected = bindings.by_kind
    if bindings.unavailable and not errors:
        error("Some declared profile templates are unavailable.", profile)
    records = [record for record in bindings.inspection["records"] if record["entity"] == "template-binding"]
    extra = {record["data"]["id"] for record in records} - set(model.facets)
    for record in records:
        if record["data"]["id"] in extra:
            error("Profile templates must name Facet kinds in the model inventory.", profile, record)
    missing = set(model.facets) - set(selected) - bindings.unavailable
    if missing and not bindings.inspection["diagnostics"]:
        error("Profile templates and model Facet inventories must agree.", profile)
    shared = None
    selected_fields = {}
    if shared_document is None:
        if not any(d.get("pointer", "").startswith("/shared_profile") for d in input_diagnostics):
            error("The selected layout requires a captured shared profile.", profile)
    else:
        shared, faults = _shared_fields(layout, shared_document, shared_cache, shared_inspection)
        errors.extend(faults)
        selected_fields = {name: field for name, field in shared.fields.items() if name in shared_names}
        if not faults:
            missing = set(shared_names).difference(shared.fields, {"evidence"})
            if missing:
                error(f"Selected shared fields are undeclared: {', '.join(sorted(missing))}.", shared_document)
            if "evidence" not in shared_names:
                error("Select the shared evidence section for every Aspect.", profile)
    for facet, document in selected.items():
        if facet not in model.facets:
            continue
        if not isinstance(document.get("text"), str):
            error("A profile template requires captured Markdown text.", document)
            continue
        source = document["source"]
        parsed = (template_inspections or {}).get((source["repository"], source["path"]))
        if parsed is None:
            parsed = read_document(layout["markdown"]["template"], document)
        errors.extend(located_diagnostics(parsed, document["source"]["repository"], "corpus.profile-definition-invalid", document=document))
        records = {r["heading_line"]: r for r in parsed["records"]}
        column_headings = {fact["heading_path"][-1]: {column_name(c["text"]): scalar_cell(c["text"]) for c in fact["columns"]}
                           for fact in document["facts"] if fact["kind"] == "table" and fact["heading_path"]}
        seen, stack, aspect, aspect_level = set(), [], None, None
        for heading in sorted(parsed["sections"], key=lambda h: h["heading_line"]):
            entity, level, name = heading["entity"], heading["level"], heading["name"]
            record = records.get(heading["heading_line"])
            if entity == "aspect-definition":
                stack, aspect, aspect_level = [], None, level
            elif heading["rule"] == "relationships":
                aspect = None
            if entity not in {"aspect-definition", "field-definition"} or record is None:
                continue
            data = record["data"]
            location = {**document["source"], "span": heading["span"]}
            try:
                if entity == "aspect-definition":
                    if name not in result.facets[facet] or name in seen:
                        raise ValueError("Aspect headings must name distinct kinds from the model inventory.")
                    seen.add(name)
                    aspect = replace(
                        result.facets[facet][name], fields={}, heading=heading["heading"],
                        required=data.get("required", False),
                        allow_empty_evidence=(
                            shared.allow_empty_evidence if shared else False
                        ),
                    )
                    result.facets[facet][name] = aspect
                    continue
                if aspect is None:
                    continue  # An unusable owner cannot supply field declarations.
                while stack and stack[-1][0] >= level:
                    stack.pop()
                parent = stack[-1][1] if stack else None
                if level != aspect_level + 1 and (not parent or stack[-1][0] != level - 1 or parent.type != "object"):
                    raise ValueError("Only an object heading may own children, at the immediately next level through H6.")
                if not name or name.startswith("_") or ("{{" in name and name != VARIABLE_TITLE):
                    raise ValueError("Field names cannot use reserved names or undeclared variable headings.")
                if name == VARIABLE_TITLE and parent is None:
                    raise ValueError("The variable source-account title belongs under a declared object.")
                fields = parent.fields if parent else aspect.fields
                if parent is None and name in selected_fields:
                    raise ValueError(f"Local field {name!r} redeclares a selected shared field.")
                if name in fields:
                    raise ValueError("Sibling headings must have distinct normalized names.")
                definition = read_field(data, heading, location, value_sets or {}, required=parent is None,
                                    column_headings=column_headings.get(heading["heading_id"]))
                fields[name] = definition
                stack.append((level, definition))
            except ValueError as exc:
                error(str(exc), document, heading)
        for name in seen:
            result.facets[facet][name].fields.update(deepcopy(selected_fields))
        if seen != set(model.facets[facet]):
            error("The template must declare every Aspect kind in its model inventory.", document)
    return (None if errors else result), ordered_diagnostics(errors)


def bind_captured_profile(model, area, documents, *, value_sets=None, shared_cache=None):
    """Use resolved manifest members, including symlinks, without filesystem reads."""
    members = dict(area.members) if area is not None else {}
    try:
        if area is None:
            raise ValueError(
                "Compact models require captured profile and template bindings."
            )
        root = posixpath.dirname(area.manifest.path)

        def member(binding):
            source = members.get(binding["path"])
            key = (source.repository, source.path) if source is not None else None
            if key not in documents:
                raise ValueError(
                    f"Profile member {binding['path']} must be captured and parsed."
                )
            # Relative links use the member's declared position. Locations keep
            # the captured path, including a resolved symlink destination.
            return documents[key]

        shared = area.definition.get("shared_profile")
        shared_document = member(shared) if shared else None
        profile = member(area.definition["profile"])
        profile_path = posixpath.join(root, area.definition["profile"]["path"])
        templates = {
            posixpath.join(root, b["path"]): member(b)
            for b in area.definition["templates"]
        }
    except (KeyError, ValueError) as exc:
        return None, [
            diagnostic("corpus.profile-definition-invalid", str(exc), subject=model.id)
        ]

    return bind_profile(
        model, profile, templates, value_sets=value_sets, profile_path=profile_path,
        shared_document=shared_document, shared_names=shared["fields"] if shared else (),
        shared_cache=shared_cache,
    )
