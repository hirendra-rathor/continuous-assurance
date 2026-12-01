"""Validate smoke evidence and scope at the component boundary with real schemas.

Synthetic observations establish completion rules; installed subprocess behavior
belongs to the release-qualification integration suites.
"""

from copy import deepcopy

import pytest

from tools.release_qualification.contracts import QualificationError, validate
from tools.release_qualification.package_smoke import smoke_checks
from tools.release_qualification.plan import make_plan, installation_coverage
from tests.component.release_qualification.test_plan import installed_result, request


pytestmark = pytest.mark.contract


def passed_result(target='Linux-x86_64', environment='native'):
    plan = make_plan(request())
    case = next(case for case in plan['cases'] if (case['target'], case['environment']) == (target, environment))
    result = installed_result(plan, case)
    checks = smoke_checks(None, case=case).checks
    for check in checks:
        check.update(outcome='passed', observed={}, commands=[0])
        del check['diagnostic']
    result.update(scope='runtime-smoke', outcome='passed', release_qualified=False, checks=checks)
    return plan, result


@pytest.mark.parametrize('target,environment,count', [
    ('Linux-x86_64', 'native', 20), ('Linux-aarch64', 'native', 15),
    ('Linux-x86_64', 'glibc', 15), ('Linux-x86_64', 'musl', 15),
    ('Darwin-arm64', 'native', 15), ('Darwin-x86_64', 'macos', 15),
    ('Windows-x86_64', 'native', 20),
])
def test_all_required_checks_can_pass_but_never_qualify_the_release(target, environment, count):
    plan, result = passed_result(target, environment)
    assert len(result['checks']) == count
    dependency_check = next(check for check in result['checks'] if check['id'] == 'dependencies')
    assert ('win32api' in dependency_check['expected']) == (target == 'Windows-x86_64')
    validate('result', result)
    with pytest.raises(QualificationError, match='result-scope'):
        installation_coverage(plan, [result])
    result['release_qualified'] = True
    with pytest.raises(QualificationError, match='invalid-result'):
        validate('result', result)


@pytest.mark.parametrize('target,environment', [('Linux-x86_64', 'native'), ('Windows-x86_64', 'native'),
                                                ('Linux-x86_64', 'glibc'), ('Darwin-arm64', 'native')])
def test_host_assignment_requires_exactly_its_assistant_checks(target, environment):
    _, result = passed_result(target, environment)
    if environment == 'native' and target in {'Windows-x86_64', 'Linux-x86_64'}:
        result['checks'] = result['checks'][:15]
    else:
        _, reference = passed_result()
        result['checks'].extend(reference['checks'][15:])
    with pytest.raises(QualificationError, match='invalid-result'):
        validate('result', result)


@pytest.mark.parametrize('fault', ['omitted', 'duplicate', 'blocked', 'failed', 'no-observation',
                                   'missing-artifact', 'missing-installed', 'wrong-stage', 'wrong-scope',
                                   'negative-command', 'extra-check'])
def test_incomplete_or_inconsistent_smoke_evidence_cannot_claim_passed(fault):
    _, result = passed_result()
    if fault == 'omitted': result['checks'].pop()
    elif fault == 'duplicate': result['checks'][-1] = deepcopy(result['checks'][0])
    elif fault in ('blocked', 'failed'):
        result['checks'][0].update(outcome=fault, diagnostic={'code': 'release-qualification.fixture', 'message': 'fixture'})
    elif fault == 'no-observation': del result['checks'][0]['observed']
    elif fault == 'missing-artifact': del result['artifact']
    elif fault == 'missing-installed': del result['installed']
    elif fault == 'wrong-stage': result['stage'] = 'smoke'
    elif fault == 'wrong-scope': result['scope'] = 'installation'
    elif fault == 'negative-command': result['checks'][0]['commands'] = [-1]
    else: result['checks'].append(deepcopy(result['checks'][0]))
    with pytest.raises(QualificationError, match='invalid-result'):
        validate('result', result)


def test_fatal_installation_records_every_blocked_check_and_a_run_diagnostic():
    plan, result = passed_result()
    result.update(outcome='failed', stage='download', checks=smoke_checks(None, case=plan["cases"][0]).checks,
                  diagnostic={'code': 'release-qualification.command-failed', 'message': 'No wheel.'})
    del result['artifact'], result['installed']
    validate('result', result)
    del result['checks'][0]['diagnostic']
    with pytest.raises(QualificationError, match='invalid-result'):
        validate('result', result)
