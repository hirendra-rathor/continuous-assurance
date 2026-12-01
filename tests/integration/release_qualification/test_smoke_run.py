"""Exercise smoke orchestration through local indexes, real pip and subprocesses.

Fixture wheels substitute the application and evaluator. These cases verify the
CLI, lifecycle and durable evidence. Assistant check substitutes exercise orchestration;
real setup and MCP exchanges reuse the shared packaging wheel build.
"""

import json
from pathlib import Path
import sys

import pytest

from tools.release_qualification.__main__ import main
from tools.release_qualification.contracts import validate, QualificationError
from tools.release_qualification.package_smoke import smoke_checks
from tests.integration.release_qualification.index_support import publish
from tests.integration.release_qualification.smoke_support import smoke_wheel
from tests.integration.release_qualification.test_binary_smoke import binary_files
from tests.integration.release_qualification import test_installation

# Reuse the installed-candidate indexes without duplicating their acquisition setup.
candidate = test_installation.candidate


@pytest.fixture
def assistant_stubs(monkeypatch):
    from tools.release_qualification import skills_smoke, mcp_smoke

    def install(fault):
        def observe(checker, name):
            checker.sandbox.run("fixture-" + name, [checker.sandbox.python, "-I", "-c", "print('assistant substitute')"])
            checker.observe(name, {"substitute": True})
            if name.endswith("-" + str(fault)):
                raise QualificationError("fixture-" + fault, "Injected assistant failure.")
            return {"substitute": True}

        def skills(checker, request, hosts, *, configure=True, retained_options=None):
            registrations = {}
            for host in hosts:
                for suffix in ("setup", "skills", "registration", "doctor"):
                    result = checker.check(host + "-" + suffix, lambda host=host, suffix=suffix: observe(checker, host + "-" + suffix))
                    if suffix == "registration" and result is not None:
                        registrations[host] = result
            return registrations

        def mcp(checker, host, registration, request):
            if registration is not None:
                checker.check(host + "-mcp", lambda: observe(checker, host + "-mcp"))

        monkeypatch.setattr(skills_smoke, "skill_checks", skills)
        monkeypatch.setattr(mcp_smoke, "mcp_check", mcp)
    return install


@pytest.mark.parametrize('fault', [None, 'binary', 'download', 'doctor', 'registration'])
def test_smoke_cli_retains_case_identity_and_finalizes_only_after_checks(tmp_path, candidate, capsys, fault, assistant_stubs):
    assistant_stubs(fault)
    plan, case, selected, _ = candidate
    if fault == 'download':
        selected.unlink()
    else:
        files = binary_files(behavior='value' if fault == 'binary' else 'valid')
        smoke_wheel(selected.parent, platform='.'.join(case['wheel_platforms']), extra=files)
        publish(selected.parent, selected)
    plan_path = tmp_path / 'plan.json'
    plan_path.write_text(json.dumps(plan))
    status = main(['smoke', '--plan', str(plan_path), '--case', case['id'],
                   '--python', sys.executable, '--output', str(tmp_path / 'runs')])
    result = json.loads(capsys.readouterr().out)
    assert status == (0 if fault is None else 1)
    persisted = json.loads(Path(result.pop('result_path')).read_text())
    assert persisted == result
    validate('result', result)
    assert result['scope'] == 'runtime-smoke' and result['release_qualified'] is False
    assert result['plan_id'] == plan['plan_id'] and result['case'] == case
    assert Path(result['workspace']).exists() == (fault is not None)
    assert len(result['checks']) == len(smoke_checks(None, case=case).checks)
    if fault == 'download':
        assert result['stage'] == 'download'
        assert all(item['outcome'] == 'blocked' for item in result['checks'])
    elif fault == 'binary':
        assert result['stage'] == 'smoke'
        assert result['diagnostic']['code'] == 'release-qualification.smoke-failed'
        assert result['checks'][9]['diagnostic']['code'] == 'release-qualification.smoke-opa-result'
        assert all(item['outcome'] == 'passed' for item in result['checks'][:9] + result['checks'][10:])
    elif fault in ('doctor', 'registration'):
        by_id = {item['id']: item for item in result['checks']}
        assert by_id['codex-' + fault]['outcome'] == 'failed'
        assert by_id['codex-mcp']['outcome'] == ('blocked' if fault == 'registration' else 'passed')
        assert by_id['resources']['outcome'] == 'passed'
    else:
        assert result['stage'] == 'complete' and result['outcome'] == 'passed'
        assert all(item['outcome'] == 'passed' for item in result['checks'])
    if fault != 'download':
        run = Path(result['workspace']).parent
        assert json.loads((run / 'smoke-checks.json').read_text()) == result['checks']
        commands = json.loads((run / 'commands.json').read_text())
        for item in result['checks']:
            for index in item['commands']:
                assert (run / commands[index]['stdout']).is_file()
                assert commands[index]['returncode'] == 0


@pytest.mark.parametrize("check_index,stage_name,last_argument", [
    (1, "smoke-dependencies", "check"),
    (6, "smoke-ca-version", "version"),
])
def test_interruption_keeps_completed_checks_and_blocks_remaining_work(
    tmp_path, candidate, monkeypatch, check_index, stage_name, last_argument
):
    from tools.release_qualification.install import install_case
    from tools.release_qualification.sandbox import Sandbox

    plan, case, selected, _ = candidate
    smoke_wheel(selected.parent, platform='.'.join(case['wheel_platforms']), extra=binary_files())
    publish(selected.parent, selected)
    original = Sandbox.run

    def interrupted(self, stage, arguments, **options):
        if stage == stage_name and str(arguments[-1]) == last_argument:
            raise KeyboardInterrupt
        return original(self, stage, arguments, **options)

    monkeypatch.setattr(Sandbox, 'run', interrupted)
    path, result = install_case(plan, case['id'], interpreter=sys.executable,
                                output=tmp_path / 'runs', smoke=True)
    assert result['outcome'] == 'failed' and result['stage'] == 'smoke'
    assert result['diagnostic']['code'] == 'release-qualification.interrupted'
    assert all(item['outcome'] == 'passed' for item in result['checks'][:check_index])
    assert result['checks'][check_index]['diagnostic']['code'] == 'release-qualification.interrupted'
    assert all(item['outcome'] == 'blocked' for item in result['checks'][check_index + 1:])
    if check_index == 6:
        observed = result['checks'][check_index]['observed']
        assert observed['files']['files']
        assert 'release_report' not in observed
    assert Path(result['workspace']).is_dir()
    assert json.loads(path.read_text()) == result
