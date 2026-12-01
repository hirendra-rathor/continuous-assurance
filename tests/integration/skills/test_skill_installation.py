"""Integration checks for skill installation through Make and filesystem replacement.

The real packages install into temporary user roots and replace owned copies.
Bundle failures exercise mixed upgrades and continued
recovery after filesystem errors or interrupts. No case
changes the user's installed skills or executes an assistant workflow.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from continuous_assurance._tools.skill_packages import (
    OWNER, SKILLS, SOURCE_ROOT,
    SkillPackageError, install_skill, install_skills, main, validate_package,
)


ROOT = Path(__file__).resolve().parents[3]


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_rename_upgrade_restores_owned_names_on_interrupted_retirement(tmp_path, monkeypatch):
    root = tmp_path / 'skills'
    old = root / 'proposal'
    old.mkdir(parents=True)
    (old / 'SKILL.md').write_text('---\nname: proposal\ndescription: Previously installed skill\n---\n')
    (old / OWNER).write_text('proposal:v1\n')
    before = snapshot(root)
    rename = Path.rename

    def interrupt_after_backup(path, target):
        result = rename(path, target)
        if path == old:
            raise KeyboardInterrupt
        return result

    with monkeypatch.context() as patch:
        patch.setattr(Path, 'rename', interrupt_after_backup)
        with pytest.raises(KeyboardInterrupt):
            install_skill('design-proposal', str(root))
    assert snapshot(root) == before
    installed = install_skill('design-proposal', str(root))
    assert installed.name == 'design-proposal'
    assert not old.exists()


@pytest.mark.parametrize('name', [name for name in SKILLS if name != 'design-graph'])
def test_make_install_replaces_owned_packages_and_preserves_neighbors(tmp_path, name):
    # Include shell metacharacters to exercise Make's literal environment transport.
    install_root = tmp_path / "Codex's $(touch BAD) `touch BAD`/skills"
    destination = install_root / name
    shutil.copytree(SOURCE_ROOT / name, destination)
    (destination / OWNER).write_text(f'{name}:v1\n')
    (destination / 'stale.txt').write_text('Remove only this package stale file\n')
    other = install_root / 'other'
    other.mkdir()
    (other / 'SKILL.md').write_text('Preserve another skill\n')
    external = tmp_path / 'external'
    external.write_text('Preserve linked data\n')
    (other / 'link').symlink_to(external)
    before = snapshot(other)
    for _ in range(2):
        result = subprocess.run(
            ['make', f'skill-install-{name}', f'PYTHON={sys.executable}',
             f'CODEX_SKILLS_INSTALL_ROOT={install_root}'],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert snapshot(destination) == {OWNER: f'{name}:v1\n'.encode(), **snapshot(SOURCE_ROOT / name)}
        validate_package(destination, name)
        assert snapshot(other) == before
        assert (other / 'link').is_symlink()
        assert not list(install_root.glob(f'.{name}.install.*'))
        assert not (ROOT / 'BAD').exists()


@pytest.mark.parametrize('name', [name for name in SKILLS if name != 'design-graph'])
def test_make_install_preserves_runtime_bound_bundle(tmp_path, name):
    prepared = tmp_path / 'prepared'
    for member in SKILLS:
        package = prepared / member
        shutil.copytree(SOURCE_ROOT / member, package)
        (package / 'runtime.json').write_text(json.dumps({
            'software_release': 'test-release', 'python': sys.executable,
        }))
    codex_home = tmp_path / 'codex'
    root = codex_home / 'skills'
    install_skills(SKILLS, str(root), prepared)
    before = snapshot(root)
    environment = {**os.environ, 'CODEX_HOME': str(codex_home)}
    environment.pop('CODEX_SKILLS_INSTALL_ROOT', None)
    result = subprocess.run(
        ['make', f'skill-install-{name}', f'PYTHON={sys.executable}'],
        cwd=ROOT, env=environment, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode != 0
    assert 'skill.runtime:' in result.stderr and 'ca setup --assistant' in result.stderr
    assert snapshot(root) == before
    assert set(path.name for path in root.iterdir()) == set(SKILLS)
    # A runtime-prepared bundle can still replace the same bound installation.
    install_skills(SKILLS, str(root), prepared)
    assert snapshot(root) == before


def test_unbound_bundle_preflight_preserves_every_member(tmp_path):
    root = tmp_path / 'skills'
    names = ('design-proposal', 'explore-design')
    install_skills(names, str(root))
    (root / names[-1] / 'runtime.json').write_text('{"software_release": "0.10.0"}\n')
    (root / names[0] / 'local.txt').write_text('An earlier bundle member must remain untouched\n')
    before = snapshot(root)
    with pytest.raises(SkillPackageError, match='skill.runtime:'):
        install_skills(names, str(root))
    assert snapshot(root) == before
    assert set(path.name for path in root.iterdir()) == set(names)


def test_standalone_graph_cli_preserves_previous_bound_installation(tmp_path, capsys):
    root = tmp_path / 'skills'
    old = root / 'ca-model-system'
    old.mkdir(parents=True)
    (old / 'SKILL.md').write_text('---\nname: ca-model-system\ndescription: Previous modeler\n---\n')
    (old / OWNER).write_text('ca-model-system:v1\n')
    (old / 'runtime.json').write_text('{"software_release": "0.9.0"}\n')
    before = snapshot(root)
    assert main(['install', 'design-graph', '--install-root', str(root)]) == 2
    assert 'ca setup --assistant' in capsys.readouterr().err
    assert snapshot(root) == before
    assert set(path.name for path in root.iterdir()) == {'ca-model-system'}
    assert main(['validate', 'design-graph']) == 0


@pytest.mark.parametrize('name', ['design-proposal', 'explore-design'])
def test_installed_standalone_package_survives_source_removal(tmp_path, name):
    source = tmp_path / 'source'
    shutil.copytree(SOURCE_ROOT / name, source / name, symlinks=True)
    before = snapshot(source / name)
    installed = install_skill(name, str(tmp_path / 'skills'), source)
    shutil.rmtree(source)
    validate_package(installed, name)
    assert snapshot(installed) == before
    assert not any(p.is_symlink() for p in installed.rglob('*'))


@pytest.mark.parametrize('missing', [
    'SKILL.md', 'agents/openai.yaml', 'references/perspectives.md', 'references/diagrams.md',
    'references/software-system-language.md', 'references/using-source-evidence.md',
])
def test_incomplete_source_preserves_installed_package(tmp_path, missing):
    source = tmp_path / 'source'
    shutil.copytree(SOURCE_ROOT / 'design-proposal', source / 'design-proposal')
    root = tmp_path / 'skills'
    install_skill('design-proposal', str(root), source)
    before = snapshot(root)
    (source / 'design-proposal' / missing).unlink()
    with pytest.raises(SkillPackageError):
        install_skill('design-proposal', str(root), source)
    assert snapshot(root) == before


def test_linked_reference_preserves_existing_installation(tmp_path):
    name = 'explore-design'
    source = tmp_path / 'source'
    shutil.copytree(SOURCE_ROOT / name, source / name)
    root = tmp_path / 'skills'
    install_skill(name, str(root), source)
    before = snapshot(root)
    guide = source / name / 'references/software-system-language.md'
    guide.unlink()
    guide.symlink_to('using-source-evidence.md')
    with pytest.raises(SkillPackageError, match='skill.package:'):
        install_skill(name, str(root), source)
    assert snapshot(root) == before


@pytest.mark.parametrize('fault,code', [
    ('relative', 'destination'), ('wrong-leaf', 'destination'), ('dot', 'destination'),
    ('parent', 'destination'), ('root-link', 'destination'), ('destination-link', 'destination'),
    ('source-overlap', 'destination'), ('unowned', 'ownership'),
    ('wrong-owner', 'ownership'), ('marker-link', 'ownership'), ('entry-link', 'ownership'),
])
def test_unsafe_destination_preserves_existing_files(tmp_path, fault, code):
    source = tmp_path / 'source'
    shutil.copytree(SOURCE_ROOT / 'trace-modeling', source / 'trace-modeling')
    root = tmp_path / 'skills'
    destination = root / 'trace-modeling'
    shutil.copytree(source / 'trace-modeling', destination)
    (destination / OWNER).write_text('trace-modeling:v1\n')
    selected = str(root)
    if fault == 'relative': selected = 'relative/skills'
    elif fault == 'wrong-leaf': selected = str(tmp_path)
    elif fault == 'dot': selected = str(tmp_path) + '/./skills'
    elif fault == 'parent': selected = str(tmp_path) + '/child/../skills'
    elif fault == 'root-link':
        link = tmp_path / 'linked/skills'
        link.parent.mkdir()
        link.symlink_to(root, target_is_directory=True)
        selected = str(link)
    elif fault == 'destination-link':
        destination.rename(tmp_path / 'installed')
        destination.symlink_to(tmp_path / 'installed', target_is_directory=True)
    elif fault == 'source-overlap':
        source.rename(tmp_path / 'source-skills')
        source = tmp_path / 'source-skills'
        nested = source / 'trace-modeling/skills'
        selected = str(nested)
    elif fault == 'unowned': (destination / OWNER).unlink()
    elif fault == 'wrong-owner': (destination / OWNER).write_text('other:v1\n')
    elif fault == 'marker-link':
        (destination / OWNER).unlink()
        (destination / OWNER).symlink_to(tmp_path / 'missing')
    elif fault == 'entry-link':
        (destination / 'SKILL.md').unlink()
        (destination / 'SKILL.md').symlink_to(source / 'trace-modeling/SKILL.md')
    before = snapshot(tmp_path)
    with pytest.raises(SkillPackageError, match=f'skill.{code}:'):
        install_skill('trace-modeling', selected, source)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize('failure,error,message', [
    ('copy', OSError, 'copy failed'),
    ('move-interrupt', KeyboardInterrupt, 'move interrupted'),
    ('publish', OSError, 'publication failed'),
    ('restore', SkillPackageError, 'skill.recovery:'),
    ('restore-interrupt', KeyboardInterrupt, 'restoration interrupted'),
])
def test_failure_preserves_previous_installation(tmp_path, monkeypatch, failure, error, message):
    root = tmp_path / 'skills'
    destination = install_skill('explore-design', str(root))
    before = snapshot(destination)
    original_rename = Path.rename
    if failure == 'copy':
        def reject_copy(*args, **kwargs):
            raise OSError('copy failed')
        monkeypatch.setattr(shutil, 'copytree', reject_copy)
    else:
        def reject_rename(path, target):
            if failure == 'move-interrupt' and path == destination:
                original_rename(path, target)
                raise KeyboardInterrupt('move interrupted')
            if path.name == 'explore-design' and path.parent.name == 'staged':
                raise OSError('publication failed')
            if failure == 'restore' and path.parent.name == 'previous':
                raise OSError('restoration failed')
            if failure == 'restore-interrupt' and path.parent.name == 'previous':
                raise KeyboardInterrupt('restoration interrupted')
            return original_rename(path, target)
        monkeypatch.setattr(Path, 'rename', reject_rename)
    with pytest.raises(error, match=message):
        install_skill('explore-design', str(root))
    if failure in ('restore', 'restore-interrupt'):
        backup, = root.glob('.explore-design.install.*/previous/explore-design')
        assert snapshot(backup) == before
        assert not destination.exists()
    else:
        assert snapshot(destination) == before
        assert not list(root.glob('.explore-design.install.*'))


def test_bundle_replaces_all_members_and_preserves_neighbors(tmp_path):
    root = tmp_path / 'skills'
    names = ('design-proposal', 'explore-design')
    installed = install_skills(names, str(root))
    for destination in installed.values():
        (destination / 'obsolete').write_text('Old package member')
    neighbor = install_skill('trace-modeling', str(root))
    before_neighbor = snapshot(neighbor)
    assert install_skills(names, str(root)) == installed
    for name, destination in installed.items():
        validate_package(destination, name)
        assert snapshot(destination) == {OWNER: f'{name}:v1\n'.encode(), **snapshot(SOURCE_ROOT / name)}
    assert snapshot(neighbor) == before_neighbor
    assert not list(root.glob('.skills.install.*'))


@pytest.mark.parametrize('fault', ['source', 'ownership'])
def test_bundle_preflights_every_member_before_replacement(tmp_path, fault):
    source = tmp_path / 'source'
    names = ('design-proposal', 'explore-design')
    for name in names:
        shutil.copytree(SOURCE_ROOT / name, source / name)
    root = tmp_path / 'skills'
    install_skills(names, str(root), source)
    (root / 'design-proposal/keep').write_text('Must survive rejected bundle')
    if fault == 'source':
        (source / 'explore-design/SKILL.md').unlink()
    else:
        (root / 'explore-design' / OWNER).unlink()
    before = snapshot(root)
    with pytest.raises(SkillPackageError, match='skill.(metadata|ownership):'):
        install_skills(names, str(root), source)
    assert snapshot(root) == before


@pytest.mark.parametrize('existing', [(), ('design-proposal',), ('explore-design',), ('design-proposal', 'explore-design')])
@pytest.mark.parametrize('after_rename', [False, True])
def test_bundle_failure_restores_prior_state(tmp_path, monkeypatch, existing, after_rename):
    root = tmp_path / 'skills'
    names = ('design-proposal', 'explore-design')
    if existing:
        install_skills(existing, str(root))
        for name in existing:
            (root / name / 'keep').write_text('Previous installation')
    before = snapshot(root)
    original_rename = Path.rename

    def reject_second_publication(path, target):
        if path.name == 'explore-design' and path.parent.name == 'staged':
            if after_rename:
                original_rename(path, target)
            raise OSError('second publication failed')
        return original_rename(path, target)

    monkeypatch.setattr(Path, 'rename', reject_second_publication)
    with pytest.raises(OSError, match='second publication failed'):
        install_skills(names, str(root))
    assert snapshot(root) == before
    assert not list(root.glob('.skills.install.*'))


@pytest.mark.parametrize('fault,error', [
    ('restore', KeyboardInterrupt),
    ('restore-after-rename', KeyboardInterrupt),
    ('remove-new', KeyboardInterrupt),
    ('remove-new', OSError),
])
def test_bundle_recovery_continues_and_reports_remaining_actions(tmp_path, monkeypatch, fault, error):
    root = tmp_path / 'skills'
    names = ('design-proposal', 'explore-design')
    existing = names if fault.startswith('restore') else ('design-proposal',)
    install_skills(existing, str(root))
    for name in existing:
        (root / name / 'keep').write_text('Previous installation')
    before = {name: snapshot(root / name) for name in existing}
    original_rename, original_rmtree = Path.rename, shutil.rmtree

    def fail_publish_and_restore(path, target):
        if path.name == 'explore-design' and path.parent.name == 'staged':
            original_rename(path, target)
            raise OSError('second publication failed')
        if path.name == 'explore-design' and path.parent.name == 'previous':
            if fault == 'restore-after-rename':
                original_rename(path, target)
            raise error('recovery interrupted')
        return original_rename(path, target)

    def fail_removal(path, *args, **kwargs):
        if fault == 'remove-new' and path == root / 'explore-design':
            raise error('removal failed')
        return original_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'rename', fail_publish_and_restore)
    monkeypatch.setattr(shutil, 'rmtree', fail_removal)
    with pytest.raises(KeyboardInterrupt if error is KeyboardInterrupt else SkillPackageError) as caught:
        install_skills(names, str(root))

    # Failure on the last published member must not prevent restoring the first.
    assert snapshot(root / 'design-proposal') == before['design-proposal']
    transaction, = root.glob('.skills.install.*')
    diagnostic = ('\n'.join(caught.value.__notes__) if error is KeyboardInterrupt else str(caught.value))
    assert 'skill.recovery:' in diagnostic and str(transaction) in diagnostic
    assert str(root / 'explore-design') in diagnostic
    if fault == 'restore':
        backup = transaction / 'previous/explore-design'
        assert snapshot(backup) == before['explore-design']
        assert str(backup) in diagnostic
        assert not (root / 'explore-design').exists()
    elif fault == 'restore-after-rename':
        assert snapshot(root / 'explore-design') == before['explore-design']
        assert 'verify the completed restore' in diagnostic
        assert not (transaction / 'previous/explore-design').exists()
    else:
        assert (root / 'explore-design/SKILL.md').is_file()
        assert not (transaction / 'previous/explore-design').exists()
        assert 'remove the new destination' in diagnostic


@pytest.mark.parametrize('names', [(), ('trace-modeling', 'trace-modeling')])
def test_bundle_rejects_empty_or_repeated_members(tmp_path, names):
    with pytest.raises(SkillPackageError, match='skill.name:'):
        install_skills(names, str(tmp_path / 'skills'))
    assert not (tmp_path / 'skills').exists()


def test_cli_honors_codex_home_from_another_working_directory(tmp_path):
    home = tmp_path / 'home'
    home.mkdir()
    environment = dict(os.environ, HOME=str(home), USERPROFILE=str(home),
                       CODEX_HOME=str(tmp_path / 'user-config'), PYTHONPATH=str(ROOT))
    environment.pop('CODEX_SKILLS_INSTALL_ROOT', None)
    result = subprocess.run([sys.executable, '-m', 'tools.skill_packages', 'install', 'trace-modeling'],
                            cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    validate_package(tmp_path / 'user-config/skills/trace-modeling', 'trace-modeling')
    assert not (home / '.codex').exists()
