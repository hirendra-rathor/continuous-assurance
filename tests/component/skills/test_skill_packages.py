"""Component checks for self-contained skill packages, metadata, and references.

Real packages establish reference completeness and check the shared text and the
SVG source used for each public PNG example. Temporary copies exercise
rejections without modifying installed skills or executing their workflows.
Subprocesses qualify checkout commands with selected and foreign resource roots.
"""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from continuous_assurance._tools.skill_packages import (
    OWNER, SKILLS, SOURCE_ROOT, SkillPackageError, main, validate_markdown_references, validate_package,
)


def test_standalone_skills_ship_the_same_guides_and_own_their_installations():
    proposal = SOURCE_ROOT / 'design-proposal'
    explore = SOURCE_ROOT / 'explore-design'
    for package in (proposal, explore):
        assert (package / OWNER).read_text(encoding='utf-8') == f'{package.name}:v1\n'
    for filename in ('software-system-language.md', 'using-source-evidence.md', 'diagrams.md'):
        assert (proposal / 'references' / filename).read_bytes() == (explore / 'references' / filename).read_bytes()


@pytest.mark.parametrize('name', ('design-proposal', 'explore-design'))
def test_plugin_sources_match_for_shared_design_guidance_and_examples(name):
    plugins = Path(__file__).resolve().parents[3] / 'plugins'
    public = plugins / 'continuous-assurance/skills' / name
    mcp = plugins / 'continuous-assurance-mcp/skills' / name
    shared = ['references/software-system-language.md', 'references/diagrams.md']
    if name == 'design-proposal':
        shared.append('references/proposal-decisions-and-checks.md')
    for relative in shared:
        assert (public / relative).read_bytes() == (mcp / relative).read_bytes(), relative

    example = 'references/diagram-examples.md'
    expected_text = (mcp / example).read_text(encoding='utf-8')
    for stem in ('expanded-summary', 'collaboration'):
        asset = f'assets/{stem}'
        svg = (mcp / f'{asset}.svg').read_bytes()
        png = (public / f'{asset}.png').read_bytes()
        source_hash = hashlib.sha256(svg).hexdigest().encode('ascii')
        assert b'tEXtSource-SHA256\0' + source_hash in png, f'Render {name}/{asset}.png from its current SVG'
        link = f'](../{asset}.svg)'
        assert link in expected_text
        expected_text = expected_text.replace(link, f'](../{asset}.png)')
    assert (public / example).read_text(encoding='utf-8') == expected_text


def test_heading_links_resolve_markdown_names_and_detect_removed_targets(tmp_path):
    guide = tmp_path / 'guide.md'
    guide.write_text('# Guide\n\n## Read `State` & Values!\n\n## Read `State` & Values!\n')
    entry = tmp_path / 'entry.md'
    entry.write_text('# Start\n\n[Local](#start) [Guide](guide.md#read-state--values-1)\n')
    validate_markdown_references(entry, tmp_path)
    guide.write_text('# Guide\n\n## Renamed\n')
    with pytest.raises(SkillPackageError, match='skill.anchor:'):
        validate_markdown_references(entry, tmp_path)
    entry.write_text('[Missing local heading](#absent)\n')
    with pytest.raises(SkillPackageError, match='skill.anchor:'):
        validate_markdown_references(entry, tmp_path)


def test_checkout_commands_require_the_matching_runtime(tmp_path):
    repository = tmp_path / 'repository'
    source = repository / 'plugins/continuous-assurance-mcp/skills'
    name = 'explore-design'
    shutil.copytree(SOURCE_ROOT / name, source / name)
    (repository / 'contracts').mkdir()
    commands = repository / 'tools'
    commands.mkdir()
    (commands / '__init__.py').touch()
    shutil.copyfile(Path(__file__).resolve().parents[3] / 'tools/skill_packages.py', commands / 'skill_packages.py')
    foreign = tmp_path / 'foreign-resources'
    shutil.copytree(source, foreign / 'plugins/continuous-assurance-mcp/skills')
    (foreign / 'contracts').mkdir()
    packages = tmp_path / 'imports'
    resources = packages / 'continuous_assurance_resources'
    resources.mkdir(parents=True)
    initializer = resources / '__init__.py'
    initializer.write_text(f'__path__ = [{str(foreign)!r}]\n')
    environment = {**os.environ, 'PYTHONPATH': str(packages), 'PYTHONDONTWRITEBYTECODE': '1'}

    def command(*arguments):
        return subprocess.run([sys.executable, '-m', 'tools.skill_packages', *arguments],
                              cwd=repository, env=environment, capture_output=True, text=True, timeout=30)

    result = command('validate', name)
    assert result.returncode == 2 and 'skill.source: checkout commands require' in result.stderr

    initializer.write_text(f'__path__ = [{str(repository)!r}]\n')
    result = command('validate', name)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('fault,code', [
    ('missing-entrypoint', 'metadata'), ('frontmatter', 'metadata'),
    ('name', 'metadata'), ('description', 'metadata'), ('duplicate-key', 'metadata'),
    ('interface', 'interface'), ('missing-interface', 'interface'),
    ('missing-reference', 'reference'), ('escaping-reference', 'reference'),
    ('file-link', 'package'), ('directory-link', 'package'), ('wrong-owner', 'ownership'),
])
def test_invalid_package_fails_before_installation(tmp_path, fault, code):
    package = tmp_path / 'design-proposal'
    shutil.copytree(SOURCE_ROOT / 'design-proposal', package)
    entry = package / 'SKILL.md'
    if fault == 'missing-entrypoint':
        entry.unlink()
    elif fault == 'frontmatter':
        entry.write_text('# Missing metadata\n')
    elif fault == 'name':
        entry.write_text('---\nname: explore-design\ndescription: Wrong package\n---\n')
    elif fault == 'description':
        entry.write_text('---\nname: design-proposal\ndescription: []\n---\n')
    elif fault == 'duplicate-key':
        entry.write_text('---\nname: design-proposal\nname: design-proposal\ndescription: Duplicate\n---\n')
    elif fault == 'interface':
        (package / 'agents/openai.yaml').write_text('interface: []\n')
    elif fault == 'missing-interface':
        (package / 'agents/openai.yaml').unlink()
    elif fault == 'missing-reference':
        (package / 'references/proposal-decisions-and-checks.md').unlink()
    elif fault == 'escaping-reference':
        (tmp_path / 'external.md').write_text('Outside the package\n')
        entry.write_text(entry.read_text() + '\n[Outside](../external.md)\n')
    elif fault == 'wrong-owner':
        (package / OWNER).write_text('another-skill:v1\n')
    elif fault == 'file-link':
        (package / 'linked.md').symlink_to(entry)
    else:
        (package / 'linked-directory').symlink_to(package / 'references', target_is_directory=True)
    with pytest.raises(SkillPackageError, match=f'skill.{code}:'):
        validate_package(package, 'design-proposal')


def test_reference_links_are_parsed_as_markdown(tmp_path):
    package = tmp_path / 'trace-modeling'
    shutil.copytree(SOURCE_ROOT / 'trace-modeling', package)
    (package / 'detail with spaces.md').write_text('# Details\n')
    entry = package / 'SKILL.md'
    entry.write_text(entry.read_text() + '\n[Details][detail]\n\n[detail]: detail%20with%20spaces.md\n'
                     '\n```markdown\n[Illustrative](missing.md)\n```\n')
    validate_package(package, 'trace-modeling')
    (package / 'detail with spaces.md').unlink()
    with pytest.raises(SkillPackageError, match='skill.reference:'):
        validate_package(package, 'trace-modeling')


def test_trace_ui_metadata_is_validated(tmp_path):
    package = tmp_path / 'trace-modeling'
    shutil.copytree(SOURCE_ROOT / 'trace-modeling', package)
    metadata = package / 'agents/openai.yaml'
    metadata.parent.mkdir(exist_ok=True)
    metadata.write_text('interface:\n  display_name: Trace\n  short_description: Inspect Python execution\n')
    validate_package(package, 'trace-modeling')
    metadata.write_text('interface:\n  display_name: Trace\n  short_description: []\n')
    with pytest.raises(SkillPackageError, match='skill.interface:'):
        validate_package(package, 'trace-modeling')


def test_invalid_root_and_unknown_skill_are_rejected(tmp_path):
    with pytest.raises(SkillPackageError, match='skill.package:'):
        validate_package(tmp_path / 'missing', 'trace-modeling')
    with pytest.raises(SkillPackageError, match='skill.name:'):
        validate_package(tmp_path, 'unknown')


def test_validation_cli_reports_actionable_failure(tmp_path, capsys):
    assert main(['validate', 'design-proposal', '--source-root', str(tmp_path)]) == 2
    assert 'skill.package:' in capsys.readouterr().err


@pytest.mark.parametrize('name', SKILLS)
def test_every_public_skill_is_a_complete_package(name):
    validate_package(SOURCE_ROOT / name, name)
