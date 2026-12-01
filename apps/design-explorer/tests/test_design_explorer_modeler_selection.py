"""Qualify context-selected Design Explorer resources with real packages and policies.

A single compact or detailed model selects its own definitions, including when model
validation fails. Shared runtime tests own identity changes and capture races.
"""
import shutil
import yaml
import pytest
from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from continuous_assurance_design_explorer.features.continuous_assurance.api import SYSTEM_ROUTE
from test_snapshot_store import repository, compilation_inputs, validation_inputs, workspace_inputs
from design_explorer_test_support import record_model_validation


@pytest.mark.parametrize("identity", ["compact", "detailed"])
def test_recorded_package_supplies_readers_and_definitions(workspace_inputs, tmp_path, identity):
    inputs = workspace_inputs
    package = inputs.tooling / "modelers/compact"
    if identity == "detailed":
        package.rename(inputs.tooling / "modelers/detailed")
        package = inputs.tooling / "modelers/detailed"
        path = package / "modeler.yaml"
        value = yaml.safe_load(path.read_text());value["id"] = identity;path.write_text(yaml.safe_dump(value))
        path = inputs.model_root / "model/corpus-context.yaml"
        value = yaml.safe_load(path.read_text());value["modeler"]["id"] = identity;path.write_text(yaml.safe_dump(value))
    external = tmp_path / "explicit-package"
    shutil.move(str(package), external)
    record_model_validation(inputs.corpus, inputs.tooling, modeler_root=external)
    runtime = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus, modeler_root=external)
    result = runtime.continuous_assurance_get(SYSTEM_ROUTE, "")
    assert result.status == 200, result.payload
    assert result.payload["workspace"]["modeler"]["id"] == identity
    config = DesignExplorerConfig.load(inputs.tooling, modeler_root=runtime.modeler_root)
    assert len(config.definition_catalog.sources.areas) == 2
    path = inputs.model_root / "model/architecture/decision/queue-capacity.md"
    path.write_text(path.read_text().replace("\nadopted\n", "\ninvalid\n"))
    record_model_validation(inputs.corpus, inputs.tooling, modeler_root=external)
    fresh = DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus, modeler_root=external)
    failed = fresh.continuous_assurance_get(SYSTEM_ROUTE, "")
    assert failed.status == 503
    assert "lifecycle.not-qualified" in failed.payload["error"]["message"]
    assert len(DesignExplorerConfig.load(inputs.tooling, modeler_root=fresh.modeler_root).definition_catalog.sources.areas) == 2


@pytest.mark.parametrize("fault", ["unavailable", "mismatch"])
def test_unusable_recorded_package_does_not_fall_back(workspace_inputs, fault):
    from continuous_assurance_design_explorer.config import DesignExplorerConfigError

    inputs = workspace_inputs
    manifest = inputs.tooling / "modelers/compact/modeler.yaml"
    if fault == "unavailable":
        manifest.unlink()
    else:
        document = yaml.safe_load(manifest.read_text())
        document["id"] = "detailed"
        manifest.write_text(yaml.safe_dump(document))
    with pytest.raises(DesignExplorerConfigError, match="modeler|revision"):
        DesignExplorerRuntime(inputs.tooling, source_root=inputs.corpus)
