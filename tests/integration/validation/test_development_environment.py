"""Verify development setup, installed imports, and Make checkpoint selection.

Setup tests substitute installation tools in temporary directories; one executes
the setup script's Python probe with installed dependencies. The product import
test uses the installed package, and Make checks inspect commands without
executing suites.
"""

from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest


REPOSITORY = Path(__file__).resolve().parents[3]


def executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\nset -eu\n" + text)
    path.chmod(0o755)
    return path


@pytest.fixture
def setup_environment(tmp_path):
    root = tmp_path / "repository with $dollars"
    (root / ".codex").mkdir(parents=True)
    script = root / ".codex/setup.sh"
    script.write_bytes((REPOSITORY / ".codex/setup.sh").read_bytes())
    for name in ("pyproject.toml", "uv.lock", "package.json", "package-lock.json"):
        (root / name).touch()
    bin_path = tmp_path / "bin"
    bin_path.mkdir()
    # A fixed PATH makes the absence of OPA independent of the developer machine.
    for name in (
        "bash",
        "git",
        "make",
        "node",
        "dirname",
        "basename",
        "mkdir",
        "awk",
        "touch",
        "mktemp",
        "chmod",
        "mv",
        "rm",
        "cp",
    ):
        target = shutil.which(name)
        assert target, name
        (bin_path / name).symlink_to(target)
    for name in ("uv", "npm"):
        executable(bin_path / name, "exit 0\n")
    executable(root / "node_modules/.bin/mmdc", "exit 0\n")
    browser = executable(bin_path / "browser", "exit 0\n")
    executable(
        bin_path / "uname",
        'if [[ "$1" == -s ]]; then echo Linux; else echo x86_64; fi\n',
    )
    manifest = Path("distribution/opa/release.json")
    release = json.loads((REPOSITORY / manifest).read_text())
    payload = executable(
        tmp_path / "opa-payload", f"printf 'Version: {release['version']}\\nRego Version: v1\\n'\n"
    )
    release["targets"]["Linux-x86_64"]["sha256"] = sha256(payload.read_bytes()).hexdigest()
    (root / manifest).parent.mkdir(parents=True)
    (root / manifest).write_text(json.dumps(release))
    executable(
        bin_path / "curl",
        'echo download >> "$DOWNLOAD_LOG"\nwhile [[ "$1" != --output ]]; do shift; done\ncp "$OPA_PAYLOAD" "$2"\n',
    )
    env = {
        **os.environ,
        "PATH": str(bin_path),
        "HOME": str(tmp_path),
        "CODEX_CLOUD_RUNTIME_DIR": str(tmp_path / "runtime"),
        "CODEX_CLOUD_SHELL_INIT": str(tmp_path / "bashrc"),
        "PUPPETEER_EXECUTABLE_PATH": str(browser),
        "OPA_PAYLOAD": str(payload),
        "DOWNLOAD_LOG": str(tmp_path / "downloads"),
    }
    env.pop("OPA", None)
    return script, env


def run_setup(script, env, *arguments):
    return subprocess.run(
        ["/bin/bash", str(script), *arguments],
        env=env,
        text=True,
        capture_output=True,
        timeout=20,
    )


def test_setup_checks_installed_python_dependencies(setup_environment):
    script, env = setup_environment
    # Keep installation offline, but execute the script's own import command so
    # dependency changes cannot leave an unchecked setup probe behind.
    executable(
        Path(env["PATH"]) / "uv",
        'if [[ "$1" == sync ]]; then exit 0; fi\n'
        '[[ "$1" == run && "$2" == --locked && "$3" == python ]]\n'
        'shift 3\n'
        'exec "$SETUP_TEST_PYTHON" -I "$@"\n',
    )
    env["SETUP_TEST_PYTHON"] = sys.executable
    completed = run_setup(script, env)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "Python environment ready" in completed.stdout


def test_setup_prepares_quoted_tool_paths_and_preserves_shell_startup(setup_environment):
    script, env = setup_environment
    startup = Path(env["HOME"]) / ".bashrc"
    alternate = Path(env["CODEX_CLOUD_SHELL_INIT"])
    for path in (startup, alternate):
        path.write_text("# personal shell settings\n")
    for _ in range(2):
        completed = run_setup(script, env)
        assert completed.returncode == 0, completed.stdout + completed.stderr
    opa = Path(env["CODEX_CLOUD_RUNTIME_DIR"]) / "bin/opa"
    assert opa.read_bytes() == Path(env["OPA_PAYLOAD"]).read_bytes()
    assert Path(env["DOWNLOAD_LOG"]).read_text().splitlines() == ["download"]
    environment = Path(env["CODEX_CLOUD_RUNTIME_DIR"]) / "environment.sh"
    selected = subprocess.check_output(
        ["/bin/bash", "-c", 'source "$1" && printf "%s\\n" "$OPA" "$MMDC" "$PATH"', "check", str(environment)],
        env=env, text=True).splitlines()
    assert selected == [str(opa), str(script.parents[1] / "node_modules/.bin/mmdc"), env["PATH"]]
    assert all(path.read_text() == "# personal shell settings\n" for path in (startup, alternate))
    assert run_setup(script, env, "--check").returncode == 0
    # A validation shell can inherit the prepared OPA path. Setup must
    # still verify cached bytes instead of treating that path as an override.
    env["OPA"] = str(opa)
    opa.write_text("corrupted cache")
    completed = run_setup(script, env)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert opa.read_bytes() == Path(env["OPA_PAYLOAD"]).read_bytes()
    assert Path(env["DOWNLOAD_LOG"]).read_text().splitlines() == [
        "download",
        "download",
    ]


@pytest.mark.parametrize("ci,opt_in,disabled", [("", "1", False), ("true", "", False), ("true", "1", True)])
def test_prepared_browser_preserves_the_local_sandbox_and_arguments(setup_environment, tmp_path, ci, opt_in, disabled):
    script, env = setup_environment
    env["BROWSER_ARGUMENTS"] = str(tmp_path / "browser-arguments")
    executable(Path(env["PUPPETEER_EXECUTABLE_PATH"]), 'printf "%s\\n" "$@" > "$BROWSER_ARGUMENTS"\n')
    completed = run_setup(script, env)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    browser = Path(env["CODEX_CLOUD_RUNTIME_DIR"]) / "bin/chromium"
    arguments = ["--headless=new", "file:///tmp/page with spaces.html"]
    env.update(CI=ci, CA_CI_DISABLE_CHROMIUM_SANDBOX=opt_in)
    subprocess.run([str(browser), *arguments], env=env, check=True)
    received = Path(env["BROWSER_ARGUMENTS"]).read_text().splitlines()
    assert "--blink-settings=availableHoverTypes=2,primaryHoverType=2,availablePointerTypes=4,primaryPointerType=4" in received
    assert ("--no-sandbox" in received) == disabled
    assert ("--disable-setuid-sandbox" in received) == disabled
    assert received[-2:] == arguments


def test_setup_check_reports_missing_opa_without_downloading(setup_environment):
    script, env = setup_environment
    completed = run_setup(script, env, "--check")
    assert completed.returncode != 0
    assert "OPA is unavailable" in completed.stderr
    assert not Path(env["DOWNLOAD_LOG"]).exists()


def test_setup_rejects_a_download_with_the_wrong_digest(setup_environment):
    script, env = setup_environment
    Path(env["OPA_PAYLOAD"]).write_text("corrupted download")
    completed = run_setup(script, env)
    assert completed.returncode != 0
    assert "SHA-256 digest did not match" in completed.stderr
    runtime_bin = Path(env["CODEX_CLOUD_RUNTIME_DIR"]) / "bin"
    assert list(runtime_bin.iterdir()) == []


@pytest.mark.parametrize(
    "version,rego,reason", [("0.68.0", "v0", "OPA 1.8"), ("1.8.0", "v0", "Rego v1")]
)
def test_setup_rejects_an_incompatible_opa_override(
    setup_environment, version, rego, reason
):
    script, env = setup_environment
    override = executable(
        script.parent / "opa-override",
        f"printf 'Version: {version}\\nRego Version: {rego}\\n'\n",
    )
    env["OPA"] = str(override)
    completed = run_setup(script, env, "--check")
    assert completed.returncode != 0
    assert reason in completed.stderr


def test_product_validator_is_importable_outside_the_repository_and_pytest(tmp_path):
    script = """
from pathlib import Path
import sys
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.contract_validation.repository.semantic_area import validate_semantic_area
from continuous_assurance.contract_validation.repository.policy_bindings import validate_policy_bindings
from continuous_assurance.semantic_areas.value_sets import project_value_sets
from continuous_assurance.contract_validation.corpus.facet_files import validate_facet_files
assert validate_payload(Path(sys.argv[1]), "corpus-common", "area:example", definition="semanticAreaId") == []
"""
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            script,
            str(REPOSITORY),
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("inherited", [{}, {
    "PYTEST_ARGS": "-k checkpoint_plan", "PYTEST_WORKERS": "auto",
    "TEST_SHARD": "3/6", "TEST_LANE": "parallel", "BASE": "missing-ref",
    "MAKEFLAGS": "-- TEST_SHARD=3/6 TEST_LANE=parallel PYTEST_WORKERS=auto PYTEST_ARGS=-x",
}])
def test_checkpoint_plan_is_available_without_executing_suites(monkeypatch, inherited):
    for name, value in inherited.items():
        monkeypatch.setenv(name, value)
    result = subprocess.run([
        "make", "validate-pre-commit", "PLAN=1", f"PYTHON={shlex.quote(sys.executable)}",
        "PYTEST_ARGS=", "PYTEST_WORKERS=4", "TEST_SHARD=", "TEST_LANE=", "BASE=",
    ], cwd=REPOSITORY, text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '"stage": "pre-commit"' in result.stdout
    assert "Validation evidence:" not in result.stdout


def test_service_validation_selects_runtime_and_stdio_components(monkeypatch):
    for name in ("MAKEFLAGS", "MFLAGS"):
        monkeypatch.delenv(name, raising=False)
    output = subprocess.check_output(["make", "--dry-run", "validate-corpus-mcp"], cwd=REPOSITORY, text=True)
    assert "--component corpus-mcp --component runtime" in output


@pytest.mark.parametrize("fault", ["missing", "malformed", "unsupported"])
def test_setup_distinguishes_manifest_damage_from_unsupported_platform(setup_environment, fault):
    script, env = setup_environment
    manifest = script.parents[1] / "distribution/opa/release.json"
    if fault == "missing":
        manifest.unlink()
    elif fault == "malformed":
        manifest.write_text("{")
    else:
        release = json.loads(manifest.read_text())
        release["targets"].pop("Linux-x86_64")
        manifest.write_text(json.dumps(release))
    completed = run_setup(script, env)
    assert completed.returncode != 0
    if fault == "unsupported":
        assert "unsupported OPA platform" in completed.stderr
        assert "Cannot read OPA release manifest" not in completed.stderr
    else:
        assert "Cannot read OPA release manifest" in completed.stderr
        assert "unsupported OPA platform" not in completed.stderr
    assert not Path(env["DOWNLOAD_LOG"]).exists()
