"""Unit checks of repository_files.software_release and its installation boundary.

Distribution lookup is substituted here; packaging tests exercise an installed wheel.
"""

from importlib import metadata

import pytest

from continuous_assurance import repository_files


def test_software_release_uses_distribution_metadata(monkeypatch):
    requested = []

    def version(name):
        requested.append(name)
        return "2.3.4"

    monkeypatch.setattr(repository_files.metadata, "version", version)
    assert repository_files.software_release() == "2.3.4"
    assert requested == ["continuous-assurance"]


def test_missing_distribution_is_a_configuration_failure(monkeypatch):
    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(repository_files.metadata, "version", missing)
    with pytest.raises(repository_files.ToolingConfigurationError, match="Install the continuous-assurance distribution"):
        repository_files.software_release()
