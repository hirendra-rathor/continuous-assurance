"""Repository contract checks for example and maintained Semantic Area artifacts.

Compare inventories, predicate tables, profiles, and local methods to their templates.
Check the compiler registry and compact traceability views against the declared kinds and relationships.
Fresh corpus compilation and policy execution have separate integration tests.
"""

from pathlib import Path
import re

import pytest
from tests.contract_test_support import AUTHORING, ROOT

from continuous_assurance.contract_validation.repository.area_documents import local_source
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.semantic_areas import SemanticAreaCatalog
from continuous_assurance.semantic_areas.model_definitions import read_model_definition
from continuous_assurance.source_markdown.headings import document_headings
from continuous_assurance.source_layouts.selection import select_layout
from continuous_assurance.source_models import CapturedFile, FileSelection
from tools.yaml_loader import load_yaml


pytestmark = pytest.mark.contract

REPOSITORY = Path(__file__).resolve().parents[3]
PACKAGES = sorted(
    p.parent.relative_to(REPOSITORY)
    for family in (ROOT, Path("modelers/compact/semantic-areas"))
    for p in (REPOSITORY / family).glob("*/manifest.yaml")
)


def tables(document, section):
    headings = [h for h in document_headings(document) if h["level"] == 2 and h["text"] == section]
    assert len(headings) == 1
    return [fact for fact in document["facts"] if fact["kind"] == "table"
            and headings[0]["id"] in fact["heading_path"]]


def table(document, section):
    selected = tables(document, section)
    assert len(selected) == 1
    return selected[0]


def header(table):
    return tuple(cell["text"] for cell in table["columns"])


def rows(table):
    return [tuple(cell["text"] for cell in row["cells"]) for row in table["rows"]]


def kind_inventory(model):
    kinds = {}
    for facet in rows(table(model, "Facet Kinds")):
        kinds[facet[0].strip("`")] = "facet"
        for aspect in rows(table(model, facet[1])):
            kinds[aspect[0].strip("`")] = "aspect"
    return kinds


def traceability_arrows(path, facet_links):
    """Read the linked subject kinds and labeled arrows from a compact definition view."""
    source = path.read_text()
    labels = dict(re.findall(r'^\s+([\w-]+)\["([^"]+)"\]$', source, re.MULTILINE))
    nodes = {}
    for node, link, anchor in re.findall(r'^\s+click ([\w-]+) "([^"#]+)#([^"]+)"', source, re.MULTILINE):
        facet, label = facet_links[(path.parent.joinpath(link).resolve(), anchor)]
        caption, _, aspect = labels[node].partition(" / ")
        assert caption == label, (path.name, node, facet)
        nodes[node] = facet + ":" + aspect.replace(" ", "-") if aspect else facet
    arrows = re.findall(r'^\s+([\w-]+) (?:-->|-\.->)\|"([^"]+)"\| ([\w-]+)$', source, re.MULTILINE)
    return {(nodes[start], label, nodes[end]) for start, label, end in arrows}


def test_compact_traceability_views_match_registered_endpoints(repository):
    root = repository / "modelers/compact/semantic-areas"
    catalog = SemanticAreaCatalog.load(root, tooling_root=repository)
    facet_links = {}
    registered = {}
    views = {root / "facet-traceability.mmd": ""}
    for definition in catalog.definitions:
        model_path = root / definition.document["source"]["path"]
        diagrams = model_path.parent / "explanations"
        area_scope = definition.area.id.removeprefix("area:") + ":"
        for name in ("facet-traceability", "aspect-traceability"):
            views[diagrams / f"{name}.mmd"] = area_scope
        for identity, facet in definition.model.facet_kinds.items():
            facet_links[model_path, facet.section.lower().replace(" ", "-")] = (identity, facet.label)
            local_name = identity.split(":", 1)[1]
            views[diagrams / f"{local_name}.mmd"] = identity + ":"
        for identity, predicate in definition.model.predicates.items():
            label = predicate.label or identity.split(":", 1)[1].replace("-", " ")
            for start in predicate.source_kinds:
                for end in predicate.target_kinds:
                    key = (start, label, end)
                    assert key not in registered, (registered.get(key), identity, key)
                    registered[key] = identity

    for path, scope in views.items():
        expected = {(start, label, end) for start, label, end in registered
                    if (start + ":").startswith(scope) or (end + ":").startswith(scope)}
        if path.stem == "facet-traceability":
            expected = {(":".join(start.split(":")[:2]), label, ":".join(end.split(":")[:2]))
                        for start, label, end in expected}
        assert traceability_arrows(path, facet_links) == expected, path.relative_to(root)


@pytest.mark.parametrize("package", PACKAGES, ids=str)
def test_models_define_facets_aspects_questions_and_relationships(repository, package):
    root = repository / package
    manifest = load_yaml(root / "manifest.yaml")
    area = manifest["id"].removeprefix("area:")
    source = local_source(repository, root / manifest["model"]["path"])["documents"][0]
    model = source
    entrypoint = CapturedFile(FileSelection("repo:tooling", (package / "manifest.yaml").as_posix()),
                              (root / "manifest.yaml").read_bytes())
    layout = select_layout(repository, entrypoint)
    definition, errors = read_model_definition(source, area_id=manifest["id"], version=manifest["version"], layout=layout)
    assert errors == []
    template = local_source(repository, repository / AUTHORING / "semantic-area/semantic-model.template.md")["documents"][0]
    facets = table(model, "Facet Kinds")
    expected_columns = header(table(template, "Facet Kinds"))
    if "Label" not in header(facets):
        expected_columns = tuple(name for name in expected_columns if name != "Label")
    assert header(facets) == expected_columns
    assert rows(table(model, "Competency Questions"))
    assert header(table(model, "Competency Questions")) == header(table(template, "Competency Questions"))
    expected = []
    for heading in document_headings(template):
        if heading["level"] == 2:
            expected.extend(
                [row[1] for row in rows(facets)]
                if heading["text"] == "{{facet_section}}"
                else [heading["text"]]
            )
    assert [heading["text"] for heading in document_headings(model) if heading["level"] == 2] == expected
    for facet in rows(facets):
        inventory = table(model, facet[1])
        assert header(inventory) == ("Aspect kind", "Meaning", "Multiplicity")
        assert rows(inventory)
        for aspect in rows(inventory):
            identity, meaning, multiplicity = aspect
            assert identity.strip("`").rsplit(":", 1)[0] == facet[0].strip("`")
            assert meaning and multiplicity

    # Each corpus family selects its own area packages. Foreign endpoint kinds
    # must resolve within that inventory, not within the declaring area's Aspects.
    kinds = {}
    for sibling in PACKAGES:
        if sibling.parent == package.parent:
            selected = load_yaml(repository / sibling / "manifest.yaml")
            sibling_model = local_source(repository, repository / sibling / selected["model"]["path"])["documents"][0]
            kinds.update(kind_inventory(sibling_model))
    relationships = tables(model, "Relationships")
    accepted_headers = {header(item) for item in tables(template, "Relationships")}
    assert relationships and all(header(item) in accepted_headers for item in relationships)
    assert len({header(item) for item in relationships}) == len(relationships)
    authored_predicates = set()
    for relationship_table in relationships:
        if header(relationship_table)[0] != "Predicate":
            continue
        for row in rows(relationship_table):
            cells = dict(zip(header(relationship_table), row, strict=True))
            label = cells.pop("Label", None)
            predicate, source_kind, target_kind, meaning, count, scope, cycles = cells.values()
            identity = predicate.strip("`")
            authored_predicates.add(identity)
            assert meaning and count
            assert scope in {"same-perspective", "cross-perspective", "cross-repository"}
            record = definition.predicates[identity].registry_record(identity)
            assert record.get("label") == label
            for side, cell in (("source", source_kind), ("target", target_kind)):
                permitted = [kind.strip().strip("`") for kind in cell.strip("`").split(",")]
                node_kinds = {kinds[kind] for kind in permitted}
                assert len(node_kinds) == 1
                node_kind, = node_kinds
                assert record[f"{side}_kinds"] == [node_kind]
                assert record[f"{side}_{node_kind}_kinds"] == permitted
            assert record["cross_perspective"] == (scope != "same-perspective")
            assert record["cross_repository"] == (scope == "cross-repository")
            assert record["cycles"] == cycles
            assert record["id"].startswith(area + ":")
            assert validate_payload(repository, "graph-facts", record, definition="registryRecord") == []
    assert authored_predicates == set(definition.predicates)
    if package.is_relative_to("modelers/compact/semantic-areas"):
        example_table, = (item for item in relationships if header(item) == ("Example", "Valid", "Invalid", "Guidance"))
        examples = rows(example_table)
        assert all(all(cell.strip() for cell in row) for row in examples)
        assert sorted(row[0].strip("`") for row in examples) == sorted(authored_predicates)

    profile_text = (root / manifest["profile"]["path"]).read_text()
    assert "```corpus" not in source["text"] and "```corpus" not in profile_text
    profile = local_source(repository, root / manifest["profile"]["path"])["documents"][0]
    profile_template = local_source(repository, repository / AUTHORING / "semantic-area/representation-profile.template.md")["documents"][0]
    assert [heading["text"] for heading in document_headings(profile) if heading["level"] == 2] == [
        heading["text"] for heading in document_headings(profile_template) if heading["level"] == 2
    ]
    assert {row[0] for row in rows(table(profile, "Facet Templates"))} == {
        row[0] for row in rows(facets)
    }
    for section in ("Facet Templates", "Aspect Declaration Rules"):
        assert header(table(profile, section)) == header(table(profile_template, section))


@pytest.mark.parametrize("package", [p for p in PACKAGES if p.is_relative_to("modelers/compact/semantic-areas")], ids=str)
def test_local_methods_present_distinct_lists_for_inputs_and_subject_criteria(repository, package):
    template_path = repository / AUTHORING / "semantic-area/local-method.template.md"
    template = local_source(repository, template_path)["documents"][0]
    outline = [h["text"] for h in document_headings(template) if h["level"] == 2]
    model = local_source(repository, repository / package / "semantic-model.md")["documents"][0]
    questions = {kind.strip("`").split(":")[-1]: question for kind, _, question, *_ in rows(table(model, "Facet Kinds"))}
    directory = repository / package / "local-methods"
    methods = sorted(p for p in directory.glob("*.md") if p.name != "main.md")
    assert methods, package
    for path in methods:
        source = local_source(repository, path)["documents"][0]
        opener = " ".join(source["text"].split("\n\n")[1].split())
        assert opener == "Use this method to answer: " + questions[path.stem], path
        headings = [h for h in document_headings(source) if h["level"] == 2]
        assert [h["text"] for h in headings] == outline, path
        for heading in headings[:2]:
            lists = [
                fact for fact in source["facts"]
                if fact["kind"] == "list" and fact["heading_path"][-1] == heading["id"]
            ]
            assert len(lists) == 1, (path, heading["text"])
            bullet_list = lists[0]
            assert not bullet_list["ordered"] and bullet_list["items"], path
            first_line = bullet_list["span"]["start"]["line"] - 1
            assert source["text"].splitlines()[first_line].startswith("- "), path


def test_curated_structural_declarations(repository):
    from tests.contract_test_support import structural_payload
    from continuous_assurance.contract_validation.corpus.structural import decode_corpus

    payload, files, bindings = structural_payload(repository)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == []
    assert {d.value["form"] for d in declarations} == {
        "node",
        "facet",
        "aspect",
        "relationship",
    }
    assert all("encoding" not in d.value for d in declarations)


def test_object_keeps_prose_and_typed_table_rows(repository):
    from tests.contract_test_support import structural_payload
    from continuous_assurance.contract_validation.corpus.structural import decode_corpus

    payload, files, bindings = structural_payload(repository)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == []
    choice = next(
        d.value
        for d in declarations
        if d.value.get("aspect_kind") == "architecture:decision:choice"
    )
    rationale = choice["content"]["rationale"]
    assert rationale["_type"] == "object"
    assert "capacity limit makes overload observable" in rationale["_text"]
    assert rationale["_rows"] == [
        {
            "operational-consideration": "Overload",
            "explanation": "Callers receive a visible rejection when capacity is exhausted.",
        }
    ]
    assert rationale["_heading"] == "Rationale"
