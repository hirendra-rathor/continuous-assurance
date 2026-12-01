"""Unit checks of runtime_resources' missing and ambiguous package boundaries.

Substitute package search paths to exercise our fail-fast selection policy.
The installed-wheel suite owns real packaging and downstream resource use.
"""

from types import SimpleNamespace

import pytest

from continuous_assurance import runtime_resources
from continuous_assurance.repository_files import ToolingConfigurationError


@pytest.mark.parametrize("fault", ["missing-package", "missing-contracts", "ambiguous"])
def test_unusable_resource_package_never_falls_back_to_working_directory(tmp_path, monkeypatch, fault):
    selected = tmp_path / "selected"
    selected.mkdir()
    other = tmp_path / "other"
    (other / "contracts").mkdir(parents=True)
    monkeypatch.chdir(other)
    roots = [str(selected), "virtual-import-hook"]
    if fault == "ambiguous":
        (selected / "contracts").mkdir()
        roots.append(str(other))

    def package(name):
        if fault == "missing-package":
            raise ModuleNotFoundError(name)
        return SimpleNamespace(__path__=roots)

    monkeypatch.setattr(runtime_resources, "import_module", package)
    with pytest.raises(ToolingConfigurationError):
        runtime_resources.runtime_root()
