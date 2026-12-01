"""Qualify captured policies with real loader, front end, compiler, and OPA.

Fresh Git fixtures establish package interoperability and result coverage. The
colocated Rego suites separately exercise universal rules on independent facts.
"""

from copy import deepcopy
from dataclasses import replace
import os
import shutil

import pytest

from continuous_assurance.corpus_compiler import compilation_selection, compile_sources
from continuous_assurance.corpus_markdown import parse_sources
from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import canonical_json
from continuous_assurance.integrity_engine import (
    evaluate_graph,
    evaluate_source,
    integrity_selection,
    prepare_policies,
    validation_result,
)


@pytest.fixture
def integrity_inputs(compilation_inputs, repository):
    directory = "contracts/continuous-assurance/validation-policy"
    shutil.copytree(repository / directory, compilation_inputs.tooling / directory)
    compilation_inputs.selection = compilation_selection(
        integrity_selection(compilation_inputs.selection)
    )
    return compilation_inputs


def prepare(inputs):
    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    facts, errors = parse_sources(loaded)
    compiled = compile_sources(
        loaded, facts, tooling_root=inputs.tooling, diagnostics=errors
    )
    plan = prepare_policies(loaded, tooling_root=inputs.tooling)
    return plan, compiled


def evaluate(inputs, plan, compiled):
    source = evaluate_source(compiled.source_facts, plan, tooling_root=inputs.tooling)
    graph = evaluate_graph(compiled.graph_facts, plan, tooling_root=inputs.tooling)
    report = validation_result(
        source,
        graph,
        compilation_complete=bool(
            compiled.graph_facts and compiled.graph_facts["complete"]
        ),
        diagnostics=compiled.diagnostics,
    )
    assert validate_payload(inputs.tooling, "validation-result", report) == []
    return source, graph, report


def test_complete_candidate_passes_without_mutation(integrity_inputs):
    inputs = integrity_inputs
    before = inputs.git("status", "--porcelain")
    plan, compiled = prepare(inputs)
    original = deepcopy(compiled.graph_facts)
    source, graph, report = evaluate(inputs, plan, compiled)
    assert report["outcome"] == "pass", report
    assert report["coverage"] == "complete"
    assert report["phases"] == ["source", "compilation", "graph"]
    assert source.complete and graph.complete
    assert len(graph.completed) >= 7
    assert all(
        bundle.origin and bundle.origin.binding() in plan.inputs["files"]
        for bundle in plan.bundles
    )
    assert compiled.graph_facts == original
    assert inputs.git("status", "--porcelain") == before == ""
    assert canonical_json(evaluate(inputs, plan, compiled)[2]) == canonical_json(report)


def test_complete_graph_can_fail_content_validation(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    assert compiled.graph_facts["complete"]
    # The structural decoder rejects unknown value-set members. Supply a
    # candidate graph directly to exercise the integrity consumer's own rule.
    candidate = deepcopy(compiled.graph_facts)
    choice = next(
        n
        for n in candidate["nodes"]
        if n.get("aspect_kind") == "architecture:decision:choice"
    )
    choice["content"]["disposition"]["_text"] = "nonsense"
    compiled = replace(compiled, graph_facts=candidate)
    _, graph, report = evaluate(inputs, plan, compiled)
    assert graph.complete
    assert report["coverage"] == "complete" and report["outcome"] == "fail"
    assert "architecture.decision-disposition-invalid" in {
        d["code"] for d in report["diagnostics"]
    }


def test_invalid_structural_field_leaves_source_coverage_partial(integrity_inputs):
    inputs = integrity_inputs
    inputs.edit(
        "architecture/decision/queue-capacity.md", "\nadopted\n", "\nnonsense\n"
    )
    plan, compiled = prepare(inputs)
    source, _, report = evaluate(inputs, plan, compiled)
    assert not source.complete and not compiled.graph_facts["complete"]
    assert "source-declarations" in source.blocked
    assert report["coverage"] == "partial" and report["outcome"] == "fail"
    assert "corpus.field-value-invalid" in {d["code"] for d in source.diagnostics}


def test_source_phase_uses_resolved_captured_model_bindings(integrity_inputs):
    inputs = integrity_inputs
    model = inputs.tooling / "modelers/compact/semantic-areas/architecture/semantic-model.md"
    resolved = model.parent / "explanations/resolved-model.md"
    resolved.parent.mkdir(exist_ok=True)
    model.rename(resolved)
    model.symlink_to("explanations/" + resolved.name)
    plan, compiled = prepare(inputs)
    assert dict(plan.area_models)["area:architecture"].path.endswith(
        "resolved-model.md"
    )
    resolved.write_text("changed after capture")
    assert evaluate(inputs, plan, compiled)[2]["outcome"] == "pass"


def test_captured_policies_do_not_reread_changed_files(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    baseline = evaluate(inputs, plan, compiled)[2]
    for item in plan.captures:
        if item.source.path.endswith(".rego"):
            ((inputs.selection.area_root if item.source.repository == "repo:semantic-areas" else inputs.tooling) / item.source.path).write_text("invalid Rego after capture")
    assert evaluate(inputs, plan, compiled)[2] == baseline
    assert baseline["outcome"] == "pass"


def test_shared_preparation_diagnostic_keeps_its_identity_across_phases(
    integrity_inputs,
):
    import yaml
    from tools.yaml_loader import load_yaml

    inputs = integrity_inputs
    path = inputs.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml"
    manifest = load_yaml(path)
    manifest["dependencies"][0]["accepts"] = ">=0.5.0 <0.6.0"
    path.write_text(yaml.safe_dump(manifest))
    plan, compiled = prepare(inputs)
    original = [
        d for d in plan.diagnostics if d["code"] == "corpus.area-selection-invalid"
    ]
    assert len(original) == 1 and "location" not in original[0]
    source, graph, report = evaluate(inputs, plan, compiled)
    for diagnostics in (source.diagnostics, graph.diagnostics, report["diagnostics"]):
        assert [
            d for d in diagnostics if d["code"] == "corpus.area-selection-invalid"
        ] == original


def test_mixed_source_graph_and_policy_inputs_stop_dependent_work(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    bad = deepcopy(compiled.graph_facts)
    bad["inputs"]["repositories"][0]["revision"] = "b" * 40
    result = evaluate_graph(bad, plan, tooling_root=inputs.tooling)
    assert not result.complete and not result.completed
    assert {d["code"] for d in result.diagnostics} == {"corpus.integrity-input-invalid"}


def test_missing_target_preserves_independent_findings_and_partial_coverage(
    integrity_inputs,
):
    inputs = integrity_inputs
    inputs.edit(
        "corpus-context.yaml",
        "target: queue-system:domain",
        "target: queue-system:missing",
    )
    plan, compiled = prepare(inputs)
    assert not compiled.graph_facts["complete"]
    _, graph, report = evaluate(inputs, plan, compiled)
    assert not graph.complete and report["coverage"] == "partial"
    codes = {d["code"] for d in report["diagnostics"]}
    assert "corpus.graph-reference-unresolved" in codes
    assert "corpus.dependency-version-invalid" not in codes


def test_missing_required_value_definition_blocks_coverage(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    graph = deepcopy(compiled.graph_facts)
    graph["registries"] = [
        r for r in graph["registries"] if r["category"] != "value-set"
    ]
    result = evaluate_graph(graph, plan, tooling_root=inputs.tooling)
    assert "architecture.value-definition-unavailable" in {
        d["code"] for d in result.diagnostics
    }
    assert "architecture.value-definition-unavailable" in result.blocked
    assert not result.complete


def test_warning_does_not_fail_complete_validation(integrity_inputs):
    inputs = integrity_inputs
    path = inputs.tooling / "modelers/compact/semantic-areas/architecture/validation-policy/source.rego"
    path.write_text(
        'package corpus_examples.architecture.source\nimport rego.v1\ndiagnostics := {{"owner":"architecture", "code":"architecture.advisory", "severity":"warning", "message":"Review suggested."}}\n'
    )
    # The example area has no source policy. Bind this substitute
    # explicitly so the test still exercises source-phase warning semantics.
    import yaml
    from tools.yaml_loader import load_yaml

    manifest = inputs.tooling / "modelers/compact/semantic-areas/architecture/manifest.yaml"
    definition = load_yaml(manifest)
    definition["policies"].append(
        {
            "path": "validation-policy/source.rego",
            "phase": "source",
            "entrypoint": "data.corpus_examples.architecture.source.diagnostics",
        }
    )
    manifest.write_text(yaml.safe_dump(definition))
    plan, compiled = prepare(inputs)
    report = evaluate(inputs, plan, compiled)[2]
    assert report["outcome"] == "pass" and report["coverage"] == "complete"
    assert any(d["severity"] == "warning" for d in report["diagnostics"])


def test_unusable_graph_boundary_is_never_a_pass(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    source = evaluate_source(compiled.source_facts, plan, tooling_root=inputs.tooling)
    graph = evaluate_graph(None, plan, tooling_root=inputs.tooling)
    report = validation_result(source, graph, compilation_complete=False)
    assert report["coverage"] == "partial" and report["outcome"] == "incomplete"
    assert graph.completed == ()


@pytest.mark.parametrize("phase", ["source", "graph"])
def test_malformed_envelope_stops_policy_execution(
    integrity_inputs, monkeypatch, phase
):
    inputs = integrity_inputs
    plan, _ = prepare(inputs)
    monkeypatch.setattr(
        "continuous_assurance.integrity_engine.engine.evaluate_bundle",
        lambda *a, **kw: pytest.fail("Unusable facts reached OPA"),
    )
    operation = evaluate_source if phase == "source" else evaluate_graph
    result = operation({}, plan, tooling_root=inputs.tooling)
    assert not result.complete and result.completed == ()
    assert {d["code"] for d in result.diagnostics} == {"corpus.schema-invalid"}


@pytest.mark.parametrize(
    "fault", ["text", "omission", "metadata-text", "metadata-omission", "scope"]
)
def test_source_capture_and_scope_cannot_be_relabelled(integrity_inputs, fault):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    facts = deepcopy(compiled.source_facts)
    kwargs = {}
    if fault == "text":
        facts["documents"][0]["text"] += "\n"
    elif fault == "omission":
        facts["documents"].pop()
    elif fault == "metadata-text":
        facts["metadata"][0]["text"] += "\n"
    elif fault == "metadata-omission":
        facts["metadata"].pop()
    else:
        kwargs["scope"] = {"perspectives": [], "files": []}
    result = evaluate_source(facts, plan, tooling_root=inputs.tooling, **kwargs)
    assert not result.complete
    assert "corpus.integrity-input-invalid" in {d["code"] for d in result.diagnostics}


def test_equivalent_scope_order_is_canonical_and_does_not_mutate_callers(
    integrity_inputs,
):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    perspectives = sorted(
        n["id"]
        for n in compiled.graph_facts["nodes"]
        if n["node_kind"] == "perspective"
    )
    scope = {
        "perspectives": perspectives,
        "files": [f.binding() for f in sorted(plan.corpus_files)],
    }
    reversed_scope = {key: list(reversed(values)) for key, values in scope.items()}
    before = deepcopy(reversed_scope)
    source = evaluate_source(
        compiled.source_facts, plan, reversed_scope, tooling_root=inputs.tooling
    )
    graph = evaluate_graph(
        compiled.graph_facts, plan, scope, tooling_root=inputs.tooling
    )
    assert source.complete and graph.complete
    assert source.scope == graph.scope == scope
    assert reversed_scope == before
    assert (
        validation_result(source, graph, compilation_complete=True)["outcome"] == "pass"
    )


def test_duplicate_scope_files_are_rejected(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    scope = {"perspectives": [], "files": [f.binding() for f in plan.corpus_files]}
    scope["files"].append(scope["files"][0])
    result = evaluate_graph(
        compiled.graph_facts, plan, scope, tooling_root=inputs.tooling
    )
    assert not result.complete and result.completed == ()
    assert {d["code"] for d in result.diagnostics} == {"corpus.integrity-input-invalid"}


@pytest.mark.parametrize(
    "fault", ["yaml", "empty", "missing-key", "dependency-shape", "recursion"]
)
def test_unusable_captured_area_manifest_is_a_blocking_diagnostic(
    integrity_inputs, monkeypatch, fault
):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    source = plan.inputs["areas"][0]["manifest"]
    contents = {
        "yaml": b"dependencies: [",
        "empty": b"",
        "missing-key": b"{}",
        "dependency-shape": b"dependencies: [null]",
        "recursion": b"raise recursion error",
    }
    content = contents[fault]
    plan = replace(
        plan,
        captures=tuple(
            replace(item, content=content) if item.source.binding() == source else item
            for item in plan.captures
        ),
    )
    if fault == "recursion":
        from continuous_assurance import yaml_loader

        original = yaml_loader.load_yaml_bytes

        def decode(captured):
            if captured == content:
                raise RecursionError("YAML nesting exhausted")
            return original(captured)

        monkeypatch.setattr(yaml_loader, "load_yaml_bytes", decode)
    result = evaluate_graph(compiled.graph_facts, plan, tooling_root=inputs.tooling)
    assert not result.complete
    assert "corpus.policy-selection-invalid" in result.blocked
    assert "data.corpus.integrity.dependencies.diagnostics" in result.blocked
    assert "data.corpus.integrity.dependencies.diagnostics" not in result.completed
    assert "data.corpus.integrity.kinds.diagnostics" in result.completed
    # Replacing the capture can also invalidate its original source spans;
    # independent location checks still run and retain that evidence.
    assert {d["code"] for d in result.diagnostics} <= {
        "corpus.policy-selection-invalid",
        "corpus.graph-location-invalid",
    }
    findings = [
        d for d in result.diagnostics if d["code"] == "corpus.policy-selection-invalid"
    ]
    assert len(findings) == 1
    finding = findings[0]
    assert {key: finding["location"][key] for key in source} == source


def test_changed_phase_identity_cannot_produce_a_pass(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    source, graph, _ = evaluate(inputs, plan, compiled)
    other = deepcopy(graph.inputs)
    other["repositories"][0]["revision"] = "b" * 40
    report = validation_result(
        source, replace(graph, inputs=other), compilation_complete=True
    )
    assert report["outcome"] == "fail" and report["coverage"] == "partial"
    assert report["phases"] == []
    assert "corpus.integrity-input-invalid" in {
        d["code"] for d in report["diagnostics"]
    }


def test_rule_group_failure_does_not_suppress_independent_groups(integrity_inputs):
    inputs = integrity_inputs
    (
        inputs.tooling
        / "contracts/continuous-assurance/validation-policy/integrity/relationships.rego"
    ).write_text("invalid policy")
    plan, compiled = prepare(inputs)
    graph = evaluate_graph(compiled.graph_facts, plan, tooling_root=inputs.tooling)
    assert "data.corpus.integrity.relationships.diagnostics" in graph.blocked
    assert "data.corpus.integrity.dependencies.diagnostics" in graph.completed
    assert "data.corpus.integrity.structure.diagnostics" in graph.completed
    assert "corpus.policy-evaluation-failed" in {d["code"] for d in graph.diagnostics}
    finding = next(
        d for d in graph.diagnostics if d["code"] == "corpus.policy-evaluation-failed"
    )
    assert finding["location"]["repository"] == "repo:tooling"
    assert (
        finding["location"]["path"]
        == "contracts/continuous-assurance/validation-policy/manifest.yaml"
    )


@pytest.mark.parametrize("fault", ["invalid-prerequisite", "failed-native-check"])
@pytest.mark.parametrize("shared_entrypoint", [False, True])
def test_area_binding_failures_preserve_independent_entries(integrity_inputs, fault, shared_entrypoint):
    import yaml
    from tools.yaml_loader import load_yaml

    inputs = integrity_inputs
    root = inputs.tooling / "modelers/compact/semantic-areas/architecture"
    manifest = load_yaml(root / "manifest.yaml")
    index, first = next((i, b) for i, b in enumerate(manifest["policies"]) if b["phase"] == "graph")
    # Keep the fixture's two-module shared decision in one variant. A real
    # dependent finding proves an alias cannot execute the blocked decision.
    dependent = '{"owner":"architecture", "code":"architecture.dependent", "severity":"error", "message":"Dependent entry ran"}'
    if shared_entrypoint:
        module = root / first["path"]
        module.write_text(module.read_text() + f"\ndiagnostics contains {dependent}\n")
    else:
        first["entrypoint"] = "data.architecture.requiring"
    if fault == "invalid-prerequisite":
        first["prerequisite_codes"] = ["architecture.absent-literal"]
    else:
        first["requires_checks"] = ["source-locations"]
    manifest["policies"].append({"path":"validation-policy/independent.rego", "phase":"graph", "entrypoint":"data.architecture.independent"})
    (root / "validation-policy/independent.rego").write_text('''package architecture
import rego.v1
requiring := {DEPENDENT}
independent := {{"owner":"architecture", "code":"architecture.independent", "severity":"error", "message":"Independent entry ran"}}
'''.replace("DEPENDENT", dependent))
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    plan, compiled = prepare(inputs)
    facts = deepcopy(compiled.graph_facts)
    if fault == "failed-native-check":
        facts["nodes"][0]["location"]["path"] = "not-captured.md"
    result = evaluate_graph(facts, plan, tooling_root=inputs.tooling)
    assert "data.architecture.independent" in result.completed
    assert first["entrypoint"] not in result.completed
    assert not set(result.completed) & set(result.blocked)
    assert all(d["code"] != "architecture.dependent" for d in result.diagnostics)
    assert any(d["code"] == "architecture.independent" for d in result.diagnostics)
    assert not result.complete
    if fault == "invalid-prerequisite":
        finding = next(d for d in plan.diagnostics if d["code"] == "corpus.policy-selection-invalid")
        assert finding["pointer"] == f"/policies/{index}/prerequisite_codes"
        assert finding["location"]["repository"] == "repo:semantic-areas"
        assert finding["location"]["path"] == "architecture/manifest.yaml"
    else:
        assert first["entrypoint"] in result.blocked


def test_captured_definition_and_module_prerequisites_are_enforced(integrity_inputs):
    inputs = integrity_inputs
    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    loaded.areas[0].definition["version"] = "0.9.0"
    plan = prepare_policies(loaded, tooling_root=inputs.tooling)
    assert "corpus.policy-selection-invalid" in {d["code"] for d in plan.diagnostics}
    assert plan.blocked
    assert any(bundle.owner == "domain" for bundle in plan.bundles)


def test_missing_shared_member_blocks_only_its_dependents(integrity_inputs):
    inputs = integrity_inputs
    (
        inputs.tooling
        / "contracts/continuous-assurance/validation-policy/integrity/relationships.rego"
    ).unlink()
    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    plan = prepare_policies(loaded, tooling_root=inputs.tooling)
    assert "corpus.policy-selection-invalid" in {d["code"] for d in plan.diagnostics}
    entrypoints = {b.entrypoint for bundle in plan.bundles for b in bundle.bindings}
    assert "data.corpus.integrity.relationships.diagnostics" not in entrypoints
    assert "data.corpus.integrity.dependencies.diagnostics" in entrypoints


@pytest.mark.parametrize("fault", ["span", "reference-span", "reference-pointer", "area-dependency"])
def test_graph_locations_and_area_declarations_match_captured_inputs(
    integrity_inputs, fault
):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    graph = deepcopy(compiled.graph_facts)
    if fault in {"span", "reference-span"}:
        record = graph["nodes" if fault == "span" else "content_references"][0]
        record["location"]["span"]["end"]["line"] = 999999
        expected = "corpus.graph-location-invalid"
    elif fault == "reference-pointer":
        graph["content_references"][0]["pointer"] = "/content/absent"
        expected = "corpus.graph-structure-invalid"
    else:
        edge = next(
            e
            for e in graph["structural_edges"]
            if e["predicate"] == "depends-on" and e["source"].startswith("area:")
        )
        edge["accepts"] = ">=0.1.0 <0.3.0"
        expected = "corpus.graph-structure-invalid"
    result = evaluate_graph(graph, plan, tooling_root=inputs.tooling)
    assert expected in {d["code"] for d in result.diagnostics}
    assert not result.complete
    if fault == "area-dependency":
        assert "area-dependencies" in result.completed
        assert "data.corpus.integrity.dependencies.diagnostics" in result.blocked
        assert "data.corpus.integrity.dependencies.diagnostics" not in result.completed
        assert "data.corpus.integrity.kinds.diagnostics" in result.completed
        assert "corpus.dependency-version-invalid" not in {
            d["code"] for d in result.diagnostics
        }


@pytest.mark.parametrize("field", ["version"])
def test_uncheckable_dependency_versions_block_coverage(integrity_inputs, field):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    graph = deepcopy(compiled.graph_facts)
    next(n for n in graph["nodes"] if n["id"] == "queue-system:domain")[
        "content"
    ][field] = "0.1"
    result = evaluate_graph(graph, plan, tooling_root=inputs.tooling)
    assert "corpus.dependency-prerequisite-invalid" in result.blocked
    assert not result.complete
    assert "corpus.dependency-version-invalid" not in {
        d["code"] for d in result.diagnostics
    }


def test_policy_location_failure_blocks_without_a_native_finding(
    integrity_inputs, monkeypatch
):
    from continuous_assurance.integrity_engine import engine

    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    graph = deepcopy(compiled.graph_facts)
    graph["nodes"][0]["location"]["path"] = "not-captured.md"
    monkeypatch.setattr(
        engine,
        "GRAPH_CHECKS",
        tuple(
            (
                replace(check, evaluate=lambda *args: [])
                if check.name == "source-locations"
                else check
            )
            for check in engine.GRAPH_CHECKS
        ),
    )
    result = evaluate_graph(graph, plan, tooling_root=inputs.tooling)
    assert "corpus.graph-location-invalid" in result.blocked
    assert "data.corpus.integrity.provenance.diagnostics" in result.completed
    assert not result.complete


@pytest.mark.parametrize("owner", ["corpus", "architecture"])
@pytest.mark.parametrize("fault", ["typo", "newline", "comment", "native-check"])
def test_prerequisite_bindings_reject_unusable_declarations(
    integrity_inputs, owner, fault
):
    import yaml
    from tools.yaml_loader import load_yaml

    inputs = integrity_inputs
    path = inputs.tooling / (
        "contracts/continuous-assurance/validation-policy/manifest.yaml"
        if owner == "corpus"
        else "modelers/compact/semantic-areas/architecture/manifest.yaml"
    )
    value = load_yaml(path)
    check = value["checks" if owner == "corpus" else "policies"][0]
    if fault == "native-check":
        check["requires_checks"] = ["unknown-check"]
    else:
        code = owner + ".misspelled-prerequisite"
        check["prerequisite_codes"] = [code + ("\n" if fault == "newline" else "")]
        if fault == "comment":
            module = path.parent / check["path"]
            module.write_text(module.read_text() + '\n# "' + code + '"\n')
    path.write_text(yaml.safe_dump(value))
    plan, compiled = prepare(inputs)
    assert plan.blocked
    assert evaluate(inputs, plan, compiled)[2]["coverage"] == "partial"


@pytest.mark.parametrize(
    "outside_root, expected",
    [(True, "corpus.input-path-invalid"), (False, "corpus.member-outside-package")],
)
def test_shared_policy_paths_cannot_escape_the_tooling_package(
    integrity_inputs, tmp_path, outside_root, expected
):
    inputs = integrity_inputs
    member = (
        inputs.tooling
        / "contracts/continuous-assurance/validation-policy/integrity/relationships.rego"
    )
    outside = (tmp_path if outside_root else inputs.tooling) / "outside.rego"
    outside.write_bytes(member.read_bytes())
    member.unlink()
    member.symlink_to(os.path.relpath(outside, member.parent))
    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    assert expected in {d["code"] for d in loaded.diagnostics}
    assert prepare_policies(loaded, tooling_root=inputs.tooling).blocked


@pytest.mark.parametrize(
    "fault", ["missing", "yaml", "shape", "path", "duplicate-entrypoint"]
)
def test_unusable_shared_suite_cannot_establish_complete_coverage(
    integrity_inputs, fault
):
    from tools.yaml_loader import load_yaml
    import yaml

    inputs = integrity_inputs
    manifest = (
        inputs.tooling
        / "contracts/continuous-assurance/validation-policy/manifest.yaml"
    )
    if fault == "missing":
        manifest.unlink()
    elif fault == "yaml":
        manifest.write_text("checks: [")
    else:
        suite = load_yaml(manifest)
        if fault == "shape":
            suite["checks"] = "not policy bindings"
        elif fault == "path":
            suite["checks"][0]["path"] = "../outside.rego"
        else:
            suite["checks"].append(suite["checks"][0])
        manifest.write_text(yaml.safe_dump(suite))
    loaded = load_sources(inputs.selection, tooling_root=inputs.tooling)
    plan = prepare_policies(loaded, tooling_root=inputs.tooling)
    assert plan.blocked and plan.diagnostics


def test_resolved_policy_symlink_uses_its_captured_target(integrity_inputs):
    inputs = integrity_inputs
    root = inputs.tooling / "contracts/continuous-assurance/validation-policy/integrity"
    original = root / "relationships.rego"
    target = root / "relationships-implementation.rego"
    original.rename(target)
    original.symlink_to(target.name)
    plan, compiled = prepare(inputs)
    assert any(
        item.source.path.endswith("relationships-implementation.rego")
        for bundle in plan.bundles
        for item in bundle.modules
    )
    target.unlink()
    assert evaluate(inputs, plan, compiled)[2]["outcome"] == "pass"


@pytest.mark.parametrize("phase", ["source", "graph"])
def test_requested_perspective_must_exist_in_the_checked_scope(integrity_inputs, phase):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    scope = {
        "perspectives": ["queue-system:missing"],
        "files": [f.binding() for f in plan.corpus_files],
    }
    operation, facts = (
        (evaluate_source, compiled.source_facts)
        if phase == "source"
        else (evaluate_graph, compiled.graph_facts)
    )
    result = operation(facts, plan, scope, tooling_root=inputs.tooling)
    assert not result.complete
    assert "corpus.integrity-input-invalid" in {d["code"] for d in result.diagnostics}


@pytest.mark.parametrize("phase", ["source", "graph"])
def test_partial_facts_do_not_claim_requested_perspectives_are_absent(
    integrity_inputs, phase
):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    facts = deepcopy(
        compiled.source_facts if phase == "source" else compiled.graph_facts
    )
    facts["complete"] = False
    if phase == "graph":
        facts.update(nodes=[], claims=[], structural_edges=[], content_references=[])
    scope = {
        "files": [f.binding() for f in plan.corpus_files],
        "perspectives": ["queue-system:not-yet-projected"],
    }
    operation = evaluate_source if phase == "source" else evaluate_graph
    result = operation(facts, plan, scope, tooling_root=inputs.tooling)
    assert not result.complete
    assert result.diagnostics == ()


def test_failed_source_decoding_does_not_invent_a_scope_error(
    integrity_inputs, monkeypatch
):
    from continuous_assurance.contract_validation.corpus.source_checks import (
        PreparedSources,
    )
    from continuous_assurance.diagnostics import diagnostic

    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    # Isolate scope accounting from the decoder's own failure coverage.
    monkeypatch.setattr(
        "continuous_assurance.integrity_engine.engine.prepare_sources",
        lambda *args, **kwargs: PreparedSources(
            (),
            (diagnostic("corpus.context-invalid", "Unavailable context"),),
            True,
            False,
        ),
    )
    scope = {
        "files": [f.binding() for f in plan.corpus_files],
        "perspectives": ["queue-system:architecture"],
    }
    result = evaluate_source(
        compiled.source_facts, plan, scope, tooling_root=inputs.tooling
    )
    assert "source-declarations" in result.blocked
    assert {d["code"] for d in result.diagnostics} == {"corpus.context-invalid"}


def test_duplicate_area_edges_preserve_authorized_direction(integrity_inputs):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    graph = deepcopy(compiled.graph_facts)
    duplicate = deepcopy(
        next(
            e
            for e in graph["structural_edges"]
            if e["predicate"] == "depends-on" and e["source"].startswith("area:")
        )
    )
    duplicate["origin"]["span"] = {
        "start": {"line": 2, "column": 1},
        "end": {"line": 2, "column": 1},
    }
    graph["structural_edges"].append(duplicate)
    result = evaluate_graph(graph, plan, tooling_root=inputs.tooling)
    assert {d["code"] for d in result.diagnostics} == {"corpus.graph-structure-invalid"}
    assert all("tuple must occur once" in d["message"] for d in result.diagnostics)


@pytest.mark.parametrize(
    "family, expected",
    [
        ("kind", "corpus.graph-kind-unregistered"),
        ("context", "corpus.graph-structure-invalid"),
        ("endpoint", "corpus.relationship-endpoint-invalid"),
        ("direction", "corpus.dependency-direction-invalid"),
        ("evidence", "corpus.evidence-invalid"),
    ],
)
def test_shared_suite_executes_every_universal_rule_family(
    integrity_inputs, family, expected
):
    inputs = integrity_inputs
    plan, compiled = prepare(inputs)
    graph = deepcopy(compiled.graph_facts)
    perspective = next(n for n in graph["nodes"] if n["node_kind"] == "perspective")
    if family == "kind":
        graph["registries"] = [
            r for r in graph["registries"] if r["category"] != "aspect-kind"
        ]
    elif family == "context":
        perspective["content"]["extra"] = "not permitted"
    elif family == "endpoint":
        graph["claims"][0]["target"] = perspective["id"]
    elif family == "direction":
        edge = next(
            e
            for e in graph["structural_edges"]
            if e["predicate"] == "depends-on" and not e["source"].startswith("area:")
        )
        edge["source"], edge["target"] = edge["target"], edge["source"]
    else:
        graph["claims"][0]["evidence"] = [perspective["id"]]
    result = evaluate_graph(graph, plan, tooling_root=inputs.tooling)
    assert expected in {d["code"] for d in result.diagnostics}
    if family == "context":
        assert len(result.diagnostics) == 1
        assert result.diagnostics[0]["message"].startswith("Context content")
