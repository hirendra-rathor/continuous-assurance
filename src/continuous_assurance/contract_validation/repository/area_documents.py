"""Check reusable model/profile documents and project their declared kinds.

The shared Markdown front end supplies syntax. These checks use the common
authoring kit, without dispatching on Semantic Area names or template layouts.
Area policies remain responsible for content meaning and multiplicity.
"""

from __future__ import annotations

from ..policy_process import policy_execution_scope

from dataclasses import dataclass
from pathlib import Path
import re

from ...corpus_markdown import decode_structural_declarations, parse_sources
from ...semantic_areas.model_definitions import (
    model_registry_records,
)
from ...source_markdown.headings import document_headings
from ...semantic_areas.models import ModelDefinition
from ...semantic_areas.model_layout import area_layout
from ...semantic_areas.profile_definitions import inspect_templates, template_bindings
from ...source_layouts import (
    load_layout, read_document, select_layout, inspect_source_tree,
    LayoutSelectionError, LayoutDefinitionError,
)
from ...source_layouts.results import located_diagnostics, selection_diagnostic
from ...repository_files import InputError, ToolingConfigurationError, TOOLING_REPOSITORY
from ...corpus_markdown.structure import ReferenceTarget, SystemContext
from ...source_markdown.structure import column_name, scalar_cell, structural_name
from ...source_models import CapturedFile, FileSelection
from ...corpus_sources import LoadedSources
from ...diagnostics import diagnostic, document_location, ordered_diagnostics
from ..corpus.source_facts import validate_source_facts
from ..schemas import validate_payload
from .semantic_area import inspect_semantic_area
from .area_sources import PackageSources
from .template_examples import template_example
from ...semantic_areas.resolution import resolve_model_definition


@dataclass(frozen=True)
class ModelDefinitions:
    records: tuple[dict, ...]
    facets: dict[str, tuple[str, ...]]
    model: ModelDefinition
    shared_examples: tuple[tuple[str, str, dict], ...]


class ProfileSourceError(ValueError):
    """Carry independent capture failures before profile binding can run."""

    def __init__(self, diagnostics, sources):
        self.diagnostics = ordered_diagnostics(diagnostics)
        self.sources = sources
        super().__init__("Profile members could not be captured.")


def local_source(repository: Path, path: Path, *, text: str | None = None) -> dict:
    """Parse one captured local document with the production Markdown front end."""
    binding = FileSelection("repo:tooling", path.relative_to(repository).as_posix())
    captured = CapturedFile(
        binding, path.read_bytes() if text is None else text.encode()
    )
    return _parsed_source(captured)


def _parsed_source(captured: CapturedFile) -> dict:
    local = () if captured.source.repository == TOOLING_REPOSITORY else (captured.source.repository,)
    facts, errors = parse_sources(LoadedSources((), (captured,), (), (), (), local_repositories=local))
    if errors or not facts["documents"]:
        # Return the parser's partial envelope. Its caller reports the unusable
        # prerequisite instead of using an absent or partial model registry.
        facts["complete"] = False
    return facts


def _headings(document: dict) -> list[dict]:
    return [f for f in document_headings(document) if f["level"] == 2]


def _tables(document: dict, section: str) -> list[dict]:
    headings = [
        h
        for h in _headings(document)
        if structural_name(h["text"]) == structural_name(section)
    ]
    if len(headings) != 1:
        return []
    return [
        f
        for f in document["facts"]
        if f["kind"] == "table"
        and f["heading_path"]
        and f["heading_path"][-1] == headings[0]["id"]
    ]


def _rows(table: dict, header: tuple[str, ...]) -> list[list[str]] | None:
    if tuple(column_name(c["text"]) for c in table["columns"]) != tuple(
        map(column_name, header)
    ):
        return None
    rows = [[c["text"] for c in row["cells"]] for row in table["rows"]]
    if not rows or any(
        len(row) != len(header) or not all(cell.strip() for cell in row) for row in rows
    ):
        return None
    return rows


def _table(
    document: dict, section: str, header: tuple[str, ...]
) -> tuple[dict | None, list[list[str]] | None]:
    tables = _tables(document, section)
    if len(tables) != 1:
        return None, None
    return tables[0], _rows(tables[0], header)


def _identity(text: str) -> str:
    return scalar_cell(text)


def project_model_definitions(
    repository: Path,
    payload: dict,
    area_id: str,
    *,
    version: str = "0.2.0",
    profile: dict | None = None,
    templates: dict | None = None,
    shared_document=None,
    shared_names=(),
    layout=None,
    dependencies=None,
    profile_bindings=None,
    profile_diagnostics=(),
    template_inspections=None,
) -> tuple[ModelDefinitions | None, list[dict]]:
    """Project supplied model and profile documents without loading package members.

    Aggregate independent model faults; an unusable model or profile produces
    no partial registry. Callers capture all profile inputs before projection.
    """
    errors = validate_source_facts(repository, payload)
    if errors:
        return None, errors
    if (
        not payload["complete"]
        or len(payload["documents"]) != 1
        or validate_payload(
            repository, "corpus-common", area_id, definition="semanticAreaId"
        )
    ):
        return None, [
            diagnostic(
                "corpus.model-structure-invalid",
                "Model projection requires one complete document and a valid area identity.",
            )
        ]
    document = payload["documents"][0]

    def error(message, fact=None):
        errors.append(
            diagnostic(
                "corpus.model-structure-invalid",
                message,
                location={**document["source"], "span": fact["span"]} if fact else document_location(FileSelection(**document["source"])),
            )
        )

    layout = area_layout(layout, tooling_root=repository)
    inspection = read_document(layout["markdown"]["model"], document)
    sections = [record["data"]["section"] for record in inspection["records"] if record["entity"] == "facet-kind"]
    facet_rules = {rule["id"] for rule in layout["markdown"]["model"]["rules"] if rule.get("entity") == "facet-kind"}
    inventory_usable = not any(fault.get("rule") in facet_rules for fault in inspection["diagnostics"])
    if inventory_usable and not sections:
        error("The model requires one populated Facet Kinds table with the shared columns.")
    expected = [
        "Purpose and Scope",
        "Competency Questions",
        "Facet Kinds",
        *sections,
        "Value Definitions",
        "Relationships",
        "Dependencies and Unresolved Knowledge",
    ]
    # Rejected Facet rows cannot supply a complete expected section inventory.
    # Their located faults remain; independent model and value checks still run.
    if inventory_usable and ([structural_name(h["text"]) for h in _headings(document)] != list(
        map(structural_name, expected)
    ) or len(expected) != len(set(expected))):
        error(
            "Model sections must follow the authoring kit and every Facet must name a distinct section."
        )
    shared_inspection = None
    if shared_document is not None and layout and "shared-profile" in layout["markdown"]:
        shared_inspection = read_document(layout["markdown"]["shared-profile"], shared_document)
    model, values, errors = resolve_model_definition(
        document,
        tooling_root=repository,
        area_id=area_id,
        version=version,
        profile=profile,
        templates=templates, shared_document=shared_document, shared_names=shared_names,
        shared_inspection=shared_inspection,
        model_diagnostics=errors, inspection=inspection,
        layout=layout, dependencies=dependencies, profile_bindings=profile_bindings,
        profile_diagnostics=profile_diagnostics, template_inspections=template_inspections,
    )
    if errors:
        return None, ordered_diagnostics(errors)
    records = model_registry_records(document, model) + values
    facets = {
        facet: tuple(f"{facet}:{name}" for name in aspects)
        for facet, aspects in model.facets.items()
    }
    shared_records = shared_inspection["records"] if shared_inspection is not None else ()
    examples = tuple(
        (record["heading"], record["body"], {**shared_document["source"], "span": record["span"]})
        for record in shared_records if record["name"] in shared_names
    )
    return ModelDefinitions(tuple(records), facets, model, examples), []


def load_profile_sources(repository: Path, package: Path, manifest: dict, *, package_sources=None,
                         unusable_bindings=()) -> dict:
    """Capture the local and shared profile documents selected by the manifest."""
    errors = []
    capture = package_sources or PackageSources(repository, package)

    def document(binding, role, pointer, *, shared=False):
        if pointer in unusable_bindings:
            return None
        source = capture.binding(binding["path"], shared=shared)
        try:
            captured = capture.capture(binding["path"], shared=shared)
            captured.content.decode("utf-8")
            payload = _parsed_source(captured)
            if not payload["complete"] or len(payload["documents"]) != 1:
                raise ValueError(
                    "The Markdown parser could not capture a complete document."
                )
            return payload["documents"][0]
        except (OSError, ValueError) as exc:
            errors.append(
                diagnostic(
                    {
                        "profile": "corpus.profile-structure-invalid",
                        "template": "corpus.template-structure-invalid",
                        "shared profile": "corpus.profile-structure-invalid",
                    }[role],
                    f"Cannot read {role} {binding['path']}: {exc}",
                    pointer=pointer,
                    location=document_location(source),
                )
            )

    templates = {}
    for index, binding in enumerate(manifest["templates"]):
        path = capture.binding(binding["path"]).path
        # A later duplicate binding is unusable, but must not erase the capture
        # whose independent syntax and profile diagnostics are still available.
        if path not in templates:
            templates[path] = document(binding, "template", f"/templates/{index}")
    sources = {
        "profile": document(manifest["profile"], "profile", "/profile"),
        "templates": templates,
    }
    if binding := manifest.get("shared_profile"):
        sources["shared_document"] = document(binding, "shared profile", "/shared_profile", shared=True)
        sources["shared_names"] = binding["fields"]
    if errors:
        raise ProfileSourceError(errors, sources)
    return sources


def authored_template_targets(
    model: ModelDefinition, templates, *, corpus_layout=None
) -> dict[str, ReferenceTarget]:
    """Index authored Facet and Aspect targets once for captured template inputs.

    Representative paths support reusable layouts without requiring real subject
    names. Model declarations constrain authored headings; they cannot create a
    missing target. Rebuild this index whenever its captured documents change.
    """
    targets = {}
    grammar = area_layout(model.layout)["markdown"]["facet"]
    for document, kind in templates:
        area, facet = kind.split(":")
        path = f"{area}/{facet}/example.md"
        context = SystemContext(
            document["source"]["repository"], "", "example", {},
            layout=corpus_layout,
        )
        identity, _, perspective = context.facet_address(path)
        targets[identity] = ReferenceTarget(
            kind, perspective, context.repository, path, node_kind="facet"
        )
        for section in read_document(grammar, document)["sections"]:
            name = section["name"]
            if section["entity"] == "aspect" and name in model.facets.get(kind, {}):
                targets[f"{identity}:{name}"] = ReferenceTarget(
                    f"{kind}:{name}", perspective, context.repository, path,
                    name, "aspect",
                )
    return targets


def decode_template(
    document: dict,
    definitions: ModelDefinitions,
    facet_kind: str,
    *,
    authored_targets: dict[str, ReferenceTarget] | None = None,
    corpus_layout=None,
):
    """Decode a layout at a representative corpus path, retaining template spans.

    The profile supplies the Facet kind because reusable layouts are outside a
    system root. Only this temporary path differs from corpus decoding; headings,
    field types, references, and diagnostics use the shared structural reader.
    The caller may supply an index of the same captured template inputs,
    including this layout, to resolve references across Facets. Without an
    index, only this document's authored targets are available.
    """
    model = definitions.model
    instance, authored_location = template_example(document, definitions.shared_examples)
    area, facet = facet_kind.split(":")
    instance["source"]["path"] = f"{area}/{facet}/example.md"
    context = SystemContext(
        document["source"]["repository"], "", "example", {},
        layout=corpus_layout,
    )
    context.targets.update(
        authored_template_targets(model, [(instance, facet_kind)], corpus_layout=corpus_layout)
        if authored_targets is None else authored_targets
    )
    declarations, errors = decode_structural_declarations(
        instance, context=context, model=model, template=True
    )
    for item in declarations:
        locations = [item.location, *item.locations.values()]
        if item.content_location:
            locations.append(item.content_location)
        if "heading" in item.value:
            locations.append(item.value["heading"]["location"])
        # A declaration and its displayed heading can reference the same location.
        for location in {id(loc): loc for loc in locations}.values():
            location.update(authored_location(location))
    for error in errors:
        if "location" in error:
            error["location"] = authored_location(error["location"])
    return declarations, errors


@policy_execution_scope()
def validate_area_documents(repository: Path, package: Path) -> list[dict]:
    """Validate bindings, definitions, profile coverage and populated template shapes."""
    package_inspection = inspect_semantic_area(repository, package)
    errors = list(package_inspection.diagnostics)
    manifest = package_inspection.manifest
    if manifest is None:
        return errors
    corpus_layout = load_layout(
        repository, repository / "contracts/continuous-assurance/corpus-layout-release-resources.yaml"
    )
    capture = PackageSources(repository, package)
    package = capture.package
    try:
        entrypoint = capture.capture("manifest.yaml")
        layout = area_layout(select_layout(repository, entrypoint))
    except InputError as exc:
        return ordered_diagnostics([*errors, diagnostic(exc.code, str(exc), location=document_location(capture.binding("manifest.yaml")))])
    except LayoutSelectionError as exc:
        return ordered_diagnostics([*errors, selection_diagnostic(exc, "corpus.area-selection-invalid")])
    except LayoutDefinitionError as exc:
        raise ToolingConfigurationError(str(exc)) from exc
    inspection = inspect_source_tree(layout, capture.files, capture.path)
    errors.extend(located_diagnostics(
        inspection, capture.files.identity, "corpus.area-selection-invalid", fallback_path=entrypoint.source.path
    ))
    profile_errors = [error for error in package_inspection.diagnostics
                      if error["pointer"] in {"/profile", "/shared_profile"}
                      or error["pointer"].startswith("/templates/")]
    try:
        profile_sources = load_profile_sources(repository, package, manifest, package_sources=capture,
                                               unusable_bindings=package_inspection.unusable_bindings)
    except ProfileSourceError as exc:
        profile_sources = exc.sources
        profile_errors.extend(exc.diagnostics)
        errors.extend(exc.diagnostics)
    profile = profile_sources["profile"]
    bindings = template_bindings(profile, profile_sources["templates"], layout=layout) if profile is not None else None
    selected = bindings.by_kind if bindings is not None else {}
    # Only profile mappings establish a Facet template role. Supporting
    # documents remain capturable without satisfying that role's grammar.
    template_inspections, template_errors = inspect_templates(layout, selected)
    errors.extend(template_errors)
    definitions = None
    if "/model" not in package_inspection.unusable_bindings:
        try:
            model_source = _parsed_source(capture.capture(manifest["model"]["path"]))
        except InputError as exc:
            errors.append(diagnostic(exc.code, str(exc), pointer="/model",
                                     location=document_location(capture.binding(manifest["model"]["path"]))))
        else:
            definitions, faults = project_model_definitions(
                repository, model_source, manifest["id"], version=manifest["version"], layout=layout,
                dependencies=[item["target"] for item in manifest["dependencies"]],
                profile_bindings=bindings, profile_diagnostics=profile_errors,
                template_inspections=template_inspections, **profile_sources,
            )
            errors.extend(faults)
    if bindings is not None:
        errors.extend(bindings.diagnostics)
    expected = [
        "Applicability",
        "Facet Templates",
        "Aspect Declaration Rules",
        "Declaration Comments",
        "Field Encoding",
        "Observed Section Layouts",
        "Value and Qualification Rules",
        "References, Evidence, and Gaps",
        "Source Conformance",
    ]
    titles = [f for f in document_headings(profile) if f["level"] == 1] if profile is not None else []
    actual = [h["text"] for h in _headings(profile)] if profile is not None else []
    if profile is not None and (actual != expected or len(actual) != len(set(actual)) or len(titles) != 1):
        errors.append(
            diagnostic(
                "corpus.profile-structure-invalid",
                "Profile sections must follow the shared authoring kit.",
                location=document_location(FileSelection(**profile["source"])),
            )
        )
    template_kinds = {}
    for kind, document in selected.items():
        template_kinds.setdefault(document["source"]["path"], set()).add(kind)
    if profile is not None and (
        _table(
            profile, "Aspect Declaration Rules", ("Template region", "Extraction rule")
        )[1]
        is None
    ):
        errors.append(
            diagnostic(
                "corpus.profile-structure-invalid",
                "The profile requires explicit Aspect declaration rules.",
                location=document_location(FileSelection(**profile["source"])),
            )
        )
    represented = set()
    companion_templates = [
        (document, kind) for kind, document in selected.items()
        if len(template_kinds[document["source"]["path"]]) == 1
    ]
    authored_targets = (
        authored_template_targets(
            definitions.model, companion_templates, corpus_layout=corpus_layout
        )
        if definitions is not None else {}
    )
    for binding in manifest["templates"]:
        document = profile_sources["templates"][capture.binding(binding["path"]).path]
        if document is None:
            continue
        kinds = template_kinds.get(document["source"]["path"], set())
        if definitions is None or len(kinds) != 1:
            # A broken model or ambiguous mapping cannot supply decoding types.
            continue
        try:
            text = re.sub(
                r"\{\{[a-z_]+\}\}",
                "example",
                document["text"],
            )
            source = _parsed_source(CapturedFile(FileSelection(**document["source"]), text.encode("utf-8")))
        except (OSError, UnicodeError) as exc:
            errors.append(
                diagnostic(
                    "corpus.template-structure-invalid",
                    f"Cannot read template {binding['path']}: {exc}",
                )
            )
            continue
        if not source["complete"]:
            errors.append(
                diagnostic(
                    "corpus.template-structure-invalid",
                    f"Cannot parse template {binding['path']}.",
                )
            )
            continue
        declarations, faults = decode_template(
            source["documents"][0],
            definitions,
            next(iter(kinds)),
            authored_targets=authored_targets,
            corpus_layout=corpus_layout,
        )
        errors.extend(faults)
        facets = [item.value for item in declarations if item.value["form"] == "facet"]
        aspects = [
            item.value for item in declarations if item.value["form"] == "aspect"
        ]
        # Supporting review templates need not declare a Facet. A declared
        # Aspect always requires its Facet in the same template.
        if not facets and not aspects:
            continue
        if len(facets) != 1:
            errors.append(
                diagnostic(
                    "corpus.template-structure-invalid",
                    f"Template {binding['path']} must contain one Facet and all its Aspects.",
                )
            )
            continue
        facet = facets[0]
        represented.add(facet["facet_kind"])
        if kinds != {facet["facet_kind"]}:
            errors.append(
                diagnostic(
                    "corpus.profile-structure-invalid",
                    f"The profile's mapping for {binding['path']} must match its declared Facet Kind.",
                )
            )
        valid = (
            facet["id"].rsplit(":", 1)[0] == facet["owner"]
            and len({a["id"] for a in aspects}) == len(aspects)
            and all(
                a["owner"] == facet["id"] and a["id"].rsplit(":", 1)[0] == facet["id"]
                for a in aspects
            )
        )
        if definitions is not None:
            permitted = definitions.facets.get(facet["facet_kind"])
            valid = (
                valid
                and permitted is not None
                and all(a["aspect_kind"] in permitted for a in aspects)
            )
        if not valid:
            errors.append(
                diagnostic(
                    "corpus.template-structure-invalid",
                    f"Template {binding['path']} has an unregistered kind, duplicate identity or conflicting owner.",
                )
            )
    if definitions is not None and represented != set(definitions.facets):
        errors.append(
            diagnostic(
                "corpus.template-structure-invalid",
                "The bound templates must represent every declared Facet Kind.",
            )
        )
    return ordered_diagnostics(errors)
