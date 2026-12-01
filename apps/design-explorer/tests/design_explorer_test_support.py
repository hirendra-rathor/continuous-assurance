"""Provide recorded model fixtures, configuration, and HTTP servers for Design Explorer tests.

Fixtures validate with real policies before application reads; producer lifecycle
tests remain with Agent Tools.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
import tempfile
import threading
from typing import Iterator
import yaml

from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance_design_explorer.client import ExplorerSession
from continuous_assurance_design_explorer.config import DesignExplorerConfig
from continuous_assurance_design_explorer.runtime import DesignExplorerRuntime
from continuous_assurance.model_workspace.registry import selected
from continuous_assurance_design_explorer.server import create_server


REPO_ROOT = Path(__file__).resolve().parents[3]


def prepare_recorded_source(source):
    """Commit a disposable source worktree."""
    from tests.integration.runtime.reader_support import git, commit
    git(source, "init", "-q")
    git(source, "config", "user.name", "Design Explorer Test")
    git(source, "config", "user.email", "design-explorer@example.test")
    (source / "source.py").write_text("print('fixture source')\n")
    return commit(source)


def record_model_validation(source, tooling=REPO_ROOT, *, modeler_root=None):
    """Record the selected source HEAD and a full authoring result for a test."""
    from tests.integration.runtime.reader_support import git, record_validation
    path = selected(source).model / "model/source.yaml"
    metadata = yaml.safe_load(path.read_text())
    metadata["binding"].pop("construction_source", None)
    metadata["binding"].update(target_commit=git(source, "rev-parse", "HEAD"))
    branch = git(source, "branch", "--show-current")
    if branch:
        metadata["binding"]["branch"] = branch
    else:
        metadata["binding"].pop("branch", None)
    path.write_text(yaml.safe_dump(metadata))
    workspace = WorkspaceSelection.load(source, tooling_root=tooling, modeler_root=modeler_root)
    return record_validation(workspace)


def compact_config() -> DesignExplorerConfig:
    """Select the supported compact package for definition scenarios."""
    return DesignExplorerConfig.load(REPO_ROOT, modeler_root=REPO_ROOT / "modelers/compact")


@dataclass
class RunningExplorer:
    origin: str
    launch_file: Path

    @cached_property
    def client(self):
        return ExplorerSession(self.launch_file)


@contextmanager
def running_server(
    config: DesignExplorerConfig | None = None,
    runtime: DesignExplorerRuntime | None = None,
    *, port: int = 0,
) -> Iterator[RunningExplorer]:
    config = config or DesignExplorerConfig.load(REPO_ROOT)
    # Definition-only scenarios must not select the developer's live model.
    with tempfile.TemporaryDirectory(prefix="design-explorer-test-source-") as source:
        runtime = runtime or DesignExplorerRuntime(config.repo_root, source_root=source,
                                              modeler_root=config.area_root.parent)
        server = create_server("127.0.0.1", port, config, runtime, allow_port_fallback=False)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with server.access.launch_file() as path:
                yield RunningExplorer(server.access.origin, path)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()
            if thread.is_alive():
                raise AssertionError("Design Explorer test server did not stop")
