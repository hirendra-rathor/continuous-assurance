"""Qualify shell installation and upgrades with real venv, pip, local indexes and Git.

A tiny distribution packages the production upgrade adapter to keep these
integration tests offline. A simple index supplies wheels for installation. Only
upgrade cases need local release records. Inherited pip configuration points
elsewhere. Full runtime contents and dispatch remain covered by
the installed-wheel suite and CLI unit tests. Prerequisite rejection cases
substitute interpreter state. Local dependency wheels expose retention and
reconciliation, and a moving local branch checks that both steps use one commit.
Isolated interpreter probes qualify PEP 440 selection with the installed parser
and pip's bundled fallback.
"""

import argparse
import ast
import hashlib
from html import escape
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import textwrap
import time
import tomllib
from zipfile import ZipFile

import pytest
from packaging.requirements import Requirement
from packaging.version import Version

from continuous_assurance import managed_release as release
from continuous_assurance.cli.upgrade import VERSION_PATTERN, release_version, verified_main_commit


REPOSITORY = Path(__file__).resolve().parents[3]
SOURCE_URL = tomllib.loads((REPOSITORY / "pyproject.toml").read_text())["project"]["urls"]["Source"]


@pytest.mark.parametrize('requested,canonical,current,newer', [
    ('v01.2.0', '1.2.0', '1.2.0', False),
    ('1.2.0_RC1', '1.2.0rc1', '1.2.0', True),
    ('1.2.0-1', '1.2.0.post1', '1.2.0', False),
    ('1.2DEV', '1.2.dev0', None, False),
    ('01!1.0+Local_Name', '1!1.0+local.name', '1!1.0+local.name', False),
    ('1.0', '1.0', '1.1rc1', True),
])
def test_selection_uses_pep440_order_and_normalization(tmp_path, requested, canonical, current, newer):
    assert release.select_version(sys.executable, requested, current, cwd=tmp_path, env=release.pip_environment()) == [canonical, newer]


def test_selection_works_with_only_pips_bundled_parser(tmp_path):
    target = tmp_path / 'probe'
    subprocess.run([sys.executable, '-I', '-m', 'venv', str(target)], check=True)
    assert release.select_version(release.environment_python(target), 'v1.0RC1', '1.0', cwd=tmp_path,
                                  env=release.pip_environment()) == ['1.0rc1', True]


@pytest.mark.skipif(os.name == "nt", reason="POSIX credential helper and controlling terminal session")
def test_upgrade_git_inherits_terminal_session_and_preserves_credential_helper(tmp_path):
    release = tmp_path / "verification-finished"
    done = tmp_path / "helper-finished"
    helper = textwrap.dedent(f"""\
        from pathlib import Path
        import time
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if Path({str(release)!r}).exists():
                Path({str(done)!r}).touch()
                break
            time.sleep(0.02)
    """)
    git = tmp_path / "git"
    git.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import os, subprocess, sys
        assert (os.getsid(0), os.getpgrp()) == {(os.getsid(0), os.getpgrp())!r}
        subprocess.Popen([sys.executable, "-I", "-c", {helper!r}], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("a" * 40 + "\\trefs/heads/main")
    """))
    git.chmod(0o755)
    assert verified_main_commit(SOURCE_URL, str(git)) == "a" * 40
    release.touch()
    deadline = time.monotonic() + 5
    while not done.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert done.exists()


@pytest.fixture
def installation(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "pyproject.toml").write_text(
        '[build-system]\nrequires = []\nbuild-backend = "backend"\nbackend-path = ["."]\n'
    )
    index = tmp_path / "index"
    index.mkdir()
    index_url = index.as_uri() + "/"
    channel = tmp_path / "protected release records"
    package = REPOSITORY / "src/continuous_assurance"
    helper = source / "managed_release.py"
    helper.write_text((package / helper.name).read_text().replace(
        'CHANNEL = f"https://raw.githubusercontent.com/{REPOSITORY}/refs/heads/main/distribution/releases"',
        f"CHANNEL = {channel.as_uri()!r}").replace('PYPI_INDEX = "https://pypi.org/simple/"',
                                                   f"PYPI_INDEX = {index_url!r}"))
    (source / "version").write_text("0.9.0")
    (source / "upgrade.py").write_text((REPOSITORY / "src/continuous_assurance/cli/upgrade.py").read_text().replace(
        'PYPI_INDEX = "https://pypi.org/simple/"', 'PYPI_INDEX = ' + repr(index_url)))
    (source / "presentation.py").write_text((REPOSITORY / "src/continuous_assurance/cli/presentation.py").read_text())
    # The miniature wheel exercises the production Git upgrade adapter and supervisor.
    for module in ("process_executable.py", "protected_state.py", "private_workspace.py", "process_execution.py", "shell_commands.py"):
        shutil.copyfile(REPOSITORY / "src/continuous_assurance" / module, source / module)
    (source / "main_template.py").write_text(textwrap.dedent('''\
        import json
        import sys
        from pathlib import Path
        from .upgrade import main

        MESSAGE = RELEASE_MESSAGE

        def run():
            if sys.argv[1:2] == ["upgrade"]:
                return main(sys.argv[2:])
            if sys.argv[1:3] == ["setup", "--refresh"]:
                Path(sys.prefix, "refreshed-by-release").write_text(MESSAGE)
                print(json.dumps({"outcome": "ready", "integrations": [], "forgotten": [], "failures": []}))
                return 0
            from importlib.metadata import version
            print(version("continuous-assurance"))
    '''))
    (source / "backend.py").write_text(textwrap.dedent('''\
        from pathlib import Path
        from zipfile import ZipFile

        def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
            version = Path("version").read_text()
            name = f"continuous_assurance-{version}-py3-none-any.whl"
            info = f"continuous_assurance-{version}.dist-info/"
            files = {
                "continuous_assurance/__init__.py": "",
                "continuous_assurance/__main__.py": "from . import main; main.run()",
                "continuous_assurance/main.py": Path("main_template.py").read_text().replace("RELEASE_MESSAGE", repr(Path("message").read_text())),
                "continuous_assurance/upgrade.py": Path("upgrade.py").read_text(),
                "continuous_assurance/presentation.py": Path("presentation.py").read_text(),
                info + "METADATA": f"Metadata-Version: 2.1\\nName: continuous-assurance\\nVersion: {version}\\n" +
                    "Project-URL: Source, " + Path("release-source").read_text() + "\\n" +
                    "".join("Requires-Dist: " + requirement + "\\n" for requirement in Path("requirements").read_text().splitlines()),
                info + "WHEEL": "Wheel-Version: 1.0\\nGenerator: installer-test\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n",
                info + "entry_points.txt": "[console_scripts]\\nca = continuous_assurance.main:run\\n",
            }
            for module in ("process_executable.py", "protected_state.py", "private_workspace.py", "process_execution.py", "shell_commands.py", "managed_release.py"):
                files["continuous_assurance/" + module] = Path(module).read_bytes()
            files[info + "RECORD"] = "".join(path + ",,\\n" for path in [*files, info + "RECORD"])
            with ZipFile(Path(wheel_directory) / name, "w") as wheel:
                for path, content in files.items():
                    wheel.writestr(path, content)
            return name
    '''))
    (source / "message").write_text("first installation")
    (source / "requirements").write_text("")
    (source / "release-source").write_text(SOURCE_URL)
    wheelhouse = index / "wheels"
    wheelhouse.mkdir()
    subprocess.run(["git", "init", "-b", "main", source], check=True, capture_output=True)
    env = {
        **os.environ,
        "CA_RUNTIME": str(tmp_path / "user's runtime"),
        "CA_PYTHON": sys.executable,
        "PIP_NO_INDEX": "1",
        "PIP_NO_CACHE_DIR": "1",
        "PIP_CONFIG_FILE": os.devnull,
        "PIP_INDEX_URL": "https://unselected.invalid/simple/",
        "PIP_EXTRA_INDEX_URL": "https://unselected.invalid/extra/",
        "PIP_PRE": "1",
        "PIP_UPGRADE_STRATEGY": "eager",
        "PIP_FIND_LINKS": str(wheelhouse),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"url.{source.as_uri()}.insteadOf",
        "GIT_CONFIG_VALUE_0": SOURCE_URL + ".git",
        "GIT_AUTHOR_NAME": "Installer Test",
        "GIT_AUTHOR_EMAIL": "installer@example.invalid",
        "GIT_COMMITTER_NAME": "Installer Test",
        "GIT_COMMITTER_EMAIL": "installer@example.invalid",
    }

    def commit():
        subprocess.run(["git", "add", "."], cwd=source, env=env, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Update test distribution"], cwd=source,
                       env=env, check=True, capture_output=True)
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, env=env, text=True).strip()

    commit()

    def publish(version="0.9.0", *, for_upgrade=False):
        (source / "version").write_text(version)
        subprocess.run([sys.executable, "-c", "import backend; backend.build_wheel(" + repr(str(wheelhouse)) + ")"],
                       cwd=source, check=True)
        index_wheels(wheelhouse)
        if not for_upgrade:
            return
        channel.mkdir(exist_ok=True)

        def digest(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()

        project = wheelhouse / f"continuous_assurance-{version}-py3-none-any.whl"
        dependencies = {}
        pending = (source / "requirements").read_text().splitlines()
        while pending:
            req = Requirement(pending.pop())
            if req.name in dependencies:
                continue
            choices = [path for path in wheelhouse.glob(req.name.replace("-", "_") + "-*.whl")
                       if path.name.split("-")[1] in req.specifier]
            if not choices:
                continue  # Exercise rejection of incomplete release metadata at the real preflight.
            chosen = min(choices, key=lambda path: Version(path.name.split("-")[1]))
            dependencies[req.name] = {"name": req.name, "version": chosen.name.split("-")[1],
                                      "wheels": {chosen.name: digest(chosen)}}
            with ZipFile(chosen) as archive:
                info, = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
                pending += [r.removeprefix("Requires-Dist: ") for r in archive.read(info).decode().splitlines()
                            if r.startswith("Requires-Dist: ")]
        record = {"package": "continuous-assurance", "version": version, "dependencies": list(dependencies.values()),
                  "source": {"repository": "hirendra-rathor/continuous-assurance", "ref": "refs/heads/main",
                             "workflow": ".github/workflows/publish-testpypi.yml", "revision": "a" * 40,
                             "run_id": 123, "run_attempt": 1},
                  "wheels": {"fixture": {"filename": project.name, "version": version, "platform": "any",
                                        "sha256": digest(project), "artifact_id": 73}}}
        (channel / (version + ".json")).write_text(json.dumps(record))
        if not Version(version).is_prerelease:
            (channel / "stable.json").write_text(json.dumps({"version": version}))

    publish()

    def install(*args, cwd=tmp_path, installer=REPOSITORY / "install.sh"):
        script = installer.read_text().replace(
            "ca_index=https://pypi.org/simple/", "ca_index=" + index_url)
        return subprocess.run(["/bin/sh", "-s", "--", *args], input=script,
                              cwd=cwd, env=env, capture_output=True, text=True, timeout=120)

    return source, env, commit, install, publish


@pytest.mark.parametrize("location", ["root", "home"])
@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_development_entrypoint_explains_excluded_git_and_recovers(installation, tmp_path, location, entrypoint):
    _, env, _, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    before = None
    if entrypoint == "upgrade":
        installed = install("--dev")
        assert installed.returncode == 0, installed.stderr
        before = installed_state(runtime, env)
    home = tmp_path / "home"
    tools = home / "installed tools"
    tools.mkdir(parents=True)
    marker = tools / "invoked"
    git = tools / "git"
    git.write_text("#!/bin/sh\n: > " + shlex.quote(str(marker)) + "\nexec " + shlex.quote(shutil.which("git")) + ' "$@"\n')
    git.chmod(0o755)
    env["PATH"] = str(tools)

    def update(cwd):
        if entrypoint == "installer":
            return install("--dev", cwd=cwd)
        return subprocess.run([runtime / "bin/ca", "upgrade"], cwd=cwd, env=env, text=True, capture_output=True)

    refused = update(Path(tmp_path.anchor) if location == "root" else home)
    assert refused.returncode != 0 and "Git on PATH is inside" in refused.stderr
    assert "Run from an empty directory" in refused.stderr and not marker.exists()
    assert (installed_state(runtime, env) if runtime.exists() else None) == before
    retry = tmp_path / "empty retry directory"
    retry.mkdir()
    recovered = update(retry)
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr
    assert marker.exists() and installed_state(runtime, env)["version"] == "0.9.0"


def installed_state(runtime, env):
    probe = '''from importlib.metadata import distribution
import json
from continuous_assurance.main import MESSAGE
d = distribution("continuous-assurance")
print(json.dumps({"version": d.version, "origin": json.loads(d.read_text("direct_url.json")) if d.read_text("direct_url.json") else None, "message": MESSAGE}))
'''
    return json.loads(subprocess.check_output([runtime / "bin/python", "-I", "-c", probe], env=env, text=True))


def add_distribution(runtime, name):
    purelib = subprocess.check_output([runtime / "bin/python", "-I", "-c",
        'import sysconfig; print(sysconfig.get_path("purelib"))'], text=True).strip()
    info = Path(purelib) / (name.replace("-", "_") + "-0.9.0.dist-info")
    info.mkdir()
    (info / "METADATA").write_text(f"Name: {name}\nVersion: 0.9.0\n")
    return info


def index_wheels(directory):
    """Expose local wheels through the simple-index format consumed by real pip."""
    projects = {}
    for wheel in directory.glob("*.whl"):
        projects.setdefault(wheel.name.split("-")[0].replace("_", "-"), []).append(wheel)
    for name, wheels in projects.items():
        project = directory.parent / name
        project.mkdir(exist_ok=True)
        (project / "index.html").write_text("\n".join(
            f'<a href="../wheels/{escape(w.name)}">{escape(w.name)}</a>' for w in sorted(wheels)))


def dependency_wheel(directory, name, version, *, requires=()):
    """Supply an installable dependency without a package index or build backend."""
    module = name.replace("-", "_")
    info = f"{module}-{version}.dist-info/"
    files = {
        module + "/__init__.py": f"VERSION = {version!r}\n",
        info + "METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
                           + "".join(f"Requires-Dist: {requirement}\n" for requirement in requires),
        info + "WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    files[info + "RECORD"] = "".join(path + ",,\n" for path in [*files, info + "RECORD"])
    with ZipFile(directory / f"{module}-{version}-py3-none-any.whl", "w") as wheel:
        for path, content in files.items():
            wheel.writestr(path, content)
    index_wheels(directory)


def python_with_state(path, state):
    """Run the installer's actual check with controlled interpreter properties."""
    probe = f"import sys; {state}; code = sys.argv.pop(1); exec(code)"
    path.write_text(f'#!/bin/sh\nshift 2\nexec {shlex.quote(sys.executable)} -I -c {shlex.quote(probe)} "$@"\n')
    path.chmod(0o755)


def test_piped_install_and_same_version_reinstall(installation):
    source, env, commit, install, _ = installation
    first = install("--dev")
    assert first.returncode == 0, first.stdout + first.stderr
    assert "Installation complete" in first.stdout
    runtime = Path(env["CA_RUNTIME"])
    assert installed_state(runtime, env)["message"] == "first installation"
    sentinel = runtime / "preserve-me"
    sentinel.touch()
    (source / "message").write_text("second installation at the same version")
    selected = commit()
    updated = install("--dev")
    assert updated.returncode == 0, updated.stdout + updated.stderr
    state = installed_state(runtime, env)
    assert state["message"] == "second installation at the same version"
    assert state["origin"]["vcs_info"]["commit_id"] == selected
    assert sentinel.is_file()
    # The displayed command must survive spaces and apostrophes.
    activation, = (line for line in updated.stdout.splitlines() if line.startswith('. '))
    assert 'ca setup --assistant codex' in updated.stdout
    launched = subprocess.run(["sh", "-c", activation + "\nca --version"], env=env,
                             text=True, capture_output=True)
    assert launched.returncode == 0, launched.stdout + launched.stderr
    assert launched.stdout.strip() == "0.9.0"


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_entrypoints_select_the_same_source_and_restore_pip(installation, entrypoint):
    source, env, commit, install, _ = installation
    first = install("--dev")
    assert first.returncode == 0, first.stdout + first.stderr
    runtime = Path(env["CA_RUNTIME"])
    before = installed_state(runtime, env)
    sentinel = runtime / "preserve-me"
    sentinel.touch()
    removed = subprocess.run([runtime / "bin/python", "-I", "-m", "pip", "uninstall", "-y", "pip"],
                             env=env, capture_output=True, text=True, timeout=30)
    assert removed.returncode == 0, removed.stdout + removed.stderr
    (source / "message").write_text("updated code at the same package version")
    selected = commit()
    if entrypoint == "installer":
        result = install("--dev")
    else:
        result = subprocess.run([runtime / "bin/ca", "upgrade"],
                                env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    state = installed_state(runtime, env)
    assert state["version"] == before["version"] == "0.9.0"
    assert state["message"] == "updated code at the same package version"
    assert state["origin"]["vcs_info"]["commit_id"] == selected != before["origin"]["vcs_info"]["commit_id"]
    assert state["origin"]["url"] == SOURCE_URL + ".git"
    assert state["origin"]["vcs_info"]["requested_revision"] == selected
    if entrypoint == "upgrade":
        assert f"Git commit: {selected}" in result.stdout
        assert (runtime / "refreshed-by-release").read_text() == "updated code at the same package version"
    assert sentinel.is_file()
    launched = subprocess.run([runtime / "bin/ca", "--version"], env=env, capture_output=True, text=True)
    assert launched.returncode == 0, launched.stderr
    assert launched.stdout.strip() == "0.9.0"


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_retains_compatible_dependencies_and_reconciles_one_resolved_commit(installation, entrypoint, tmp_path, tmp_path_factory):
    source, env, commit, install, _ = installation
    wheelhouse = Path(env["PIP_FIND_LINKS"])
    kept, changed, added = "ca-test-kept", "ca-test-changed", "ca-test-added"
    for name in (kept, changed):
        dependency_wheel(wheelhouse, name, "1.0")
    (source / "requirements").write_text(f"{kept}>=1,<3\n{changed}>=1,<3\n")
    commit()
    first = install("--dev")
    assert first.returncode == 0, first.stdout + first.stderr
    runtime = Path(env["CA_RUNTIME"])
    kept_file = Path(subprocess.check_output([runtime / "bin/python", "-I", "-c",
        "import ca_test_kept; print(ca_test_kept.__file__)"], env=env, text=True).strip())
    kept_file.write_text("VERSION = '1.0'\nPRESERVED = True\n")
    for name, version in ((kept, "2.0"), (changed, "2.0"), (added, "1.0")):
        dependency_wheel(wheelhouse, name, version)
    (source / "message").write_text("selected source at the same version")
    (source / "requirements").write_text(f"{kept}>=1,<3\n{changed}>=2,<3\n{added}>=1\n")
    selected = commit()
    (source / "message").write_text("branch moved after main verification")
    (source / "requirements").write_text(f"{kept}>=2,<3\n")
    moved = commit()
    subprocess.run(["git", "update-ref", "refs/heads/main", selected], cwd=source, env=env, check=True)
    # Move the remote branch after ls-remote has advertised main. Both package
    # builds must use that verified commit despite the subsequent branch move.
    # The dispatcher represents an installed tool outside the caller's project.
    wrapper = tmp_path_factory.mktemp("installed-git-tools")
    marker = tmp_path / "move-branch"
    marker.touch()
    real_git = shutil.which("git")
    (wrapper / "git").write_text(textwrap.dedent(f'''\
        #!{sys.executable}
        from pathlib import Path
        import subprocess, sys
        result = subprocess.run([{real_git!r}, *sys.argv[1:]])
        marker = Path({str(marker)!r})
        if result.returncode == 0 and "ls-remote" in sys.argv and marker.exists():
            subprocess.run([{real_git!r}, "-C", {str(source)!r}, "update-ref", "refs/heads/main", {moved!r}], check=True)
            marker.unlink()
        sys.exit(result.returncode)
    '''))
    (wrapper / "git").chmod(0o755)
    env["PATH"] = str(wrapper) + os.pathsep + env["PATH"]
    result = install("--dev") if entrypoint == "installer" else subprocess.run(
        [runtime / "bin/ca", "upgrade"], env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not marker.exists()
    state = installed_state(runtime, env)
    assert state["message"] == "selected source at the same version"
    assert state["origin"]["vcs_info"]["commit_id"] == selected
    assert kept_file.read_text() == "VERSION = '1.0'\nPRESERVED = True\n"
    versions = subprocess.check_output([runtime / "bin/python", "-I", "-c",
        "from importlib.metadata import version; print(version('ca-test-changed'), version('ca-test-added'))"],
        env=env, text=True).strip()
    assert versions == "2.0 1.0"
    checked = subprocess.run([runtime / "bin/python", "-I", "-m", "pip", "check"],
                             env=env, capture_output=True, text=True)
    assert checked.returncode == 0, checked.stdout + checked.stderr


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_missing_dependency_reports_partial_update_without_success(installation, entrypoint, tmp_path):
    source, env, commit, install, _ = installation
    first = install("--dev")
    assert first.returncode == 0, first.stdout + first.stderr
    runtime = Path(env["CA_RUNTIME"])
    (source / "requirements").write_text("ca-test-unavailable>=1\n")
    (source / "message").write_text("replacement before dependency failure")
    selected = commit()
    result = install("--dev") if entrypoint == "installer" else subprocess.run(
        [runtime / "bin/ca", "upgrade"], env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode != 0
    assert ("Package installation may be incomplete" if entrypoint == "upgrade" else "environment may have changed") in result.stderr
    assert "Installation complete" not in result.stdout
    assert "Installed Continuous Assurance" not in result.stdout
    assert installed_state(runtime, env)["origin"]["vcs_info"]["commit_id"] == selected
    if entrypoint == "upgrade":
        assert "--dev" in result.stderr
        recovery = next(line.strip() for line in result.stderr.splitlines() if line.startswith("  curl "))
        # Supply the missing dependency and serve the real installer through a
        # local curl substitute; execute the complete printed recovery command.
        dependency_wheel(Path(env["PIP_FIND_LINKS"]), "ca-test-unavailable", "1.0")
        wrapper = tmp_path / "recovery-bin"
        wrapper.mkdir()
        script = wrapper / "install.sh"
        script.write_text((REPOSITORY / "install.sh").read_text().replace(
            "ca_index=https://pypi.org/simple/", "ca_index=" + Path(env["PIP_FIND_LINKS"]).parent.as_uri() + "/"))
        curl = wrapper / "curl"
        curl.write_text("#!/bin/sh\ncat " + shlex.quote(str(script)) + "\n")
        curl.chmod(0o755)
        repaired = subprocess.run(["sh", "-c", recovery], env={**env, "PATH": str(wrapper) + os.pathsep + env["PATH"]},
                                  capture_output=True, text=True, timeout=120)
        assert repaired.returncode == 0, repaired.stdout + repaired.stderr
        assert (runtime / "refreshed-by-release").read_text() == "replacement before dependency failure"


@pytest.mark.parametrize("kind", ["occupied", "broken", "editable", "missing-activation"])
def test_rejects_unsuitable_destinations_without_replacing_them(installation, kind):
    _, env, _, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    if kind == "missing-activation":
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", runtime], check=True)
        (runtime / "bin/activate").unlink()
    elif kind == "editable":
        subprocess.run([sys.executable, "-m", "venv", runtime], check=True)
        info = add_distribution(runtime, "continuous-assurance")
        (info / "direct_url.json").write_text('{"dir_info": {"editable": true}}')
    else:
        runtime.mkdir()
        if kind == "broken":
            (runtime / "pyvenv.cfg").touch()
            (runtime / "bin").mkdir()
            (runtime / "bin/python").symlink_to(runtime / "removed-base-python")
    sentinel = runtime / "preserve-me"
    sentinel.write_text("existing content")
    result = install()
    assert result.returncode != 0
    expected = {"editable": "Editable", "occupied": "not a usable virtual environment",
                "missing-activation": "Missing activation script",
                "broken": "base Python may have been removed"}[kind]
    assert expected in result.stderr
    if kind == "broken":
        assert "move this environment aside" in result.stderr
        assert "same CA_RUNTIME" in result.stderr
        assert (runtime / "bin/python").is_symlink()
    if kind == "missing-activation":
        assert not (runtime / "bin/activate").exists()
        assert not (runtime / "bin/pip").exists()
    assert sentinel.read_text() == "existing content"
    assert "Installation complete" not in result.stdout


def test_failed_ensurepip_allows_retry_in_the_new_environment(installation, tmp_path):
    _, env, _, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    # Keep real venv creation and simulate an interpreter missing ensurepip on the first attempt.
    unavailable = tmp_path / "missing-ensurepip.sh"
    unavailable.write_text((REPOSITORY / "install.sh").read_text().replace(
        '"ensurepip", "--default-pip"', '"missing_ensurepip", "--default-pip"'))
    failed = install(installer=unavailable)
    assert failed.returncode != 0
    assert "Could not prepare pip" in failed.stderr and "same CA_RUNTIME" in failed.stderr
    assert (runtime / "bin/activate").is_file()
    assert not (runtime / "bin/ca").exists()
    sentinel = runtime / "preserve-me"
    sentinel.touch()
    retry = install()
    assert retry.returncode == 0, retry.stderr
    assert "Creating virtual environment" not in retry.stdout
    assert sentinel.is_file()
    assert installed_state(runtime, env)["version"] == "0.9.0"


def test_failed_download_reports_recovery_without_success(installation):
    _, env, _, install, _ = installation
    result = install("--version", "99.0.0")
    assert result.returncode != 0
    assert "Correct the reported error and rerun" in result.stderr
    assert "Installation complete" not in result.stdout
    runtime = Path(env["CA_RUNTIME"])
    assert (runtime / "pyvenv.cfg").is_file()
    assert not (runtime / "bin/ca").exists()
    assert install().returncode == 0


@pytest.mark.parametrize("arguments,diagnostic", [
    (("--version",), "requires a package version"),
    (("--dev", "--version", "0.9.0"), "cannot be used together"),
    (("--version", "0.9.0", "--dev"), "cannot be used together"),
    (("--version", "0.9.*"), "Use one package version"),
    (("--ref", "main"), "Unknown argument"),
    (("--unknown",), "Unknown argument"),
])
def test_invalid_options_do_not_create_environment(installation, arguments, diagnostic):
    _, env, _, install, _ = installation
    result = install(*arguments)
    assert result.returncode != 0
    assert diagnostic in result.stderr
    assert not Path(env["CA_RUNTIME"]).exists()


@pytest.mark.parametrize("kind,diagnostic", [
    ("missing-python", "Python is required"),
    ("old-python", "Python 3.11 or newer is required"),
    ("missing-git", "Git is required"),
])
def test_missing_prerequisites_fail_before_creating_environment(installation, tmp_path, kind, diagnostic):
    _, env, _, install, _ = installation
    if kind == "missing-python":
        env["CA_PYTHON"] = str(tmp_path / "missing-python")
    elif kind == "old-python":
        python = tmp_path / "old-python"
        python_with_state(python, "sys.version_info = (3, 10)")
        env["CA_PYTHON"] = str(python)
    else:
        path = tmp_path / "empty-path"
        path.mkdir()
        env["PATH"] = str(path)
    result = install("--dev")
    assert result.returncode != 0
    assert diagnostic in result.stderr
    assert not Path(env["CA_RUNTIME"]).exists()


@pytest.mark.parametrize("kind", ["prefix-mismatch", "system-python", "old-python"])
def test_existing_interpreter_must_match_the_supported_environment(installation, kind):
    _, env, _, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    (runtime / "bin").mkdir(parents=True)
    (runtime / "pyvenv.cfg").touch()
    state = f"sys.prefix = {str(runtime)!r}; sys.base_prefix = '/base-python'"
    state += {"prefix-mismatch": "; sys.prefix = '/other-environment'",
              "system-python": "; sys.base_prefix = sys.prefix",
              "old-python": "; sys.version_info = (3, 10)"}[kind]
    python_with_state(runtime / "bin/python", state)
    result = install()
    assert result.returncode != 0
    assert "Expected a Python 3.11+ virtual environment at " + str(runtime) in result.stderr
    assert "The selected environment cannot be used" in result.stderr
    assert (runtime / "pyvenv.cfg").is_file()


@pytest.mark.parametrize("version,accepted", [
    ("0.11.0", True), ("1!2.0rc1", True), ("1.0.post1.dev2", True), ("v1.0", True),
    ("1.0+local.1", True), ("1.*", False), ("1,>=2", False), ("1;echo", False), ("", False),
])
def test_version_grammar_agrees_between_entrypoints(installation, version, accepted):
    _, env, _, install, _ = installation
    # An occupied destination stops valid selections before package installation.
    Path(env["CA_RUNTIME"]).mkdir()
    result = install("--version", version)
    assert result.returncode != 0
    if accepted:
        assert release_version(version) == version
        assert "not a usable virtual environment" in result.stderr
    else:
        with pytest.raises(argparse.ArgumentTypeError):
            release_version(version)
        assert "Use one package version" in result.stderr


def test_bootstrap_version_grammar_matches_runtime():
    literal = next(line.removeprefix("pattern = ")
                   for line in (REPOSITORY / "install.sh").read_text().splitlines()
                   if line.startswith("pattern = "))
    assert ast.literal_eval(literal) == VERSION_PATTERN


def test_prerelease_only_index_requires_an_explicit_version(installation):
    source, env, _, install, publish = installation
    runtime = Path(env["CA_RUNTIME"])
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", runtime], check=True)
    (Path(env["PIP_FIND_LINKS"]) / "continuous_assurance-0.9.0-py3-none-any.whl").unlink()
    publish("0.3.0rc1")
    assert not (source.parent / "protected release records").exists()
    refused = install()
    assert refused.returncode != 0
    assert "compatible stable release" in refused.stderr and "--version" in refused.stderr
    assert not (runtime / "bin/ca").exists()
    selected = install("--version", "0.3.0rc1")
    assert selected.returncode == 0, selected.stderr
    assert installed_state(runtime, env)["version"] == "0.3.0rc1"
    assert "Installed Continuous Assurance 0.3.0rc1." in selected.stdout
    assert install().returncode != 0
    assert installed_state(runtime, env)["version"] == "0.3.0rc1"


@pytest.mark.parametrize("source_only", ["continuous-assurance", "ca-leaf"])
def test_release_requires_wheels_for_project_and_transitive_dependencies(installation, source_only):
    source, env, _, install, publish = installation
    wheels = Path(env["PIP_FIND_LINKS"])
    dependency_wheel(wheels, "ca-parent", "1.0", requires=["ca-leaf>=1"])
    (source / "requirements").write_text("ca-parent>=1")
    publish("1.0")
    project = wheels.parent / source_only
    project.mkdir(exist_ok=True)
    # An invalid source archive would fail during unpacking if pip considered it.
    archive = project / (source_only.replace("-", "_") + "-1.0.tar.gz")
    archive.touch()
    (project / "index.html").write_text(f'<a href="{archive.name}">{archive.name}</a>')
    result = install("--version", "1.0")
    assert result.returncode != 0
    assert f"No matching distribution found for {source_only}" in result.stderr
    assert not (Path(env["CA_RUNTIME"]) / "bin/ca").exists()


@pytest.mark.parametrize("fault,diagnostic", [
    ("version", "ca --version reported '0.1'. Expected 0.9.0."),
    ("import", "ImportError: missing CLI dependency"),
    ("missing", "Cannot start ca --version"),
])
def test_installer_explains_final_startup_failure(installation, fault, diagnostic):
    source, _, _, install, publish = installation
    main = source / "main_template.py"
    if fault == "version":
        main.write_text(main.read_text().replace('print(version("continuous-assurance"))', 'print("0.1")'))
    elif fault == "import":
        main.write_text('raise ImportError("missing CLI dependency")\n' + main.read_text())
    else:
        backend = source / "backend.py"
        backend.write_text(backend.read_text().replace("ca = continuous_assurance.main:run", ""))
    publish()
    result = install()
    assert result.returncode != 0
    assert diagnostic in result.stderr
    if fault == "import":
        assert "ca --version exited with status 1" in result.stderr
    assert "Installation complete" not in result.stdout


@pytest.mark.parametrize("fault", ["missing-manifest", "project-digest", "dependency-digest", "missing-hash",
                                   "missing-transitive", "incompatible-platform"])
def test_upgrade_preflight_preserves_the_target(installation, fault):
    source, env, _, install, publish = installation
    runtime = Path(env["CA_RUNTIME"])
    assert install().returncode == 0
    before = installed_state(runtime, env)
    wheelhouse = Path(env["PIP_FIND_LINKS"])
    dependency_wheel(wheelhouse, "ca-leaf", "1.0")
    dependency_wheel(wheelhouse, "ca-parent", "2.0", requires=["ca-leaf>=1"])
    (source / "requirements").write_text("ca-parent>=2")
    publish("0.10.0", for_upgrade=True)
    path = source.parent / "protected release records/0.10.0.json"
    record = json.loads(path.read_bytes())
    leaf = next(d for d in record["dependencies"] if d["name"] == "ca-leaf")
    project = record["wheels"]["fixture"]
    if fault == "project-digest":
        project["sha256"] = "a" * 64
    elif fault == "dependency-digest":
        leaf["wheels"][next(iter(leaf["wheels"]))] = "a" * 64
    elif fault == "missing-hash":
        leaf["wheels"].clear()
    elif fault == "missing-transitive":
        record["dependencies"].remove(leaf)
    elif fault == "incompatible-platform":
        project["platform"] = "fixture_arch"
        project["filename"] = project["filename"].replace("-any.whl", "-fixture_arch.whl")
    path.write_text(json.dumps(record))
    if fault == "missing-manifest":
        path.unlink()
    result = subprocess.run([runtime / "bin/ca", "upgrade"], cwd=source, env=env, capture_output=True, text=True)
    assert result.returncode and "verified wheel" in result.stderr and "was not changed" in result.stderr
    assert installed_state(runtime, env) == before


@pytest.mark.parametrize("character", ["$", "`", '"', "\\"])
def test_rejects_paths_that_pip_cannot_quote(installation, character):
    _, env, _, install, _ = installation
    env["CA_RUNTIME"] += character
    result = install()
    assert result.returncode != 0
    assert "pip launchers cannot safely represent that path" in result.stderr
    assert not Path(env["CA_RUNTIME"]).exists()


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_release_install_selection_upgrade_and_recovery(installation, entrypoint, tmp_path):
    source, env, _, install, publish = installation
    wheelhouse = Path(env["PIP_FIND_LINKS"])
    dependency_wheel(wheelhouse, "ca-test-leaf", "1.0")
    dependency_wheel(wheelhouse, "ca-test-kept", "1.0", requires=["ca-test-leaf>=1"])
    dependency_wheel(wheelhouse, "ca-test-changed", "1.0")
    (source / "requirements").write_text("ca-test-kept>=1,<3\nca-test-changed>=1,<3\n")
    publish(for_upgrade=entrypoint == "upgrade")
    empty_path = tmp_path / "no-git"
    empty_path.mkdir()
    env["PATH"] = str(empty_path)
    first = install()
    assert first.returncode == 0, first.stdout + first.stderr
    runtime = Path(env["CA_RUNTIME"])
    assert installed_state(runtime, env)["origin"] is None
    sentinel = runtime / "preserve-me"
    sentinel.touch()
    # Ambient config must not redirect the selected index or upgrade dependencies eagerly.
    (runtime / "pip.conf").write_text("[global]\nextra-index-url = https://unselected.invalid/simple/\npre = true\n"
                                      "[install]\nupgrade-strategy = eager\n")
    env["PIP_CONFIG_FILE"] = str(runtime / "pip.conf")
    configured = subprocess.check_output(
        [runtime / "bin/python", "-I", "-m", "pip", "--isolated", "config", "list"], env=env, text=True)
    assert "install.upgrade-strategy='eager'" in configured
    assert "unselected.invalid" in configured
    kept_file = Path(subprocess.check_output([runtime / "bin/python", "-I", "-c",
        "import ca_test_kept; print(ca_test_kept.__file__)"], env=env, text=True).strip())
    kept_file.write_text("VERSION = '1.0'\nPRESERVED = True\n")
    dependency_wheel(wheelhouse, "ca-test-kept", "2.0")
    dependency_wheel(wheelhouse, "ca-test-changed", "2.0")
    (source / "message").write_text("new stable release")
    (source / "requirements").write_text("ca-test-kept>=1,<3\nca-test-changed>=2,<3\n")
    publish("0.10.0", for_upgrade=entrypoint == "upgrade")
    (source / "message").write_text("unselected prerelease")
    publish("0.11.0rc1", for_upgrade=entrypoint == "upgrade")

    def update(*args):
        return install(*args) if entrypoint == "installer" else subprocess.run(
            [runtime / "bin/ca", "upgrade", *args], env=env, capture_output=True, text=True, timeout=120)

    result = update()
    assert result.returncode == 0, result.stdout + result.stderr
    state = installed_state(runtime, env)
    assert state == {"version": "0.10.0", "origin": None, "message": "new stable release"}
    assert ("Checking for updates: file:" if entrypoint == "upgrade" else "Package index: file:") in result.stdout
    assert "unselected.invalid" not in result.stdout + result.stderr
    assert kept_file.read_text() == "VERSION = '1.0'\nPRESERVED = True\n"
    if entrypoint == "upgrade":
        assert (runtime / "refreshed-by-release").read_text() == "new stable release"
    repeated = update()
    assert repeated.returncode == 0, repeated.stdout + repeated.stderr
    assert kept_file.read_text() == "VERSION = '1.0'\nPRESERVED = True\n"
    if entrypoint == "upgrade":
        assert "already up to date" in repeated.stdout
    missing = update("--version", "99.0.0")
    assert missing.returncode != 0
    assert ("The package was not changed" if entrypoint == "upgrade" else "99.0.0") in missing.stderr
    assert installed_state(runtime, env) == state
    pinned = update("--version", "0.9.0")
    assert pinned.returncode == 0, pinned.stdout + pinned.stderr
    assert installed_state(runtime, env)["version"] == "0.9.0"
    assert sentinel.is_file()
    checked = subprocess.run([runtime / "bin/python", "-I", "-m", "pip", "check"],
                             env=env, text=True, capture_output=True)
    assert checked.returncode == 0, checked.stdout + checked.stderr


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
@pytest.mark.parametrize("newer", ["0.10.0rc1", "0.10.0"])
def test_default_release_preserves_a_newer_installation(installation, entrypoint, newer):
    source, env, _, install, publish = installation
    publish(newer, for_upgrade=entrypoint == "upgrade")
    assert install("--version", newer).returncode == 0
    # Withdraw the newer wheel so pip sees only the older stable release.
    (Path(env["PIP_FIND_LINKS"]) / f"continuous_assurance-{newer}-py3-none-any.whl").unlink()
    publish("0.9.0", for_upgrade=entrypoint == "upgrade")
    runtime = Path(env["CA_RUNTIME"])
    before = installed_state(runtime, env)

    def update(*args):
        if entrypoint == "installer":
            return install(*args)
        return subprocess.run([runtime / "bin/ca", "upgrade", *args], cwd=source, env=env,
                              text=True, capture_output=True)

    refused = update()
    assert refused.returncode != 0
    assert ("newer than approved stable" if entrypoint == "upgrade" else "newer than the latest stable") in refused.stderr
    assert "--version" in refused.stderr and installed_state(runtime, env) == before
    assert not (runtime / "refreshed-by-release").exists()
    selected = update("--version", "v0.9.0")
    assert selected.returncode == 0, selected.stderr
    assert installed_state(runtime, env)["version"] == "0.9.0"


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_explicit_release_normalizes_pep440_input(installation, entrypoint):
    source, env, _, install, publish = installation
    publish("0.10.0rc1", for_upgrade=entrypoint == "upgrade")
    if entrypoint == "upgrade":
        assert install().returncode == 0
        result = subprocess.run([Path(env["CA_RUNTIME"]) / "bin/ca", "upgrade", "--version", "v0.10.0_RC1"],
                                cwd=source, env=env, text=True, capture_output=True)
    else:
        result = install("--version", "v0.10.0_RC1")
    assert result.returncode == 0, result.stderr
    assert installed_state(Path(env["CA_RUNTIME"]), env)["version"] == "0.10.0rc1"


def test_installer_switches_sources_in_the_default_environment_at_the_same_version(installation, tmp_path):
    source, env, commit, install, _ = installation
    del env["CA_RUNTIME"]
    env["HOME"] = str(tmp_path)
    runtime = tmp_path / ".virtualenvs/continuous-assurance"
    assert install().returncode == 0
    sentinel = runtime / "preserve-me"
    sentinel.touch()
    (source / "message").write_text("development build")
    revision = commit()
    dev = install("--dev")
    assert dev.returncode == 0, dev.stderr
    assert installed_state(runtime, env)["origin"]["vcs_info"]["commit_id"] == revision
    release = install()
    assert release.returncode == 0, release.stderr
    assert installed_state(runtime, env) == {"version": "0.9.0", "origin": None, "message": "first installation"}
    assert sentinel.is_file()


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_build_dependencies_use_only_the_selected_index(installation, entrypoint, tmp_path):
    source, env, commit, install, _ = installation
    if entrypoint == "upgrade":
        first = install("--dev")
        assert first.returncode == 0, first.stdout + first.stderr
    wheelhouse = Path(env["PIP_FIND_LINKS"])
    dependency_wheel(wheelhouse, "ca-test-build", "1.0")
    ambient_wheels = tmp_path / "ambient-index/wheels"
    ambient_wheels.mkdir(parents=True)
    dependency_wheel(ambient_wheels, "ca-test-build", "2.0")
    env["PIP_FIND_LINKS"] = str(ambient_wheels)
    configuration = source / "pyproject.toml"
    configuration.write_text(configuration.read_text().replace(
        "requires = []", 'requires = ["ca-test-build>=1"]'))
    backend = source / "backend.py"
    backend.write_text("import ca_test_build\nassert ca_test_build.VERSION == '1.0'\n" + backend.read_text())
    (source / "message").write_text("built with the selected dependency")
    selected = commit()
    runtime = Path(env["CA_RUNTIME"])
    result = install("--dev") if entrypoint == "installer" else subprocess.run(
        [runtime / "bin/ca", "upgrade"], env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    state = installed_state(runtime, env)
    assert state["message"] == "built with the selected dependency"
    assert state["origin"]["vcs_info"]["commit_id"] == selected


@pytest.mark.parametrize("damage,options", [("module", ()), ("launcher", ("--version", "0.9.0"))])
def test_release_installer_repairs_missing_files_without_replacing_dependencies(installation, damage, options):
    source, env, _, install, publish = installation
    wheelhouse = Path(env["PIP_FIND_LINKS"])
    dependency_wheel(wheelhouse, "ca-test-kept", "1.0")
    (source / "requirements").write_text("ca-test-kept>=1,<3\n")
    publish()
    first = install(*options)
    assert first.returncode == 0, first.stdout + first.stderr
    runtime = Path(env["CA_RUNTIME"])
    purelib = Path(subprocess.check_output([runtime / "bin/python", "-I", "-c",
        'import sysconfig; print(sysconfig.get_path("purelib"))'], text=True).strip())
    kept = purelib / "ca_test_kept/__init__.py"
    kept.write_text("VERSION = '1.0'\nPRESERVED = True\n")
    dependency_wheel(wheelhouse, "ca-test-kept", "2.0")
    damaged = purelib / "continuous_assurance/main.py" if damage == "module" else runtime / "bin/ca"
    damaged.unlink()
    result = install(*options)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Reinstalling Continuous Assurance 0.9.0." in result.stdout
    assert "Traceback" not in result.stderr and "Cannot start ca" not in result.stderr
    assert damaged.is_file()
    assert installed_state(runtime, env)["version"] == "0.9.0"
    assert kept.read_text() == "VERSION = '1.0'\nPRESERVED = True\n"
    repeated = install(*options)
    assert repeated.returncode == 0, repeated.stdout + repeated.stderr
    assert "Reinstalling Continuous Assurance" not in repeated.stdout


def test_corrupt_origin_is_rejected_without_traceback_or_changes(installation):
    _, env, _, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    subprocess.run([sys.executable, "-m", "venv", runtime], check=True)
    info = add_distribution(runtime, "continuous-assurance")
    origin = info / "direct_url.json"
    origin.write_text('{"vcs_info":')
    result = install("--dev")
    assert result.returncode != 0
    assert "Cannot read installation metadata" in result.stderr
    assert "Traceback" not in result.stderr
    assert "GitHub repository:" not in result.stdout
    assert origin.read_text() == '{"vcs_info":'


def test_release_repair_failure_does_not_report_completion(installation):
    _, env, _, install, _ = installation
    first = install()
    assert first.returncode == 0, first.stdout + first.stderr
    runtime = Path(env["CA_RUNTIME"])
    (runtime / "bin/ca").unlink()
    pip_main = Path(subprocess.check_output([runtime / "bin/python", "-I", "-c",
        "import pip; from pathlib import Path; print(Path(pip.__file__).with_name('__main__.py'))"], text=True).strip())
    # Keep real discovery and ordinary upgrade; fail only the repair subprocess.
    pip_main.write_text("import sys\nfrom pip._internal.cli.main import main\n"
                        "if '--force-reinstall' in sys.argv:\n"
                        "    sys.exit('ERROR: Simulated repair download failure')\n"
                        "sys.exit(main())\n")
    result = install()
    assert result.returncode != 0
    assert "Reinstalling Continuous Assurance 0.9.0" in result.stdout
    assert "Correct the reported error and rerun" in result.stderr
    assert "Simulated repair download failure" in result.stderr
    assert "Installation complete" not in result.stdout


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_unavailable_index_cannot_report_success_for_installed_release(installation, entrypoint):
    _, env, _, install, publish = installation
    if entrypoint == "upgrade":
        publish(for_upgrade=True)
    assert install().returncode == 0
    runtime = Path(env["CA_RUNTIME"])
    before = installed_state(runtime, env)
    index = Path(env["PIP_FIND_LINKS"]).parent
    index.rename(index.with_name("unavailable-index"))
    result = install() if entrypoint == "installer" else subprocess.run(
        [runtime / "bin/ca", "upgrade"], env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode != 0
    assert "already up to date" not in result.stdout and "Installation complete" not in result.stdout
    if entrypoint == "upgrade":
        assert "The package was not changed" in result.stderr
        assert "verified wheel" in result.stderr
    else:
        assert "could not select a compatible stable release" in result.stderr
        assert "WARNING: Location" in result.stderr and "continuous-assurance/" in result.stderr
        assert "--version" not in result.stderr and "--dev" not in result.stderr
    assert installed_state(runtime, env) == before
    assert not (runtime / "refreshed-by-release").exists()


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_unadvertised_pull_commit_is_rejected_before_building(installation, entrypoint, tmp_path):
    source, env, commit, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    if entrypoint == "upgrade":
        first = install("--dev")
        assert first.returncode == 0, first.stdout + first.stderr
        previous = installed_state(runtime, env)
    marker = tmp_path / "BUILD_EXECUTED"
    backend = source / "backend.py"
    backend.write_text(f"from pathlib import Path\nPath({str(marker)!r}).touch()\n" + backend.read_text())
    unaccepted = commit()
    subprocess.run(["git", "update-ref", "refs/pull/99/head", unaccepted], cwd=source, env=env, check=True)
    subprocess.run(["git", "update-ref", "-d", "refs/heads/main"], cwd=source, env=env, check=True)
    result = install("--dev") if entrypoint == "installer" else subprocess.run(
        [runtime / "bin/ca", "upgrade"], env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0 and "verify the main branch of the GitHub repository" in result.stderr
    assert not marker.exists()
    if entrypoint == "upgrade":
        assert installed_state(runtime, env) == previous
    else:
        assert not runtime.exists()


@pytest.mark.parametrize("entrypoint", ["installer", "upgrade"])
def test_caller_checkout_cannot_rewrite_the_verified_upstream(installation, entrypoint, tmp_path):
    source, env, commit, install, _ = installation
    runtime = Path(env["CA_RUNTIME"])
    if entrypoint == "upgrade":
        first = install("--dev")
        assert first.returncode == 0, first.stdout + first.stderr
    selected = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, env=env, text=True).strip()
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], env=env, check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config",
                    "url." + (tmp_path / "not-the-upstream").as_uri() + ".insteadOf", SOURCE_URL + ".git"],
                   env=env, check=True)
    result = install("--dev") if entrypoint == "installer" else subprocess.run(
        [runtime / "bin/ca", "upgrade"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert installed_state(runtime, env)["origin"]["vcs_info"]["commit_id"] == selected
