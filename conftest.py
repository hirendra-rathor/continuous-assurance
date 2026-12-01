"""Apply repository test classifications to all supported Python test roots.

The shared inventory owns file defaults; individual tests can declare one layer
when a module contains several boundaries. Each worker and its child processes
share a disposable home for the clone registry, models, and validation receipts.
Git in that profile preserves fixture file bytes unless a test configures conversion.
"""

import pytest

pytest_plugins = ['tools.testing.pytest_plugin']


@pytest.fixture(scope="session", autouse=True)
def ca_operator_home(tmp_path_factory):
    profile = tmp_path_factory.mktemp("ca-profile").resolve()
    (profile / ".gitconfig").write_text("[core]\n\tautocrlf = false\n", encoding="utf-8")
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv("HOME", str(profile))
        environment.setenv("USERPROFILE", str(profile))
        environment.delenv("GIT_CONFIG_GLOBAL", raising=False)
        yield
