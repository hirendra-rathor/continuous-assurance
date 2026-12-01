"""Verify Design Explorer definition supply and shared Perspective presentation order.

Integration cases load real packaged modeler resources and check their admission
by the frontend's guided views. Unit cases use captured report substitutes to
check unavailable entries and evidence preservation.
Shared resource tests own containment.
"""
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
import json
import subprocess
import pytest
from continuous_assurance_design_explorer.config import DesignExplorerConfig, DesignExplorerConfigError
from continuous_assurance_design_explorer.corpus import snapshot_payload
from continuous_assurance_design_explorer.definitions import build_semantic_area_catalog
from tests.toolchain_test_support import shipped_modeler_reference

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_defaults_select_the_installed_compact_package():
    config = DesignExplorerConfig.load(REPO_ROOT)
    assert config.modeler == shipped_modeler_reference()
    assert config.semantic_area_root == REPO_ROOT / "modelers/compact/semantic-areas"
    assert len(config.definition_catalog.sources.areas) == 6


def test_supplied_compact_releases_enable_guided_views_and_capability_direction():
    config = DesignExplorerConfig.load(REPO_ROOT)
    nodes = [{"id": area.id, "node_kind": "perspective", "area_id": area.id, "version": area.version}
             for area in config.definition_catalog.sources.areas]
    result = subprocess.run([
        "node", "--input-type=module", "-e", """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createScene, ingest } from './apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/map/model.mjs';
import { supportsAreaRelease } from './apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/map/view-definitions.mjs';
import { designSelection, offeredCapabilityRelation } from './apps/design-explorer/src/continuous_assurance_design_explorer/static/continuous-assurance/map/design-views.mjs';
const payload = JSON.parse(readFileSync(0, 'utf8'));
for (const node of payload.nodes) {
  assert(supportsAreaRelease(node), `${node.area_id} ${node.version} must be supported`);
}
const scene = createScene();
ingest(scene, payload);
for (const mode of ['domain', 'high-level', 'low-level', 'verification']) {
  assert.equal(scene.viewAvailability[mode], null, `${mode} must be available`);
  assert(designSelection(scene, mode), `${mode} must produce a selection`);
}
assert.deepEqual(offeredCapabilityRelation(scene), {
  predicate: 'subsystem-design:offers-capability', component: 'source', capability: 'target',
});
"""], input=json.dumps({"nodes": nodes, "provenance": {"modeler": config.modeler}}),
        text=True, capture_output=True, cwd=REPO_ROOT, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("identity", ["compact"])
def test_explicit_package_retains_its_definitions(identity):
    config = DesignExplorerConfig.load(REPO_ROOT, modeler_root=REPO_ROOT / "modelers" / identity)
    assert config.modeler["id"] == identity
    assert config.definition_catalog is config.definition_catalog
    assert [area["id"] for area in build_semantic_area_catalog(config)["areas"]] == [
        f"area:{name}" for name in (
            "domain", "architecture", "subsystem-design",
            "subsystem-interfaces", "state-management", "verification",
        )
    ]


@pytest.mark.parametrize("selection", ["absent", "detailed"])
def test_missing_package_does_not_substitute_another_modeler(tmp_path, selection):
    with pytest.raises(DesignExplorerConfigError, match="modeler"):
        DesignExplorerConfig.load(REPO_ROOT, modeler_root=(REPO_ROOT / "modelers/detailed"
                                                    if selection == "detailed" else tmp_path / "absent"))


@pytest.mark.unit
@pytest.mark.parametrize("prefix", ["external-", ""])
@pytest.mark.parametrize("whole_model", [False, True])
def test_overview_order_includes_unavailable_and_additional_areas_without_changing_evidence(prefix, whole_model):
    names = ["domain", "architecture", "subsystem-design",
             "subsystem-interfaces", "state-management", "verification", "additional"]
    members = [{"id": f"opaque:{i}", "semantic_area": f"area:{prefix}{name}"}
               for i, name in enumerate(names)]
    report = {"inputs": {"contexts": [{"perspectives": members}]},
              "perspectives": [{"perspective": member["id"], "available": i % 2 == 0}
                               for i, member in reversed(list(enumerate(members)))]}
    if whole_model:
        report["scope"] = {"perspectives": [item["perspective"] for item in report["perspectives"]]}
        report["perspectives"] = []
    original = deepcopy(report)
    result = SimpleNamespace(id="build", snapshot=None, loading="complete",
                             compilation="partial", validation_result=report,
                             qualification={"method": "recorded-model-lifecycle"})
    payload = snapshot_payload({}, result)
    expected = members if prefix == "" else sorted(members, key=lambda m: m["semantic_area"])
    validation = payload["validation"]
    actual = validation["scope"]["perspectives"] if whole_model else [item["perspective"] for item in validation["perspectives"]]
    assert actual == [m["id"] for m in expected]
    assert report == original


@pytest.mark.unit
def test_failed_definition_capture_is_cached_across_concurrent_requests(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from continuous_assurance_design_explorer.config import SemanticAreaCatalog
    entered, release = Event(), Event()
    calls = []
    def load(*args, **kwargs):
        calls.append(1)
        entered.set()
        assert release.wait(5)
        return SimpleNamespace(diagnostics=[{"code": "corpus.source-unavailable"}])
    monkeypatch.setattr(SemanticAreaCatalog, "load", load)
    config = DesignExplorerConfig.load(REPO_ROOT)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(lambda: config.definition_catalog)
        assert entered.wait(5)
        second = pool.submit(lambda: config.definition_catalog)
        release.set()
        assert first.result() is second.result() is config.definition_catalog
    assert len(calls) == 1
