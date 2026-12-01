"""Unit checks for standalone release preparation and prerequisite recovery.

TLS and venv failures are substituted at their process/network boundaries.
Shell integration owns real interpreter selection, wheel installation and
target preservation.
"""

from pathlib import Path
import ssl
import subprocess
import sys
from urllib.error import URLError

import pytest

from continuous_assurance import managed_release as release


@pytest.mark.parametrize('wrapped', [False, True])
def test_certificate_failure_reports_interpreter_trust_recovery(tmp_path, monkeypatch, wrapped):
    error = ssl.SSLCertVerificationError('fixture certificate verification failure')
    if wrapped:
        error = URLError(error)

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(release, 'urlopen', fail)
    with pytest.raises(release.PreparationError, match='SSL_CERT_FILE') as caught:
        release.prepare(sys.executable, tmp_path, None, index=release.PYPI_INDEX, env={})
    assert 'Install Certificates.command' in str(caught.value)
    assert release.RECOVERY not in str(caught.value)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('wrapped', [False, True])
def test_bootstrap_certificate_failure_has_the_same_recovery(tmp_path, monkeypatch, wrapped):
    from urllib import request
    script = (Path(__file__).resolve().parents[3] / 'install.sh').read_text().split('install_release() {', 1)[1]
    script = script.split(' -I -c ', 1)[1].split("'", 2)[1]
    error = ssl.SSLCertVerificationError('fixture certificate verification failure')

    def fail(*args, **kwargs):
        raise URLError(error) if wrapped else error

    monkeypatch.setattr(request, 'urlopen', fail)
    target = tmp_path / 'runtime/bin/python'
    monkeypatch.setattr(sys, 'argv', ['-c', 'https://example.invalid/helper', '0' * 64, str(target), '', 'false'])
    with pytest.raises(SystemExit, match='SSL_CERT_FILE'):
        exec(compile(script, 'install-release-fixture', 'exec'), {})
    assert not target.parent.parent.exists()


@pytest.mark.parametrize('stage', ['probe', 'destination'])
def test_missing_venv_support_preserves_stdout_and_recovery(tmp_path, monkeypatch, stage):
    destination = tmp_path / 'new runtime'
    python = release.environment_python(destination)
    staging = tmp_path / 'private'
    staging.mkdir()
    real = release.subprocess.run
    attempts = []

    def run(command, **kwargs):
        if command[1:4] == ['-I', '-m', 'venv']:
            attempts.append(Path(command[-1]))
            Path(command[-1]).mkdir()
            return subprocess.CompletedProcess(command, 1, 'Install python3.11-venv with apt.\n', '')
        if 'pip' in command and '--version' in command:
            return subprocess.CompletedProcess(command, 1, b'', b'')
        return real(command, **kwargs)

    monkeypatch.setattr(release.subprocess, 'run', run)
    if stage == 'destination':
        monkeypatch.setattr(release, 'prepare', lambda *args, **kwargs: '1.0')
    else:
        monkeypatch.setattr(release, 'read_record', lambda name: {'version': '1.0'})
    with pytest.raises(release.PreparationError) as caught:
        release.bootstrap(python, staging, None)
    message = str(caught.value)
    assert 'python3-venv' in message and 'Install python3.11-venv with apt.' in message
    assert 'Remove that failed new environment' in message
    assert len(attempts) == 1 and str(attempts[0]) in message
    assert release.RECOVERY not in message
    assert destination.exists() == (stage == 'destination')
