"""Exercise captured corpus navigation and reader accessibility in Chrome.

Real temporary Git inputs, shared policies, HTTP, and Mermaid rendering qualify
the public reading path, including preservation after a failed Reload. The
captured-reading scenario selects compact for its definition excursion and
uses an independent profile extension for nested heading accessibility.
The compact scenario uses the fictional parcel desk to qualify inline reading,
navigation order and participant labels, including a caller with no component.
"""

from pathlib import Path
import shutil

import pytest

from tests.lifecycle_test_support import register_fixture
import yaml


from browser_smoke_support import browser_executable, run_browser_scenario
from test_corpus_reading import reading_inputs, reader_runtime, system
from test_snapshot_store import compilation_inputs, workspace_inputs, repository
from design_explorer_test_support import (REPO_ROOT, compact_config, running_server,
                                    prepare_recorded_source, record_model_validation)
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from tests.integration.runtime.reader_support import commit, forbid_validation


from tests.integration.corpus_cli.profile_support import profile_inputs


@pytest.fixture
def validation_inputs(profile_inputs):
    return profile_inputs


@pytest.mark.parametrize("reload_result", ["success", "invalid-corpus", "revision-mismatch", "candidate-change"])
def test_captured_navigation_and_reading_in_browser(reader_runtime, reading_inputs, reload_result, monkeypatch):
    forbid_validation(monkeypatch)
    if reload_result != "success":
        assert system(reader_runtime).payload["validation"]["outcome"] == "pass"
    if reload_result == "invalid-corpus":
        (reading_inputs.model_root / "model/corpus-context.yaml").write_text("invalid: context\n")
    elif reload_result == "revision-mismatch":
        commit(reading_inputs.corpus)
    elif reload_result == "candidate-change":
        (reading_inputs.model_root / "model/architecture/decision/invalid.md").write_text("# Incomplete Facet\n")
    config = compact_config()
    with running_server(config, runtime=reader_runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("corpus_reading_browser.mjs")),
            explorer.origin + "/", str(explorer.launch_file),
            browser_executable(),
            reload_result,
        ], cwd=REPO_ROOT)


def test_compact_perspectives_and_inline_facets_in_browser(tmp_path):
    prepare_recorded_source(tmp_path)
    model = register_fixture(tmp_path) / "model"
    shutil.copytree(REPO_ROOT / "modelers/compact/qualification/fixtures/parcel-desk/model", model)
    (model / "architecture/architectural-participants/submitting-client.md").write_text(
        "# Submitting client\n\n## role-and-scope\n\n### role\n\n"
        "The client submits a parcel request to the desk and reads its receipt.\n\n"
        "### classifications\n\n- external consumer\n\n### scope\n\n"
        "The client initiates intake from outside the desk.\n\n"
        "### implementation-mapping\n\nThe desk reads the client's input from standard input.\n\n"
        "### evidence\n\n- [Command entry](corpus:parcel-desk:launch)\n"
    )
    record_model_validation(tmp_path)
    runtime = DesignExplorerRuntime(REPO_ROOT, source_root=tmp_path)
    assert system(runtime).payload["validation"]["outcome"] == "pass"
    with running_server(runtime=runtime) as explorer:
        run_browser_scenario([
            "node", str(Path(__file__).with_name("compact_reading_browser.mjs")),
            explorer.origin + "/", str(explorer.launch_file), browser_executable(),
        ], cwd=REPO_ROOT)
