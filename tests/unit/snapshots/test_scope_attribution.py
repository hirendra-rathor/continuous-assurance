"""Unit-test compiler attribution of area, registry, and system context faults.

Captured contexts and manifests exercise the real schema and ownership rules;
synthetic contexts and phase results verify attribution cost and unavailable
scopes without executing policies. Full compilation and policy execution remain
integration concerns.
"""

from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from continuous_assurance.corpus_compiler.scopes import ScopeIndex
from continuous_assurance.corpus_sources.models import LoadedSources
from continuous_assurance.repository_sources.models import ResolvedArea
from continuous_assurance.source_models import CapturedFile, FileSelection


ROOT = Path(__file__).resolve().parents[3]


def scope_index(*, missing=False, cycle=False):
    context = yaml.safe_load((ROOT / "contracts/continuous-assurance/examples/corpus/corpus-context.yaml").read_text())
    second = deepcopy(context["perspective"][0])
    second["id"] = "queue-system:other-architecture"
    context["perspective"].append(second)
    binding = FileSelection("repo:corpus", "publication/corpus-context.yaml")
    captured = CapturedFile(binding, yaml.safe_dump(context).encode())
    template = yaml.safe_load((ROOT / "modelers/compact/semantic-areas/architecture/manifest.yaml").read_text())
    areas = []
    for name, dependencies in [("architecture", ["upstream"]), ("upstream", ["missing" if missing else "deep"]),
                               ("deep", ["architecture"] if cycle else []), ("domain", [])]:
        manifest = {**template, "id": f"area:{name}",
                    "dependencies": [{"target": f"area:{target}", "accepts": "0.4.0"} for target in dependencies]}
        areas.append(ResolvedArea(f"area:{name}", "0.4.0", FileSelection("repo:semantic-areas", f"{name}/manifest.yaml"), manifest))
    loaded = LoadedSources((), (captured,), tuple(areas), (), (), systems=(binding,))
    return ScopeIndex(loaded, ROOT)


@pytest.mark.parametrize("path", ["manifest.yaml", "semantic-model.md", "validation-policy/graph.rego"])
def test_upstream_faults_reach_all_dependent_perspectives_only(path):
    index = scope_index()
    finding = {"location": {"repository": "repo:semantic-areas", "path": f"deep/{path}",
                            "span": {"start": {"line": 1, "column": 1}}}}
    owners = {"queue-system:architecture", "queue-system:other-architecture"}
    assert index.owners(finding) == owners
    assert index.owners({"subject": "area:deep"}) == owners
    assert index.findings([finding], "queue-system:domain") == ()
    assert index.findings([finding], "queue-system:architecture") == (finding,)


def test_missing_upstream_manifest_and_cycles_keep_attributable_faults():
    finding = {"subject": "area:missing", "location": {"repository": "repo:semantic-areas", "path": "unknown/manifest.yaml",
                            "span": {"start": {"line": 1, "column": 1}}}}
    owners = {"queue-system:architecture", "queue-system:other-architecture"}
    assert scope_index(missing=True).owners(finding) == owners
    assert scope_index(cycle=True).owners({"subject": "area:deep"}) == owners


@pytest.mark.parametrize("path", ["architecture", "architecture/decision", "architecture/notes.md",
                                "architecture/decision/Queue-Capacity.md"])
def test_perspective_directory_attributes_incomplete_or_invalid_member_paths(path):
    finding = {"location": {"repository": "repo:corpus", "path": "publication/" + path,
                            "span": {"start": {"line": 1, "column": 1}}}}
    assert scope_index().owners(finding) == {"queue-system:architecture"}


@pytest.mark.parametrize("root", ["", "publication/"])
@pytest.mark.parametrize("failure", ["layout", "schema"])
def test_rejected_system_isolation_keeps_shared_registry_owners(root, failure):
    value = yaml.safe_load((ROOT / "contracts/continuous-assurance/examples/corpus/corpus-context.yaml").read_text())
    accepted = FileSelection("repo:corpus", "corpus-context.yaml")
    rejected = FileSelection("repo:rejected", root + "corpus-context.yaml")
    captured = CapturedFile(accepted, yaml.safe_dump(value).encode())
    # This rejected root cannot contribute to the accepted namespace's scopes.
    value["namespace"] = "independent"
    value["perspective"] = []
    if failure == "layout":
        value["layout_version"] = "9.0.0"
    else:
        del value["system"]
    requested = FileSelection("repo:rejected", root + "registries/shared.md")
    resolved = FileSelection("repo:rejected", root + "registries/resolved.md")
    loaded = LoadedSources((), (captured, CapturedFile(rejected, yaml.safe_dump(value).encode())),
                           (), (resolved,), (), systems=(accepted, rejected),
                           registry_bindings=((requested, resolved),))
    index = ScopeIndex(loaded, ROOT)

    def owners(binding):
        return index.owners({"location": {**binding.binding(), "span": {"start": {"line": 1, "column": 1}}}})

    assert owners(rejected) == set()
    assert owners(FileSelection(rejected.repository, root + "architecture/decision.md")) == set()
    for shared in (requested, resolved, FileSelection(rejected.repository, root + "registries/other.yaml")):
        assert owners(shared) == set(index.perspectives)
    assert owners(FileSelection("repo:unbound", root + "architecture/decision.md")) == set(index.perspectives)


def test_contributing_root_uses_its_layout_and_shared_namespace():
    value = yaml.safe_load((ROOT / "contracts/continuous-assurance/examples/corpus/corpus-context.yaml").read_text())
    declaring = FileSelection("repo:corpus", "corpus-context.yaml")
    contributor = FileSelection("repo:worker", "publication/model/corpus-context.yaml")
    other = {key: value[key] for key in ("schema", "corpus", "namespace", "system")}
    other.update(layout_version="0.8.0", modeler={"id": "compact", "revision": 1},
                 modeled_system=value["modeled_system"])
    # Missing lifecycle members prevent declaration use but preserve the root's
    # known namespace and layout for conservative scope attribution.
    loaded = LoadedSources((), (
        CapturedFile(declaring, yaml.safe_dump(value).encode()),
        CapturedFile(contributor, yaml.safe_dump(other).encode()),
    ), (), (), (), systems=(declaring, contributor))
    index = ScopeIndex(loaded, ROOT)

    def owners(path):
        return index.owners({"location": {"repository": "repo:worker", "path": path,
                            "span": {"start": {"line": 1, "column": 1}}}})

    assert owners("publication/model/architecture/decision/queue.md") == {"queue-system:architecture"}
    for path in ("architecture", "architecture/decision", "architecture/notes.md",
                 "architecture/decision/Queue-Capacity.md"):
        assert owners("publication/model/" + path) == {"queue-system:architecture"}
    assert owners("publication/model/source.yaml") == set(index.perspectives)
    assert owners("publication/model/unknown.txt") == set(index.perspectives)


@pytest.mark.parametrize('count', [100, 200])
def test_rejected_perspectives_and_diagnostics_are_indexed_once(count, monkeypatch):
    from types import SimpleNamespace

    binding = FileSelection('repo:corpus', 'corpus-context.yaml')
    names = [f'ns:p{i}' for i in range(count)]
    value = {'namespace': 'ns', 'system': 'ns:system', 'perspective': [
        {'id': name, 'semantic_area': 'area:missing', 'depends_on': []} for name in names]}
    locations = {f'/perspective/{i}': {**binding.binding(), 'span': {
        'start': {'line': i * 2 + 1, 'column': 1}, 'end': {'line': i * 2 + 3, 'column': 1}}}
        for i in range(count)}
    context = SimpleNamespace(value=value, locations=locations, source=binding, layout=None)
    loaded = LoadedSources((), (), (), (), (), systems=(binding,))
    index = ScopeIndex(loaded, ROOT, contexts=(context,))
    findings = [{'subject': name, 'code': 'corpus.test'} for name in names]
    calls = 0
    owners = index.owners

    def counted(finding):
        nonlocal calls
        calls += 1
        return owners(finding)

    monkeypatch.setattr(index, 'owners', counted)
    records = index.compilation(loaded, {'documents': [], 'complete': True}, {'nodes': []}, findings, ())
    assert calls == count
    assert len(records) == count
    assert all(not record.complete and record.diagnostics == (findings[names.index(record.perspective)],)
               for record in records)
    for i, name in enumerate(names):
        finding = {'location': locations[f'/perspective/{i}']}
        assert index.owners(finding) == {name}
    partition = index.partition([findings[1], findings[0], findings[1]])
    assert partition.for_owners(names[:2]) == (findings[1], findings[0], findings[1])



@pytest.mark.parametrize('count', [1000, 2000])
def test_span_index_prunes_disjoint_spans_under_one_enclosing_span(count, monkeypatch):
    from continuous_assurance.corpus_compiler.scopes import SpanIndex

    spans = [((0, 0), (count + 2, 0), 'outer')]
    spans.extend(((i + 1, 0), (i + 1, 2), str(i)) for i in range(count))
    tree = SpanIndex(spans)
    visits = 0
    original = tree._owners

    def counted(node, position):
        nonlocal visits
        visits += 1
        yield from original(node, position)

    monkeypatch.setattr(tree, '_owners', counted)
    assert tree.owners((count, 1)) == {'outer', str(count - 1)}
    assert visits < 80


@pytest.mark.parametrize('count', [100, 200])
def test_availability_classifies_each_rejected_scope_finding_once(count, monkeypatch):
    from types import SimpleNamespace
    from continuous_assurance.corpus_snapshots.availability import scope_availability
    from continuous_assurance.diagnostics import diagnostic
    from continuous_assurance.integrity_engine.models import PhaseResult

    loaded = LoadedSources((), (), (), (), ())
    index = ScopeIndex(loaded, ROOT, contexts=())
    index.perspectives = {f'ns:p{i}': {'depends_on': []} for i in range(count)}
    findings = tuple(diagnostic('corpus.context-invalid', 'Rejected declaration', subject=p)
                     for p in index.perspectives)
    visits = 0

    def owners(finding):
        nonlocal visits
        visits += 1
        return {finding['subject']}

    monkeypatch.setattr(index, 'owners', owners)
    compiled = SimpleNamespace(scope_index=index, scopes=(), graph_facts=None, diagnostics=findings)
    source = PhaseResult('source', {}, {}, findings, (), ('source-declarations',))
    graph = PhaseResult('graph', {}, {}, findings, (), ('scope-compilation',))
    policies = SimpleNamespace(diagnostics=findings, bundles=())
    result = scope_availability(compiled, source, graph, policies, {'outcome': 'fail'}, tooling_root=ROOT)
    assert len(result) == count and visits == 4 * count
    assert all(not item.available and item.compilation == 'unavailable' and len(item.diagnostics) == 1
               and item.diagnostics[0]['subject'] == item.perspective for item in result)
