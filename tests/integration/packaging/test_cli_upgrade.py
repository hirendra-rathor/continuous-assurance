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
    assert "Package version 0.9.0 would stay the same." in preview
    assert "Would install dependency: ca-leaf 2.0" in preview and "up to date" not in preview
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
    # Both the configuration file and the paths it contains are caller-relative.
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


def test_unresolvable_release_leaves_a_working_installation_and_offers_only_retry(installation):
    source, env, _, install, publish = installation
    assert install().returncode == 0
    runtime = Path(env["CA_RUNTIME"])
    before = installed_state(runtime, env)
    (source / "requirements").write_text("ca-missing>=1")
    publish("2.0")
    for flags in (["--check"], []):
        output = upgrade(runtime, env, *flags, "--version", "2.0", code=2)
        assert "ca-missing" in output and "The package was not changed" in output
        assert "--force-reinstall" not in output and "--no-deps" not in output
        assert output.rstrip().endswith(" ".join(["ca", "upgrade", *flags, "--version", "2.0"]))
        assert installed_state(runtime, env) == before and not (runtime / "refreshed-by-release").exists()
    subprocess.run([runtime / "bin/python", "-I", "-m", "pip", "check"], env=env, check=True)
    # Without a pin, pip can backtrack to the working release.
    assert "already up to date" in upgrade(runtime, env)
    assert installed_state(runtime, env) == before


def test_relative_wheelhouse_and_constraints_follow_the_callers_directory(installation, tmp_path):
    _, env, _, install, publish = installation
    assert install().returncode == 0
    runtime = Path(env["CA_RUNTIME"])
    publish("0.10.0")
    publish("0.11.0")
    (tmp_path / "versions.txt").write_text("continuous-assurance<0.11\n")
    relative = str(Path(env["PIP_FIND_LINKS"]).relative_to(tmp_path))
    env.update(PIP_FIND_LINKS=relative, PIP_CONSTRAINT="versions.txt")
    assert "Would install continuous-assurance 0.10.0" in upgrade(runtime, env, "--check")
    assert installed_state(runtime, env)["version"] == "0.9.0"
    del env["PIP_FIND_LINKS"], env["PIP_CONSTRAINT"], env["PIP_CONFIG_FILE"]
    (runtime / "pip.conf").write_text(f"[install]\nfind-links = {relative}\nconstraint = versions.txt\n")
    assert "Updated package: 0.9.0 to 0.10.0" in upgrade(runtime, env)


def test_explicit_source_switches_in_one_environment(installation):
    source, env, commit, install, publish = installation
    assert install().returncode == 0
    runtime = Path(env["CA_RUNTIME"])
    wheels = Path(env["PIP_FIND_LINKS"])
    dependency_wheel(wheels, "ca-kept", "1.0")
    (source / "message").write_text("same version from Git")
    (source / "requirements").write_text("ca-kept>=1")
    revision = commit()
    assert revision in upgrade(runtime, env, "--dev", "--check")
    assert installed_state(runtime, env)["origin"] is None
    assert not (runtime / "refreshed-by-release").exists()
    assert revision in upgrade(runtime, env, "--dev")
    before = installed_state(runtime, env)
    assert before["message"] == "same version from Git"
    marker = runtime / "refreshed-by-release"
    marker.unlink()
    (source / "message").write_text("first installation")
    (source / "requirements").write_text("ca-kept>=1\nca-new>=1")
    publish()
    for flags in (["--check"], []):
        failed = upgrade(runtime, env, *flags, "--version", "0.9.0", code=2)
        assert "ca-new" in failed and "--force-reinstall" not in failed
        assert installed_state(runtime, env) == before and not marker.exists()
    dependency_wheel(wheels, "ca-new", "2.0")
    preview = upgrade(runtime, env, "--check", "--version", "0.9.0")
    assert "Would install continuous-assurance 0.9.0" in preview
    assert "Would install dependency: ca-new 2.0" in preview and "ca-kept" not in preview
    assert installed_state(runtime, env) == before and not marker.exists()
    updated = upgrade(runtime, env, "--version", "0.9.0")
    assert "Installed dependency: ca-new 2.0" in updated and "ca-kept" not in updated
    assert installed_state(runtime, env) == {"version": "0.9.0", "message": "first installation", "origin": None}
    subprocess.run([runtime / "bin/python", "-I", "-m", "pip", "check"], env=env, check=True)
