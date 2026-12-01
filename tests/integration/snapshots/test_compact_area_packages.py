"""Qualify compact Semantic Areas with bounded fictional corpora.

These integration tests use the selected compact package, real Markdown reader,
compiler, and OPA policies. They exercise retained-claim boundaries and package
independence, without application integration or a real-system construction run.
Shared suites own parser, loader, and generic integrity mechanics. This suite
also exercises each area's configured reference scope, Facet limit, and bound
policy diagnostics. It belongs to snapshots because build_corpus composes the
reader and integrity engine; the areas consumer closure reaches this suite.
"""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from continuous_assurance.contract_validation.policy_capabilities import deterministic_capabilities
from continuous_assurance.contract_validation.policy_executable import opa_executable
from continuous_assurance.contract_validation.repository.area_documents import (
    local_source,
    validate_area_documents,
)
from continuous_assurance.contract_validation.repository.policy_bindings import shared_policy_modules
from continuous_assurance.contract_validation.repository.semantic_area import validate_semantic_area
from continuous_assurance.corpus_snapshots import build_corpus, build_loaded_sources
from continuous_assurance.corpus_compiler import compilation_selection, compile_corpus
from continuous_assurance.corpus_sources import FilesystemRepositorySelection, SourceSelection, load_sources
from continuous_assurance.integrity_engine import evaluate_graph, integrity_selection, prepare_policies
from continuous_assurance.source_models import FileSelection
from tools.yaml_loader import load_yaml


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = ROOT / "modelers/compact"
MANIFESTS = sorted((PACKAGE / "semantic-areas").glob("*/manifest.yaml"))
FIXTURE = PACKAGE / "qualification/fixtures/parcel-desk/model"


def selection(corpus=FIXTURE, package=PACKAGE):
    return SourceSelection(
        (FilesystemRepositorySelection("repo:fixture", corpus),),
        area_root=package / "semantic-areas",
        modeler_root=package,
        systems=(FileSelection("repo:fixture", "corpus-context.yaml"),),
    )


@pytest.fixture(scope="module")
def qualified():
    result = build_corpus(selection(), tooling_root=ROOT)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    return result


@pytest.fixture(scope="module")
def source_facts():
    """Compile the shared fixture once; each policy mutates its own copy."""
    return compile_corpus(selection(), tooling_root=ROOT).source_facts


@pytest.fixture(scope="module")
def calendar_model():
    corpus = PACKAGE / "qualification/fixtures/room-calendar/model"
    loaded = load_sources(compilation_selection(integrity_selection(selection(corpus))), tooling_root=ROOT)
    result = build_loaded_sources(loaded, tooling_root=ROOT)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    return result, prepare_policies(loaded, tooling_root=ROOT)


def test_calendar_preserves_direct_and_conditional_concept_dependencies(calendar_model):
    result, _ = calendar_model
    graph = result.graph_facts
    concepts = {node["id"]: node["content"]["title"] for node in graph["nodes"] if node["node_kind"] == "facet"}
    definitions = {node["id"]: concepts[node["owner"]] for node in graph["nodes"] if node["node_kind"] == "aspect"}
    assert set(definitions.values()) == {"Reservation register", "Room reservation", "Room", "Time interval", "Recurrence rule", "Calendar notice"}
    dependencies = {}
    for claim in graph["claims"]:
        assert claim["predicate"] == "domain:builds-upon"
        assert claim["context"] and not claim["conditions"]
        dependencies[definitions[claim["source"]], definitions[claim["target"]]] = claim
    assert len(dependencies) == len(graph["claims"])
    assert {pair: set(claim["evidence"]) for pair, claim in dependencies.items()} == {
        ("Reservation register", "Room reservation"): {"calendar:register"},
        ("Room reservation", "Room"): {"calendar:booking", "calendar:repeat"},
        ("Room reservation", "Time interval"): {"calendar:booking"},
        ("Room reservation", "Recurrence rule"): {"calendar:repeat"},
    }
    assert "For a recurring reservation" in dependencies["Room reservation", "Recurrence rule"]["context"]


@pytest.mark.parametrize(("fault", "codes"), [
    ("wrong-kind", {"corpus.relationship-endpoint-invalid"}),
    ("different-perspective", {"corpus.relationship-scope-invalid"}),
    ("different-repository", {"corpus.relationship-scope-invalid"}),
    ("self", {"corpus.relationship-cycle"}),
    ("longer-cycle", {"corpus.relationship-cycle"}),
    ("unsupported", {"domain.relationship-context-required", "domain.relationship-evidence-required"}),
])
def test_calendar_claims_obey_registered_constraints(calendar_model, fault, codes):
    result, policies = calendar_model
    graph = result.graph_facts  # Each case receives a new copy of the compiled facts.
    nodes = {node["id"]: node for node in graph["nodes"]}
    claims = {nodes[nodes[c["target"]]["owner"]]["content"]["title"]: c for c in graph["claims"]}
    claim = claims["Room"]
    room = nodes[claim["target"]]
    room_facet = nodes[room["owner"]]
    if fault == "wrong-kind":
        claim["target"] = room_facet["id"]
    elif fault == "different-perspective":
        other = {**nodes[room_facet["owner"]], "id": "calendar:other-domain"}
        graph["nodes"].append(other)
        room_facet["owner"] = other["id"]
    elif fault == "different-repository":
        room["location"]["repository"] = "repo:other"
    elif fault == "self":
        claim["target"] = claim["source"]
    elif fault == "longer-cycle":
        # Reservation → room → interval → reservation. Drop the direct interval shortcut.
        interval = claims["Time interval"]
        interval["source"] = room["id"]
        graph["claims"].append({**claim, "id": claim["id"] + "-return", "source": interval["target"], "target": claim["source"]})
    else:
        claim.pop("context")
        claim["evidence"] = []
    diagnostics = evaluate_graph(graph, policies, tooling_root=ROOT).diagnostics
    assert {d["code"] for d in diagnostics if d.get("subject") == claim["id"]} == codes


@pytest.mark.parametrize("manifest", MANIFESTS, ids=lambda p: p.parent.name)
def test_compact_definitions_and_policy_bindings(manifest):
    assert validate_semantic_area(ROOT, manifest.parent) == []
    assert validate_area_documents(ROOT, manifest.parent) == []


def test_fictional_corpus_preserves_bounded_claims(qualified):
    graph = qualified.graph_facts
    areas = {load_yaml(p)["id"] for p in MANIFESTS}
    interface = next(n for n in graph["nodes"] if n.get("aspect_kind") == "subsystem-interfaces:interfaces:interface-definition")
    assert interface["content"]["interface-kind"]["_text"] == "API"
    assert {a["id"] for a in graph["inputs"]["areas"]} == areas
    assert graph["inputs"]["modeler"]["id"] == "compact"
    assert {"area:" + c["predicate"].split(":", 1)[0] for c in graph["claims"]} <= areas
    assert len({n["facet_kind"] for n in graph["nodes"] if n["node_kind"] == "facet"}) == 16
    assert len({n["aspect_kind"] for n in graph["nodes"] if n["node_kind"] == "aspect"}) == 17
    intention = next(n for n in graph["nodes"] if n.get("aspect_kind", "").endswith(":intentions:intended-outcome"))
    assert "knowledge-state" not in intention["content"]
    desired_outcome = intention["content"]["desired-outcome"]["_text"]
    assert "originally accepted destination" in desired_outcome
    assert "same request book" in desired_outcome
    assert "scope-and-conditions" not in intention["content"]
    state = next(n for n in graph["nodes"] if n.get("aspect_kind", "").endswith(":state-elements:state-definition"))
    implementation = next(n for n in graph["nodes"] if n.get("aspect_kind", "").endswith(":state-elements:state-implementation"))
    assert "state-shape" not in state["content"]
    assert "RequestBook._requests" in implementation["content"]["structure-and-representation"]["_text"]
    assert "identity-and-scope" not in state["content"]
    capability = next(n for n in graph["nodes"] if n.get("aspect_kind", "").endswith(":local-capabilities:capability-description"))
    assert "scope-and-conditions" not in capability["content"]
    checking = next(n for n in graph["nodes"] if n.get("aspect_kind", "").startswith("verification:"))
    assert set(checking["content"]) == {"test-kind", "test-description", "intended-focus"}
    assert checking["content"]["test-kind"]["_text"] == "unit"
    assert "one in-memory request book" in checking["content"]["test-description"]["_text"]
    assert "intends to test" in checking["content"]["intended-focus"]["_text"]
    assert all(n.get("evidence") for n in graph["nodes"] if n["node_kind"] == "aspect")
    assert not any(n["id"].endswith("runtime-units/deployment") for n in graph["nodes"])
    context = next(n for n in graph["nodes"] if n.get("aspect_kind", "").endswith(":system-context:system-boundary-and-context"))
    assert context["content"]["references"]["_items"]


@pytest.mark.parametrize(("facet", "original", "replacement", "expected"), [
    ("architecture/runtime-units/example", "### runtime-kind\n\nprocess\n\n", "", "corpus.field-required"),
    ("architecture/runtime-units/example", "\nprocess\n", "\ncontainer\n", "corpus.field-value-invalid"),
    ("architecture/runtime-units/example", "\nprocess\n", "\nconcurrent task\n", None),
    ("architecture/runtime-units/example", "\nprocess\n", "\ncaller-run operation\n", "corpus.field-value-invalid"),
    ("subsystem-design/components/example", "### role-kind\n\ninternal\n\n", "", "corpus.field-required"),
    ("subsystem-design/components/example", "\ninternal\n", "\nexternal consumer\n", "corpus.field-value-invalid"),
    ("subsystem-design/components/example", "\ninternal\n", "\n{{choose a value}}\n", "corpus.field-value-invalid"),
    ("subsystem-design/components/example", "\ninternal\n", "\nexternal dependency\n", None),
    ("subsystem-interfaces/interfaces/example", "### interface-kind\n\nAPI\n\n", "", "corpus.field-required"),
    ("subsystem-interfaces/interfaces/example", "\nAPI\n", "\nHTTP transport\n", "corpus.field-value-invalid"),
    ("subsystem-interfaces/interfaces/example", "- in-process", "- network", "corpus.field-value-invalid"),
    ("subsystem-interfaces/interfaces/example", "### process-locality\n\n- in-process\n\n", "", None),
    ("subsystem-interfaces/interfaces/example", "- in-process", "- in-process\n- cross-process", None),
    ("subsystem-interfaces/interfaces/example", "- in-process", "- in-process\n- in-process", "subsystem-interfaces.locality-repeated"),
    ("verification/tests/example", "### test-kind\n\nunit\n\n", "", "corpus.field-required"),
    ("verification/tests/example", "\nunit\n", "\nfuzz\n", "corpus.field-value-invalid"),
    ("verification/tests/example", "### test-description\n\nThe test calls intake twice on one in-memory request book.\n\n",
     "", "corpus.field-required"),
    ("domain/domain-participants/example", "### role-kind\n\nEnd user\n\n", "", "corpus.field-required"),
    ("domain/domain-participants/example", "End user", "Application developer", "corpus.field-value-invalid"),
    ("architecture/architectural-participants/adapter", "### classifications\n\n- internal\n\n",
     "", "corpus.field-required"),
    ("architecture/architectural-participants/adapter", "- internal", "- callback", "corpus.field-value-invalid"),
    ("architecture/architectural-participants/adapter", "- internal",
     "- internal\n- internal", "architecture.classification-repeated"),
    ("architecture/architectural-participants/adapter", "- internal",
     "- external dependency\n- external consumer", None),
    ("domain/domain-rules/example", "MUST reject", "must reject", "domain.rule-modal-required"),
    ("domain/domain-rules/example", "MUST reject", "SHOULD reject", "domain.rule-modal-required"),
    ("domain/domain-rules/example", "MUST reject the submission without changing", "MUST NOT change", None),
    ("domain/domain-rules/example", "MUST reject the submission without changing", "MUST not change", "domain.rule-modal-required"),
    ("domain/domain-rules/example", "MUST reject", "MUST reject or MAY retry", "domain.rule-modal-required"),
    ("domain/domain-rules/example", "desk MUST keep", "desk should keep", "domain.rule-title-modal-required"),
    ("domain/intentions/example", "# I want the original destination preserved", "# Preserve the destination", "domain.intention-title-voice"),
    ("domain/intentions/example", "# I want the original destination preserved", "# I want to", "domain.intention-title-voice"),
    ("domain/intentions/example", "# I want the original destination preserved", "# I want to keep the original destination", None),
])
def test_compact_classification_fields_and_rule_wording(tmp_path, facet, original, replacement, expected):
    """Exercise source decoding and rule wording; role attribution is a semantic review."""
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    path = corpus / (facet + ".md")
    content = path.read_text()
    assert original in content
    path.write_text(content.replace(original, replacement, 1))
    result = build_corpus(selection(corpus), tooling_root=ROOT).validation_result
    if expected:
        assert expected in {diagnostic["code"] for diagnostic in result["diagnostics"]}
    else:
        assert result["outcome"] == "pass", result["diagnostics"]


def test_domain_wording_reports_independent_title_and_statement_faults(tmp_path):
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    rule = corpus / "domain/domain-rules/example.md"
    rule.write_text(rule.read_text().replace("MUST", "should"))
    intention = corpus / "domain/intentions/example.md"
    intention.write_text(intention.read_text().replace("# I want ", "# Keep ", 1))
    report = build_corpus(selection(corpus), tooling_root=ROOT).validation_result
    assert {item["code"] for item in report["diagnostics"]} == {
        "domain.rule-modal-required", "domain.rule-title-modal-required", "domain.intention-title-voice",
    }


def policy_cases(graph, area):
    """Independent mutations of supported accounts, not generated assertions."""
    source = next(n for n in graph["nodes"] if n["node_kind"] == "aspect" and n["aspect_kind"].startswith(area + ":"))
    identity = source["id"]

    def case(mutate, codes):
        changed = deepcopy(graph)
        node = next(n for n in changed["nodes"] if n["id"] == identity)
        mutate(node, changed)
        return {"graph": changed, "codes": [area + "." + code for code in codes]}

    cases = [{"graph": graph, "codes": []}]
    cases.append(case(lambda n, g: n.update(evidence=[]), ["support-required"]))
    subject_field = next(k for k in source["content"] if k not in {"references", "qualifications"})
    cases.append(case(lambda n, g: n["content"][subject_field].update(_text="None."), ["account-required"]))

    def with_reference(node, target):
        node["content"]["references"] = {"_name": "references", "_heading": "references", "_level": 3, "_location": node["location"], "_type": "references", "_items": [{"$ref": target}]}

    cases.append(case(lambda n, g: with_reference(n, n["owner"]), ["reference-invalid"]))
    cases.append(case(lambda n, g: n.update(evidence=[n["owner"]]), ["evidence-invalid"]))

    def unrelated_reference(node, changed):
        target = {**deepcopy(node), "id": node["id"] + "-unrelated", "owner": node["owner"] + "-unrelated", "aspect_kind": "unrelated:subject:account"}
        changed["nodes"].append(target)
        with_reference(node, target["id"])

    cases.append(case(unrelated_reference, ["reference-invalid"]))
    if area == "verification":
        state = next(n for n in graph["nodes"]
                     if n.get("aspect_kind") == "state-management:state-elements:state-definition")
        cases.append(case(lambda n, g: with_reference(n, state["id"]), ["reference-invalid"]))

    def repeated_aspect(node, changed):
        changed["nodes"].append({**deepcopy(node), "id": node["id"] + "-duplicate"})

    cases.append(case(repeated_aspect, ["facet-aspects-invalid"]))

    def excess_kind(node, changed):
        facet = next(n for n in changed["nodes"] if n["id"] == node["owner"])
        changed["nodes"].append({**deepcopy(facet), "id": facet["id"] + "-extra", "facet_kind": area + ":extra-kind"})

    cases.append(case(excess_kind, ["kind-unregistered", "perspective-facets-invalid"]))

    def independent(node, changed):
        node["evidence"] = []
        node["content"][subject_field]["_text"] = "None."

    faults = ["support-required", "account-required"]
    cases.append(case(independent, faults))
    partial = case(independent, faults)
    partial["graph"]["complete"] = False
    cases.append(partial)
    # Optional context fields may be omitted independently of source support.
    optional = case(lambda n, g: [n["content"].pop(k, None) for k in ("references", "qualifications")], [])
    cases.append(optional)

    # A missing endpoint has no known state. The shared integrity engine owns
    # that fault; the area policy must not invent an unexamined account for it.
    missing_endpoint = deepcopy(graph)
    missing_endpoint["complete"] = False
    missing_endpoint["nodes"] = [n for n in missing_endpoint["nodes"] if n["id"] != identity]
    cases.append({"graph": missing_endpoint, "codes": []})

    missing_claim_support = deepcopy(graph)
    claim = next(c for c in missing_claim_support["claims"] if c["predicate"].startswith(area + ":"))
    claim.pop("context")
    claim["evidence"] = []
    cases.append({"graph": missing_claim_support, "codes": [area + ".relationship-context-required", area + ".relationship-evidence-required"]})
    if area == "subsystem-interfaces":
        # Counting distinct authored targets does not require a complete graph.
        for complete in (True, False):
            ambiguous = deepcopy(graph)
            ambiguous["complete"] = complete
            claim = next(c for c in ambiguous["claims"] if c["predicate"] == area + ":uses-interface")
            target = next(n for n in ambiguous["nodes"] if n["id"] == claim["target"])
            owner = next(n for n in ambiguous["nodes"] if n["id"] == target["owner"])
            second = {**deepcopy(target), "id": target["id"] + "-other", "owner": owner["id"] + "-other"}
            ambiguous["nodes"].extend([second, {**deepcopy(owner), "id": second["owner"]}])
            ambiguous["claims"].append({**deepcopy(claim), "id": claim["id"] + "-other", "target": second["id"]})
            cases.append({"graph": ambiguous, "codes": [area + ".exchange-interface-ambiguous"]})
    return cases


@pytest.mark.parametrize("manifest", MANIFESTS, ids=lambda p: p.parent.name)
def test_compact_policies_reject_overclaims_and_aggregate_faults(manifest, qualified, source_facts, tmp_path):
    metadata = load_yaml(manifest)
    area = metadata["id"].removeprefix("area:")
    source = source_facts
    legacy = deepcopy(source)
    doc = next(d for d in legacy["documents"] if f"/{area}/" in "/" + d["source"]["path"])
    text = doc["text"] + "\n```corpus\nform: aspect\n```\n"
    legacy["documents"] = [local_source(ROOT, ROOT / doc["source"]["path"], text=text)["documents"][0]]
    cases = policy_cases(qualified.graph_facts, area)
    # Native policy tests evaluate every mutation and expected diagnostic below.
    # Shared evaluator integration is qualified by the integrity suites.
    data = tmp_path / "examples.json"
    data.write_text(json.dumps({"compact_test": {"cases": cases, "source": source, "legacy_source": legacy, "allowed_areas": [area, *(item["target"].removeprefix("area:") for item in metadata["dependencies"])]}}))
    opa = opa_executable()
    capabilities = tmp_path / "capabilities.json"
    capabilities.write_text(json.dumps(deterministic_capabilities(opa)), encoding="utf-8")
    command = [opa, "test", "--timeout", "30s", "--capabilities", str(capabilities), str(data)]
    command.extend(str(p) for p in shared_policy_modules(ROOT))
    command.extend(str(manifest.parent / p["path"]) for p in metadata["policies"] + metadata["policy_tests"])
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_missing_source_support_survives_an_unrelated_reader_failure(tmp_path):
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    path = corpus / "architecture/runtime-units/example.md"
    text = path.read_text()
    before, rest = text.split("### evidence\n", 1)
    _, relationships = rest.split("## relationships", 1)
    path.write_text(before + "### evidence\n\nNo evidence supplied.\n\n## relationships" + relationships)
    verification = corpus / "verification/tests/example.md"
    verification.write_text(verification.read_text().replace("## verification-approach", "## misspelled-method"))
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    assert not result.graph_facts["complete"]
    assert result.validation_result["outcome"] == "fail"
    codes = {d["code"] for d in result.validation_result["diagnostics"]}
    assert {"corpus.kind-unregistered", "architecture.support-required"} <= codes


@pytest.mark.parametrize("mutation", [
    "missing-structure-and-representation",
    "wrong-endpoint", "missing-evidence", "reverse-dependency",
    "missing-perspective-dependency", "fatal-manifest",
])
def test_compact_reader_rejects_invalid_corpus_and_package(tmp_path, mutation):
    package, corpus = tmp_path / "compact", tmp_path / "model"
    shutil.copytree(PACKAGE, package)
    shutil.copytree(FIXTURE, corpus)
    if mutation == "missing-structure-and-representation":
        path = corpus / "state-management/state-elements/example.md"
        before, rest = path.read_text().split("### structure-and-representation\n", 1)
        _, after = rest.split("### state-operations", 1)
        path.write_text(before + "### state-operations" + after)
    elif mutation == "wrong-endpoint":
        path = corpus / "architecture/runtime-units/example.md"
        path.write_text(path.read_text().replace("architecture/architectural-participants/example.md#role-and-scope", "domain/intentions/example.md#intended-outcome"))
    elif mutation == "missing-evidence":
        path = corpus / "domain/intentions/example.md"
        path.write_text(path.read_text().replace("### evidence\n\n- [RequestBook.put](corpus:parcel-desk:put)", "### evidence\n\nNo evidence supplied."))
    elif mutation == "reverse-dependency":
        path = package / "semantic-areas/domain/manifest.yaml"
        content = load_yaml(path)
        content["dependencies"] = [{"target": "area:architecture", "accepts": "0.6.0"}]
        import yaml
        path.write_text(yaml.safe_dump(content))
    elif mutation == "missing-perspective-dependency":
        path = corpus / "corpus-context.yaml"
        content = load_yaml(path)
        next(p for p in content["perspective"] if p["semantic_area"] == "area:architecture")["depends_on"] = []
        import yaml
        path.write_text(yaml.safe_dump(content))
    else:
        (package / "semantic-areas/domain/manifest.yaml").write_text("id: [broken\n")
    result = build_corpus(selection(corpus, package), tooling_root=ROOT)
    assert result.validation_result["outcome"] == "fail"
    codes = {d["code"] for d in result.validation_result["diagnostics"]}
    expected = {
        "missing-structure-and-representation": "corpus.field-required",
        "wrong-endpoint": "corpus.reference-kind-invalid",
        "missing-evidence": "domain.support-required",
        "reverse-dependency": "corpus.area-dependency-cycle",
        "missing-perspective-dependency": "corpus.reference-dependency-invalid",
        "fatal-manifest": "corpus.manifest-unreadable",
    }
    assert expected[mutation] in codes, codes
    if mutation == "fatal-manifest":
        assert not any(c.startswith("domain.") for c in codes)


def test_compact_package_does_not_load_detailed_definitions(tmp_path):
    # This minimal tooling root exercises area loading, not an installer package.
    tooling = tmp_path / "tooling"
    for relative in ("contracts", "product/design", "src/continuous_assurance/source_layouts"):
        shutil.copytree(ROOT / relative, tooling / relative)
    shutil.copy2(
        ROOT / "product/product-requirements.md",
        tooling / "product/product-requirements.md",
    )
    package = tooling / "modelers/compact"
    shutil.copytree(PACKAGE, package)
    assert not (tooling / "modelers/detailed").exists()
    result = build_corpus(selection(package / "qualification/fixtures/parcel-desk/model", package), tooling_root=tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    assert all("modelers/detailed" not in f["path"] for f in result.graph_facts["inputs"]["files"])


@pytest.mark.parametrize("mutation", ["reversed-offering", "organizing-purpose"])
def test_relationships_reject_misdirected_claims(tmp_path, mutation):
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    if mutation == "reversed-offering":
        path = corpus / "subsystem-design/components/example.md"
        lines = path.read_text().splitlines()
        index = next(i for i, line in enumerate(lines) if "| subsystem-design:offers-capability |" in line)
        cells = [cell.strip() for cell in lines[index].strip("|").split("|")]
        cells[1], cells[3] = cells[3], cells[1]
        lines[index] = "| " + " | ".join(cells) + " |"
        path.write_text("\n".join(lines) + "\n")
    elif mutation == "organizing-purpose":
        path = corpus / "verification/tests/example.md"
        path.write_text(path.read_text().replace(
            "domain/domain-rules/example.md#rule-definition",
            "domain/purpose-and-scope/example.md#purpose-and-context",
        ))
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    assert result.validation_result["outcome"] == "fail"
    codes = {item["code"] for item in result.validation_result["diagnostics"]}
    assert "corpus.reference-kind-invalid" in codes, codes


@pytest.mark.parametrize("bindings", [0, 2])
def test_exchange_allows_a_gap_but_rejects_two_distinct_interfaces(tmp_path, bindings):
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    exchange = corpus / "subsystem-interfaces/exchanges/example.md"
    row = next(line for line in exchange.read_text().splitlines() if "| subsystem-interfaces:uses-interface |" in line)
    if bindings == 0:
        text = exchange.read_text().replace(row + "\n", "")
        text = text.replace("### evidence\n\n", "### qualifications\n\n- The canonical interface correspondence has not been retained in this variant; the local exchange meaning and source evidence remain available.\n\n### evidence\n\n", 1)
        exchange.write_text(text)
    else:
        interface = corpus / "subsystem-interfaces/interfaces/example.md"
        (interface.parent / "second.md").write_text(
            interface.read_text().replace("# Request submission API", "# Alternative submission API", 1)
            .replace("/interfaces/example.md#", "/interfaces/second.md#")
        )
        exchange.write_text(exchange.read_text() + row.replace("| uses-interface-interfaces |", "| another-interface |", 1).replace("/interfaces/example.md#", "/interfaces/second.md#") + "\n")
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    codes = {d["code"] for d in result.validation_result["diagnostics"]}
    if bindings == 0:
        assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    else:
        assert codes == {"subsystem-interfaces.exchange-interface-ambiguous"}


def test_callback_fixture_preserves_unresolved_provider_and_local_state():
    corpus = PACKAGE / "qualification/fixtures/callback-converter/model"
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    graph = result.graph_facts
    interface = next(n for n in graph["nodes"] if n.get("aspect_kind") == "subsystem-interfaces:interfaces:interface-definition")
    assert interface["content"]["interface-kind"]["_text"] == "callback"
    predicates = {claim["predicate"] for claim in graph["claims"]}
    assert "subsystem-interfaces:binds-consumer" in predicates
    assert "subsystem-interfaces:binds-provider" not in predicates
    assert "subsystem-design:participates-in-exchange" in predicates
    assert "verification:targets-for-testing" in predicates
    assert not any(n.get("facet_kind") == "architecture:runtime-units" for n in graph["nodes"])
    assert len({n["facet_kind"] for n in graph["nodes"] if n["node_kind"] == "facet"}) == 12
    assert len({n["aspect_kind"] for n in graph["nodes"] if n["node_kind"] == "aspect"}) == 13


def test_verification_does_not_claim_proof(tmp_path):
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    check = corpus / "verification/tests/example.md"
    check.write_text(check.read_text().replace("verification:targets-for-testing", "verification:proves"))
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    assert result.validation_result["outcome"] == "fail"
    assert "corpus.predicate-unregistered" in {d["code"] for d in result.validation_result["diagnostics"]}


@pytest.mark.parametrize("target", [
    "domain/intentions/example.md#intended-outcome",
    "architecture/architectural-participants/example.md#role-and-scope",
    "subsystem-design/components/example.md#role-and-implementation",
    "subsystem-interfaces/exchanges/example.md#exchange-behavior",
    "state-management/state-elements/example.md#state-definition",
    "state-management/state-elements/example.md#state-implementation",
])
def test_verification_target_scope_excludes_both_state_aspects(tmp_path, target):
    # Synthetic claims exercise endpoint rules, not intent in the parcel source.
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    state_target = target.startswith("state-management/")
    if state_target:
        # Let the compiler resolve the State reference so it can check the
        # predicate endpoint. The area manifest independently rejects this dependency.
        context_path = corpus / "corpus-context.yaml"
        context = load_yaml(context_path)
        verification = next(p for p in context["perspective"] if p["semantic_area"] == "area:verification")
        verification["depends_on"].append({"target": "parcel-desk:state-management"})
        context_path.write_text(json.dumps(context))
    check = corpus / "verification/tests/example.md"
    text = check.read_text().split("## relationships", 1)[0]
    check.write_text(text + "## relationships\n\n"
        "| Key | Source | Predicate | Target | Context | Conditions | Evidence |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
        "| intended-target | [Test](corpus:/verification/tests/example.md#verification-approach) "
        f"| verification:targets-for-testing | [Target](corpus:/{target}) "
        "| Synthetic intended-target correspondence for endpoint qualification. | None. "
        "| [Test scenario](corpus:parcel-desk:check) |\n")
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    if state_target:
        assert result.validation_result["outcome"] == "fail"
        codes = {d["code"] for d in result.validation_result["diagnostics"]}
        assert {"corpus.reference-kind-invalid", "corpus.dependency-direction-invalid"} <= codes, codes
    else:
        assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]


def test_verification_cannot_bypass_state_target_scope_with_a_content_reference(tmp_path):
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    check = corpus / "verification/tests/example.md"
    check.write_text(check.read_text().replace("### evidence", "### references\n\n"
        "- [State](corpus:/state-management/state-elements/example.md#state-definition)\n\n### evidence", 1))
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    assert result.validation_result["outcome"] == "fail"
    assert "corpus.reference-dependency-invalid" in {d["code"] for d in result.validation_result["diagnostics"]}


@pytest.mark.parametrize("area,facet,aspect,predicate", [
    ("architecture", "architectural-participants", "role-and-scope", "part-of-participant"),
    ("architecture", "runtime-units", "execution-context", "nested-in-runtime"),
    *(("subsystem-design", "components", "role-and-implementation", name)
      for name in ("part-of", "specializes", "delegates-to")),
])
@pytest.mark.parametrize("cycle", [False, True], ids=["one-way", "cycle"])
def test_compact_structure_uses_declared_cycle_constraints(tmp_path, area, facet, aspect, predicate, cycle):
    # Synthetic occurrences qualify graph shape, not claims about the desk source.
    corpus = tmp_path / "model"
    shutil.copytree(FIXTURE, corpus)
    subject = corpus / area / facet / "example.md"
    other = subject.with_name("synthetic-other.md")
    account = subject.read_text().split("## relationships", 1)[0]
    table = (
        "## relationships\n\n"
        "| Key | Source | Predicate | Target | Context | Conditions | Evidence |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
    )

    def row(source, target):
        return (
            f"| structure | [Source](corpus:/{area}/{facet}/{source}.md#{aspect}) "
            f"| {area}:{predicate} "
            f"| [Target](corpus:/{area}/{facet}/{target}.md#{aspect}) "
            "| Synthetic graph-shape case for the declared endpoint and cycle constraints. "
            "| None. | [Fixture construction](corpus:parcel-desk:construct) |\n"
        )

    subject.write_text(account + table + row("example", "synthetic-other"))
    other_account = "# Synthetic second occurrence\n" + account.split("\n", 1)[1]
    other.write_text(other_account + table + (row("synthetic-other", "example") if cycle else ""))
    result = build_corpus(selection(corpus), tooling_root=ROOT)
    diagnostics = result.validation_result["diagnostics"]
    forbidden_cycle = cycle and predicate != "delegates-to"
    assert {d["code"] for d in diagnostics} == ({"corpus.relationship-cycle"} if forbidden_cycle else set())
    assert result.validation_result["outcome"] == ("fail" if forbidden_cycle else "pass")

    if predicate == "delegates-to" and not cycle:
        subject.write_text(account + table + row("example", "example"))
        self_reference = build_corpus(selection(corpus), tooling_root=ROOT).validation_result
        assert {d["code"] for d in self_reference["diagnostics"]} == {"subsystem-design.delegation-self"}
