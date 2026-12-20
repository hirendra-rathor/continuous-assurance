"""Integration tests for ca upgrade using real pip, disposable venvs and local indexes.

Reuse the miniature toolkit wheel and assistant marker from the installer tests.
Only the initial installation uses the shell installer.
"""

from pathlib import Path
import subprocess

from tests.integration.packaging.test_shell_installer import (
    dependency_wheel, installation as installation, installed_state,
)


def upgrade(runtime, env, *arguments, code=0):
    result = subprocess.run([runtime / "bin/ca", "upgrade", *arguments], env=env, cwd=runtime.parent,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == code, result.stdout + result.stderr
    return result.stdout + result.stderr


def test_configured_sources_preview_apply_and_fail_closed(installation, tmp_path):
    source, inherited, _, install, publish = installation
    runtime = Path(inherited["CA_RUNTIME"])
    wheels = Path(inherited["PIP_FIND_LINKS"])
    dependency_wheel(wheels, "ca-leaf", "1.0")
    dependency_wheel(wheels, "ca-parent", "1.0", requires=["ca-leaf>=1"])
    (source / "requirements").write_text("ca-parent>=1")
    publish()
    first = install()
    assert first.returncode == 0, first.stderr
    env = {key: value for key, value in inherited.items() if not key.startswith("PIP_")}
    env.update(HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path), XDG_DATA_HOME=str(tmp_path),
               TMPDIR=str(tmp_path), PIP_NO_CACHE_DIR="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    index = wheels.parent.as_uri() + "/"
    missing = (tmp_path / "missing").as_uri() + "/"
    user = tmp_path / ".pip/pip.conf"
    user.parent.mkdir()
    user.write_text(f"[global]\nindex-url = {missing}\n")
    site = runtime / "pip.conf"
    site.write_text(f"[install]\nindex-url = {index}\n")
    marker = runtime / "refreshed-by-release"

    def leaf_version():
        return subprocess.check_output([runtime / "bin/python", "-I", "-c",
            "from importlib.metadata import version; print(version('ca-leaf'))"], env=env, text=True).strip()

    redirected = tmp_path / "redirect"
    output = upgrade(runtime, dict(env, PIP_TARGET=str(redirected), PIP_QUIET="1"), code=2)
    assert "Disable pip's --target" in output and not redirected.exists()
    dependency_wheel(wheels, "ca-leaf", "2.0")
    preview = upgrade(runtime, env, "--check")
    assert "Would install ca-leaf 2.0" in preview and "up to date" not in preview
    assert leaf_version() == "1.0" and not marker.exists()
    updated = upgrade(runtime, env)
    assert "Installed dependency: ca-leaf 2.0" in updated and "up to date" not in updated
    assert leaf_version() == "2.0" and marker.read_text() == "first installation"
    assert "already up to date" in upgrade(runtime, env)

    site.unlink()
    marker.unlink()
    before = installed_state(runtime, env)
    for arguments in (["--check"], [], ["--version", "0.9.0"]):
        output = upgrade(runtime, env, *arguments, code=2)
        assert "The package was not changed" in output and "up to date" not in output
        assert not marker.exists() and installed_state(runtime, env) == before

    (source / "message").write_text("new release")
    publish("0.10.0")
    publish("0.11.0rc1")
    # pip runs in a private directory. An explicit relative configuration file
    # must still resolve from the directory where the caller launched ca.
    config = tmp_path / "private.conf"
    config.write_text(f"[global]\nindex-url = {index}\n")
    assert "Would install continuous-assurance 0.10.0" in upgrade(
        runtime, dict(env, PIP_CONFIG_FILE=config.name), "--check")
    override = dict(env, PIP_INDEX_URL=index)
    for args in (["--check"], ["--check", "--version", "v0.11.0_RC1"]):
        target = "0.10.0" if len(args) == 1 else "0.11.0rc1"
        assert "Would install continuous-assurance " + target in upgrade(runtime, override, *args)
        assert not marker.exists() and installed_state(runtime, env) == before
    assert "Updated package: 0.9.0 to 0.10.0" in upgrade(runtime, override)
    assert installed_state(runtime, env)["origin"] is None and marker.read_text() == "new release"
    user.write_text(f"[global]\nindex-url = {index}\n")
    assert "Updated package: 0.10.0 to 0.11.0rc1" in upgrade(runtime, env, "--version", "v0.11.0_RC1")
    assert "already up to date" in upgrade(runtime, env, "--check")
    assert "Updated package: 0.11.0rc1 to 0.9.0" in upgrade(runtime, env, "--version", "0.9.0")


def test_explicit_source_switches_in_one_environment(installation):
    source, env, commit, install, _ = installation
    assert install().returncode == 0
    runtime = Path(env["CA_RUNTIME"])
    (source / "message").write_text("same version from Git")
    revision = commit()
    assert revision in upgrade(runtime, env, "--dev", "--check")
    assert installed_state(runtime, env)["origin"] is None
    assert not (runtime / "refreshed-by-release").exists()
    assert revision in upgrade(runtime, env, "--dev")
    assert installed_state(runtime, env)["message"] == "same version from Git"
    upgrade(runtime, env, "--version", "0.9.0")
    assert installed_state(runtime, env) == {"version": "0.9.0", "message": "first installation", "origin": None}
