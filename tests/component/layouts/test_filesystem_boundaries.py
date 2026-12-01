"""Package tests for layout filesystem rejection and result ownership boundaries.

Temporary real files and symlinks exercise discovery, member reading, and capture
capacity diagnostics. Windows path serialization is simulated; these cases do
not claim native Windows execution.
"""

from copy import deepcopy
from pathlib import Path, PureWindowsPath

import pytest

from continuous_assurance.source_layouts import inspect_tree, load_layout, read_members


@pytest.fixture
def corpus(repository):
    return load_layout(repository, repository / 'contracts/continuous-assurance/corpus-layout-release-resources.yaml')


@pytest.fixture
def base(repository, tmp_path):
    facet = tmp_path / 'model/architecture/service/queue.md'
    facet.parent.mkdir(parents=True)
    facet.write_text('# Queue\n\n## Purpose\n\n### Summary\nAccept work.\n\n### Evidence\nNone.')
    examples = repository / 'contracts/continuous-assurance/examples/model-workspace'
    (tmp_path / 'model/corpus-context.yaml').write_bytes((examples / 'context.yaml').read_bytes())
    (tmp_path / 'model/source.yaml').write_bytes((examples / 'source.yaml').read_bytes())
    return tmp_path


def codes(result):
    return [fault['code'] for fault in result['diagnostics']]


@pytest.mark.parametrize('hazard', ['wrong-context-kind', 'wrong-facet-kind', 'broken-link', 'symlink-cycle', 'directory-cycle'])
def test_matched_invalid_entries_have_one_primary_diagnostic(corpus, base, hazard):
    path = base / 'model/architecture/service/queue.md'
    if hazard == 'wrong-context-kind':
        path = base / 'model/corpus-context.yaml'
    if hazard == 'directory-cycle':
        path = base / 'model/architecture/repeated'
        path.symlink_to(path.parent)
    else:
        path.unlink()
        if hazard.startswith('wrong'):
            path.mkdir()
        elif hazard == 'broken-link':
            path.symlink_to(path.parent / 'absent.md')
        else:
            path.symlink_to(path)
    result = inspect_tree(corpus, base)
    assert codes(result) == ['layout.kind-invalid' if hazard.startswith('wrong') else 'layout.path-invalid']
    assert not any(entry['path'] == path.relative_to(base).as_posix() for entry in result['entries'])


def test_ambiguous_classification_does_not_suppress_independent_missing_members(corpus, base):
    rules = next(child for child in corpus['tree']['children'] if child['role'] == 'perspective')['children'][0]['children']
    rules.append(deepcopy(rules[0]))
    (base / 'model/corpus-context.yaml').unlink()
    result = inspect_tree(corpus, base)
    assert codes(result) == ['layout.ambiguous-entry', 'layout.count-invalid']
    assert 'corpus-context' in result['diagnostics'][1]['detail']


@pytest.mark.parametrize('directory', ['model', 'model/architecture', 'model/architecture/service'])
def test_declared_metadata_exemptions_apply_at_every_depth(repository, corpus, base, directory):
    for name in ['.DS_Store', '._queue.md', '.#queue.md']:
        (base / directory / name).write_text('metadata')
    (base / directory / '.git').mkdir()
    (base / directory / '.git/unclassified').write_text('not traversed')
    assert codes(inspect_tree(corpus, base)) == []
    changed = deepcopy(corpus)
    changed['version'] = '0.2.0'
    changed['tree'].pop('ignore_basenames')
    load_layout(repository, changed)
    result = inspect_tree(changed, base)
    assert codes(result) == ['layout.unexpected-entry'] * 4


def test_metadata_exemptions_do_not_hide_required_members(corpus, base):
    facet = base / 'model/architecture/service/queue.md'
    facet.rename(facet.with_name('._queue.md'))
    assert codes(inspect_tree(corpus, base)) == ['layout.count-invalid']


def test_inventory_and_record_outputs_have_independent_bindings(repository, corpus, base):
    area = load_layout(repository, repository / 'contracts/continuous-assurance/semantic-area-layout-labels.yaml')
    inventory = inspect_tree(corpus, base)
    facet = next(entry for entry in inventory['entries'] if entry['role'] == 'facet')
    facet['content']['grammar'] = 'changed-by-consumer'
    assert next(child for child in corpus['tree']['children'] if child['role'] == 'perspective')['children'][0]['children'][0]['content']['grammar'] == '@facet-profile'
    fresh = inspect_tree(corpus, base)
    result = read_members(repository, corpus, base, fresh, facet_grammar=area['markdown']['facet'])
    assert codes(result) == []
    assert len(result['records']) == 3
    result['records'][0]['captures']['subject'] = 'changed-by-consumer'
    assert [r['captures']['subject'] for r in result['records'][1:]] == ['queue', 'queue']
    assert next(e for e in fresh['entries'] if e['role'] == 'facet')['captures']['subject'] == 'queue'


def test_inventory_paths_and_diagnostic_paths_use_posix_separators(repository, corpus, base, monkeypatch):
    area = load_layout(repository, repository / 'contracts/continuous-assurance/semantic-area-layout-labels.yaml')
    extra = base / 'model/architecture/service/queue.txt'
    extra.write_text('Unsupported')
    original = Path.relative_to
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'relative_to', lambda self, *args, **kwargs: PureWindowsPath(*original(self, *args, **kwargs).parts))
        inventory = inspect_tree(corpus, base)
    assert inventory['diagnostics'][0]['path'] == 'model/architecture/service/queue.txt'
    assert all('\\' not in entry['path'] for entry in inventory['entries'])
    result = read_members(repository, corpus, base, inventory, facet_grammar=area['markdown']['facet'])
    assert codes(result) == ['layout.unexpected-entry']
    assert [r['entity'] for r in result['records']] == ['facet', 'aspect', 'field']



def test_inventory_capacity_failure_keeps_its_code_at_the_corpus_boundary(tmp_path):
    from continuous_assurance.repository_files import LocalFiles, CaptureBudget, CaptureLimits
    from continuous_assurance.source_layouts.tree import inspect_source_tree
    from continuous_assurance.source_layouts.results import located_diagnostics

    for name in ('one', 'two', 'three'):
        (tmp_path / name).touch()
    reader = LocalFiles('repo:corpus', tmp_path, budget=CaptureBudget(CaptureLimits(members=2)))
    layout = {'tree': {'symlinks': 'reject', 'children': [], 'unmatched': 'reject'}, 'path_variables': {}}
    result = inspect_source_tree(layout, reader, '.')
    assert [d['code'] for d in result['diagnostics']] == ['layout.input-limit-exceeded']
    faults = located_diagnostics(result, 'repo:corpus', 'corpus.input-selection-invalid', fallback_path='corpus-context.yaml')
    assert [d['code'] for d in faults] == ['corpus.input-limit-exceeded']
    assert faults[0]['location']['path'] == 'corpus-context.yaml'


@pytest.mark.parametrize('format,suffix', [('yaml', 'yaml'), ('markdown', 'md')])
def test_standalone_members_retain_capacity_diagnostics(tmp_path, repository, format, suffix):
    from continuous_assurance.repository_files import DEFAULT_CAPTURE_LIMITS
    from continuous_assurance.source_layouts.files import read_members

    name = 'large.' + suffix
    with (tmp_path / name).open('wb') as stream:
        stream.truncate(DEFAULT_CAPTURE_LIMITS.file_bytes + 1)
    layout = {'tree': {'path': '.', 'symlinks': 'reject'},
              'markdown': {'basic': {'unmatched_headings': 'reject', 'rules': []}}}
    inventory = {'entries': [{'path': name, 'content': {'format': format, 'grammar': 'basic'}, 'captures': {}}],
                 'diagnostics': []}
    result = read_members(repository, layout, tmp_path, inventory)
    assert [d['code'] for d in result['diagnostics']] == ['layout.input-limit-exceeded']
    assert not result['records']
