"""Package regression tests for source_layouts discovery and declarative decoding.

Synthetic directories and Markdown compare old/new contracts using unchanged code.
Maintained Semantic Areas qualify current declarations. YAML uses real member
schemas; Rego remains opaque. These tests do not qualify production loaders, graph
semantics, publication, policy execution, or automatic source migrations.
"""

from copy import deepcopy
from pathlib import Path

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_layouts import (
    LayoutDefinitionError, inspect_tree, load_layout, read_members, select_layout,
)
from continuous_assurance.source_layouts import read_markdown
from continuous_assurance.source_models import CapturedFile, FileSelection
from tools.yaml_loader import load_yaml


@pytest.fixture
def corpus(repository):
    return load_layout(repository, repository / 'contracts/continuous-assurance/corpus-layout-release-resources.yaml')


@pytest.fixture
def area(repository):
    return load_layout(repository, repository / 'contracts/continuous-assurance/semantic-area-layout-labels.yaml')


def write(root, path, text=''):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    return target


def fixture_corpus(root, facet_path='model/architecture/service/queue.md'):
    examples = Path(__file__).resolve().parents[3] / 'contracts/continuous-assurance/examples/model-workspace'
    write(root, 'model/corpus-context.yaml', (examples / 'context.yaml').read_text())
    write(root, 'model/source.yaml', (examples / 'source.yaml').read_text())
    write(root, facet_path, '# Queue\n\n## Responsibility\n\n### Summary\n\nAccept work.\n\n### Evidence\n\nNo evidence supplied.\n')


def codes(result):
    return {d['code'] for d in result['diagnostics']}


def next_layout(original):
    changed = deepcopy(original)
    changed['version'] = '0.2.0'
    return changed


def add_group(layout, *, optional=False):
    kind = next(child for child in layout['tree']['children'] if child['role'] == 'perspective')['children'][0]
    facet = deepcopy(kind['children'][0])
    layout['path_variables']['group'] = layout['path_variables']['subject']
    layout['roles']['facet-group'] = 'Optional organizational directory for subject files.'
    if optional:
        facet['count']['min'] = 0
    group = {'name': '{group}', 'kind': 'directory', 'role': 'facet-group',
             'count': {'min': 0 if optional else 1, 'max': None}, 'unmatched': 'reject',
             'children': [deepcopy(facet)]}
    group['children'][0]['count']['min'] = 1
    kind['children'] = [facet, group] if optional else [group]


@pytest.mark.parametrize('name', ['corpus-layout', 'semantic-area-layout'])
def test_schema_validates_the_layout_document_itself(repository, name):
    layout = load_layout(repository, repository / 'contracts/continuous-assurance' / {'corpus-layout': 'corpus-layout-release-resources.yaml', 'semantic-area-layout': 'semantic-area-layout-labels.yaml'}[name])
    assert layout['schema'].endswith('/' + name)
    assert validate_payload(repository, name, layout) == []
    changed = deepcopy(layout)
    changed['version'] = '1.2.3'
    assert validate_payload(repository, name, changed) == []  # No const duplicated into the schema.
    assert validate_payload(repository, name, {'schema': layout['schema'], 'namespace': 'queue'})


def test_actual_corpus_shape_and_self_describing_context(repository, corpus, area, tmp_path):
    fixture_corpus(tmp_path)
    write(tmp_path, 'construction/group/handoff.md', '# Outside the model root')
    result = inspect_tree(corpus, tmp_path)
    assert not result['diagnostics']
    assert {e['role'] for e in result['entries']} == {'corpus-context', 'model-source', 'perspective', 'facet-kind', 'facet'}
    facet = next(e for e in result['entries'] if e['role'] == 'facet')
    assert facet['captures'] == {'perspective': 'architecture', 'facet_kind': 'service', 'subject': 'queue'}
    assert read_members(repository, corpus, tmp_path, result, facet_grammar=area['markdown']['facet'])['diagnostics'] == []
    context = load_yaml(tmp_path / 'model/corpus-context.yaml')
    assert validate_payload(repository, 'corpus-context', context) == []
    assert context['layout_version'] == '0.9.0'


@pytest.mark.parametrize('path', ['model/architecture/README.md', 'model/architecture/perspective.yaml',
                                  'model/architecture/service/queue.yaml', 'model/documents/note.md'])
def test_current_tree_rejects_files_at_wrong_levels_and_unsupported_extensions(corpus, tmp_path, path):
    fixture_corpus(tmp_path)
    write(tmp_path, path, 'unexpected')
    expected = {'layout.unexpected-entry', 'layout.count-invalid'} if path == 'model/documents/note.md' else {'layout.unexpected-entry'}
    assert codes(inspect_tree(corpus, tmp_path)) == expected


def test_required_group_directory_changes_acceptance_and_preserves_subject_capture(repository, corpus, tmp_path):
    flat, grouped = tmp_path / 'flat', tmp_path / 'grouped'
    fixture_corpus(flat)
    fixture_corpus(grouped, 'model/architecture/service/ingress/queue.md')
    changed = next_layout(corpus)
    add_group(changed)
    load_layout(repository, changed)
    assert not inspect_tree(corpus, flat)['diagnostics']
    assert inspect_tree(changed, flat)['diagnostics']
    assert inspect_tree(corpus, grouped)['diagnostics']
    newer = inspect_tree(changed, grouped)
    assert not newer['diagnostics']
    facet = next(e for e in newer['entries'] if e['role'] == 'facet')
    assert facet['captures'] == {'perspective': 'architecture', 'facet_kind': 'service', 'group': 'ingress', 'subject': 'queue'}


def test_optional_group_adds_a_second_accepted_shape_without_code_changes(repository, corpus, tmp_path):
    fixture_corpus(tmp_path)
    write(tmp_path, 'model/architecture/service/ingress/worker.md', '# Worker')
    changed = next_layout(corpus)
    add_group(changed, optional=True)
    load_layout(repository, changed)
    assert inspect_tree(corpus, tmp_path)['diagnostics']
    result = inspect_tree(changed, tmp_path)
    assert not result['diagnostics']
    assert {e['captures']['subject'] for e in result['entries'] if e['role'] == 'facet'} == {'queue', 'worker'}


def test_root_and_extension_changes_are_consumed_as_data(repository, corpus, tmp_path):
    fixture_corpus(tmp_path)
    changed = next_layout(corpus)
    changed['tree']['path'] = 'knowledge'
    next(child for child in changed['tree']['children'] if child['role'] == 'perspective')['children'][0]['children'][0]['name'] = '{subject}.markdown'
    load_layout(repository, changed)
    assert 'layout.root-invalid' in codes(inspect_tree(changed, tmp_path))
    (tmp_path / 'model').rename(tmp_path / 'knowledge')
    old_file = tmp_path / 'knowledge/architecture/service/queue.md'
    assert 'layout.unexpected-entry' in codes(inspect_tree(changed, tmp_path))
    old_file.rename(old_file.with_suffix('.markdown'))
    assert not inspect_tree(changed, tmp_path)['diagnostics']


def test_changed_cardinality_and_unmatched_policy_change_diagnostics(repository, corpus, tmp_path):
    fixture_corpus(tmp_path)
    changed = next_layout(corpus)
    next(child for child in changed['tree']['children'] if child['role'] == 'perspective')['count']['min'] = 2
    load_layout(repository, changed)
    assert not inspect_tree(corpus, tmp_path)['diagnostics']
    assert 'layout.count-invalid' in codes(inspect_tree(changed, tmp_path))
    write(tmp_path, 'model/verification/case/admission.md', '# Admission')
    assert not inspect_tree(changed, tmp_path)['diagnostics']
    write(tmp_path, 'model/architecture/README.md', '# Navigation')
    assert codes(inspect_tree(changed, tmp_path)) == {'layout.unexpected-entry'}
    next(child for child in changed['tree']['children'] if child['role'] == 'perspective')['unmatched'] = 'ignore'
    assert not inspect_tree(changed, tmp_path)['diagnostics']


def test_tree_checks_aggregate_independent_faults_and_stop_on_unusable_root(corpus, tmp_path):
    fixture_corpus(tmp_path)
    (tmp_path / 'model/corpus-context.yaml').unlink()
    write(tmp_path, 'model/architecture/service/queue.txt')
    assert codes(inspect_tree(corpus, tmp_path)) == {'layout.count-invalid', 'layout.unexpected-entry'}
    assert codes(inspect_tree(corpus, tmp_path / 'absent')) == {'layout.root-invalid'}


def test_ambiguous_child_rules_and_symlinks_have_explicit_diagnostics(repository, corpus, tmp_path):
    fixture_corpus(tmp_path)
    changed = next_layout(corpus)
    children = next(child for child in changed['tree']['children'] if child['role'] == 'perspective')['children'][0]['children']
    children.append(deepcopy(children[0]))
    load_layout(repository, changed)
    assert codes(inspect_tree(changed, tmp_path)) == {'layout.ambiguous-entry'}
    path = tmp_path / 'model/architecture/service/queue.md'
    outside = write(tmp_path, 'outside.md', '# Outside')
    path.unlink()
    path.symlink_to(outside)
    assert codes(inspect_tree(corpus, tmp_path)) == {'layout.path-invalid'}
    path.unlink()
    inside = write(tmp_path, 'model/architecture/service/worker.md', '# Worker')
    path.symlink_to(inside)
    assert not inspect_tree(corpus, tmp_path)['diagnostics']
    changed = next_layout(corpus)
    changed['tree']['symlinks'] = 'reject'
    assert codes(inspect_tree(changed, tmp_path)) == {'layout.path-invalid'}


def test_yaml_members_select_their_own_schema_and_missing_external_grammar_is_explicit(repository, corpus, tmp_path):
    fixture_corpus(tmp_path)
    inventory = inspect_tree(corpus, tmp_path)
    assert codes(read_members(repository, corpus, tmp_path, inventory)) == {'layout.grammar-unavailable'}
    context = tmp_path / 'model/corpus-context.yaml'
    context.write_text(context.read_text() + 'not_a_context_property: true\n')
    assert codes(read_members(repository, corpus, tmp_path, inventory)) == {'layout.yaml-invalid', 'layout.grammar-unavailable'}


def test_new_heading_positions_require_only_layout_changes(repository, area):
    old_text = '# Queue\n\n## Responsibility\n\n### Summary\n\nAccept work.\n\n### Evidence\n\nNo evidence supplied.\n'
    new_text = '# Queue\n\n### Responsibility\n\n#### Summary\n\nAccept work.\n\n#### Evidence\n\nNo evidence supplied.\n'
    changed = next_layout(area)
    rules = changed['markdown']['facet']['rules']
    rules[1]['select']['levels'] = [3]
    rules[2]['select']['levels'] = [4, 5, 6]
    rules[3]['select']['levels'] = [4]
    load_layout(repository, changed)
    old = read_markdown(area['markdown']['facet'], old_text)
    new = read_markdown(changed['markdown']['facet'], new_text)
    assert not old['diagnostics'] and not new['diagnostics']
    assert [(r['entity'], r['name']) for r in old['records']] == [(r['entity'], r['name']) for r in new['records']]
    assert read_markdown(area['markdown']['facet'], new_text)['diagnostics']
    assert read_markdown(changed['markdown']['facet'], old_text)['diagnostics']


MODEL = '''# Model

## Facet Kinds

| Facet Kind | Section | Modeling Concern | Facet Boundary |
| --- | --- | --- | --- |
| `demo:service` | Services | Execution | One service |

## Services

| Aspect Kind | Meaning | Multiplicity |
| --- | --- | --- |
| `demo:service:responsibility` | Assigned work | Exactly one |

## Value Definitions

None.
'''


def test_changed_table_label_preserves_the_internal_field_name(repository, area):
    changed = next_layout(area)
    changed['markdown']['model']['rules'][0]['read']['columns'][0]['heading'] = 'Kind Identity'
    load_layout(repository, changed)
    new_source = MODEL.replace('Facet Kind |', 'Kind Identity |')
    old = read_markdown(area['markdown']['model'], MODEL)
    new = read_markdown(changed['markdown']['model'], new_source)
    assert not old['diagnostics'] and not new['diagnostics']
    assert [(r['entity'], r['data']) for r in old['records']] == [(r['entity'], r['data']) for r in new['records']]
    assert 'layout.table-invalid' in codes(read_markdown(area['markdown']['model'], new_source))
    assert 'layout.table-invalid' in codes(read_markdown(changed['markdown']['model'], MODEL))


def test_column_order_and_extra_column_rules_change_acceptance(repository, area):
    changed = next_layout(area)
    rule = changed['markdown']['model']['rules'][0]['read']
    rule['column_order'] = 'any'
    rule['extra_columns'] = 'preserve'
    load_layout(repository, changed)
    source = MODEL.replace('Facet Kind | Section | Modeling Concern | Facet Boundary', 'Section | Facet Kind | Modeling Concern | Facet Boundary | Note')
    source = source.replace('| --- | --- | --- | --- |', '| --- | --- | --- | --- | --- |')
    source = source.replace('`demo:service` | Services | Execution | One service', 'Services | `demo:service` | Execution | One service | Candidate')
    assert 'layout.table-invalid' in codes(read_markdown(area['markdown']['model'], source))
    newer = read_markdown(changed['markdown']['model'], source)
    assert not newer['diagnostics']
    assert newer['records'][0]['data']['extra'] == {'note': 'Candidate'}


def test_uniqueness_is_an_executed_rule_not_a_prose_instruction(repository, area):
    source = MODEL.replace('| `demo:service:responsibility` | Assigned work | Exactly one |', '| `demo:service:responsibility` | Assigned work | Exactly one |\n| `demo:service:responsibility` | Alternative wording | Exactly one |')
    assert 'layout.identity-invalid' in codes(read_markdown(area['markdown']['model'], source))
    changed = next_layout(area)
    changed['markdown']['model']['rules'][1]['unique_by'] = ['id', 'meaning']
    load_layout(repository, changed)
    assert 'layout.identity-invalid' not in codes(read_markdown(changed['markdown']['model'], source))


def test_new_entity_category_is_explicit_and_changes_extraction(repository, area):
    source = '# Queue\n\n## Notes\n\nInterpretation guidance.\n'
    old = read_markdown(area['markdown']['facet'], source)
    assert [r['entity'] for r in old['records']] == ['facet', 'aspect']
    changed = next_layout(area)
    rules = changed['markdown']['facet']['rules']
    rules[1]['select']['exclude'].append('Notes')
    rules.append({'id': 'notes', 'entity': 'annotation', 'within': 'facet', 'select': {'levels': [2], 'title': 'Notes'},
                  'count': {'min': 0, 'max': 1}, 'read': {'kind': 'section'}})
    with pytest.raises(LayoutDefinitionError, match='Undeclared entity'):
        load_layout(repository, changed)
    changed['entities']['annotation'] = 'Explanatory knowledge with its own structural category.'
    load_layout(repository, changed)
    new = read_markdown(changed['markdown']['facet'], source)
    assert not new['diagnostics']
    assert [r['entity'] for r in new['records']] == ['facet', 'annotation']


TEMPLATE = '''<!--
One service.
-->
# {{subject}}

<!--
Assigned responsibility.

Required: true
-->
## Responsibility

<!--
Supported account.

Type: string
Required: true
-->
### Summary

{{text}}
'''


def test_declaration_attribute_rename_preserves_decoded_output(repository, area):
    changed = next_layout(area)
    attributes = changed['markdown']['template']['rules'][2]['read']['attributes']
    attributes['Mandatory'] = attributes.pop('Required')
    load_layout(repository, changed)
    new_text = TEMPLATE.replace('Type: string\nRequired: true', 'Type: string\nMandatory: true')
    old = read_markdown(area['markdown']['template'], TEMPLATE)
    new = read_markdown(changed['markdown']['template'], new_text)
    assert not old['diagnostics'] and not new['diagnostics']
    assert old['records'][-1]['data'] == new['records'][-1]['data']
    assert 'layout.declaration-invalid' in codes(read_markdown(area['markdown']['template'], new_text))


@pytest.mark.parametrize('source, code', [
    (MODEL.replace('One service |', 'One service | extra |'), 'layout.value-invalid'),
    (TEMPLATE.replace('Required: true', 'Required: maybe'), 'layout.declaration-invalid'),
    (TEMPLATE.replace('Type: string', 'Type: invented'), 'layout.declaration-invalid'),
])
def test_malformed_source_rejections_are_located(area, source, code):
    grammar = area['markdown']['model' if source.startswith('# Model') else 'template']
    result = read_markdown(grammar, source, 'broken.md')
    assert code in codes(result)
    assert all(d['path'] == 'broken.md' and d['line'] >= 1 for d in result['diagnostics'])


def test_fences_and_prose_do_not_create_entities(area):
    source = '# Queue\n\n## Responsibility\n\n### Summary\n\n```markdown\n## Fake Aspect\n```\n\n### Evidence\n\nNo evidence supplied.\n'
    result = read_markdown(area['markdown']['facet'], source)
    assert not result['diagnostics']
    assert [r['name'] for r in result['records']] == ['queue', 'responsibility', 'summary']


@pytest.mark.parametrize('mutation', ['unknown-operation', 'prose-check', 'bad-count', 'unknown-variable', 'later-rule'])
def test_unsupported_or_unusable_definitions_fail_before_reading(repository, corpus, area, mutation):
    changed = deepcopy(area if mutation in {'unknown-operation', 'later-rule'} else corpus)
    if mutation == 'unknown-operation':
        changed['markdown']['model']['rules'][0]['read']['columns'][0]['decode'] = 'infer-from-prose'
    elif mutation == 'prose-check':
        changed['checks'] = {'membership': 'Validate everything.'}
    elif mutation == 'bad-count':
        changed['tree']['children'][0]['count'] = {'min': 2, 'max': 1}
    elif mutation == 'unknown-variable':
        changed['tree']['children'][0]['name'] = '{missing}.yaml'
    else:
        changed['markdown']['model']['rules'][0]['within'] = 'aspect-kinds'
    with pytest.raises(LayoutDefinitionError):
        load_layout(repository, changed)


@pytest.mark.parametrize('name', ['architecture', 'domain', 'state-management', 'subsystem-interfaces', 'subsystem-design', 'verification'])
def test_maintained_areas_are_read_by_the_declared_layout(repository, name):
    root = repository / 'modelers/compact/semantic-areas' / name
    manifest = root / 'manifest.yaml'
    entrypoint = CapturedFile(FileSelection('repo:fixture', f'{name}/manifest.yaml'), manifest.read_bytes())
    area = select_layout(repository, entrypoint)
    shared = load_yaml(manifest)['shared_profile']
    fields = read_markdown(area['markdown']['shared-profile'], (root.parent / shared['path']).read_text())
    assert not fields['diagnostics']
    assert set(shared['fields']) <= {record['name'] for record in fields['records']}
    inventory = inspect_tree(area, root)
    result = read_members(repository, area, root, inventory)
    assert not result['diagnostics']
    entities = {r['entity'] for r in result['records']}
    assert {'facet-kind', 'aspect-kind', 'field-definition', 'template-binding'} <= entities
    assert any(e['content'].get('format') == 'rego' for e in inventory['entries'] if 'content' in e)


def test_optional_source_column_is_data_and_blank_is_not_a_default(repository, area):
    source = '''# Queue

## Relationships

| Key | Predicate | Target | Conditions | Evidence |
| --- | --- | --- | --- | --- |
| owner | demo:owned-by | [Worker](corpus:/architecture/service/worker.md) | None. | No evidence supplied. |
'''
    result = read_markdown(area['markdown']['facet'], source)
    assert not result['diagnostics']
    assert 'source' not in result['records'][-1]['data']
    changed = next_layout(area)
    columns = changed['markdown']['facet']['rules'][-1]['read']['columns']
    next(c for c in columns if c['field'] == 'source')['required'] = True
    load_layout(repository, changed)
    assert 'layout.table-invalid' in codes(read_markdown(changed['markdown']['facet'], source))
    source = source.replace('| Key | Predicate', '| Key | Source | Predicate').replace('| --- | --- | --- | --- | --- |', '| --- | --- | --- | --- | --- | --- |').replace('| owner | demo:', '| owner | | demo:')
    assert 'layout.value-invalid' in codes(read_markdown(area['markdown']['facet'], source))


def test_ambiguous_heading_selectors_and_missing_context_fields_are_reported(area):
    grammar = deepcopy(area['markdown']['facet'])
    duplicate = deepcopy(grammar['rules'][0])
    duplicate['id'] = 'duplicate-facet'
    grammar['rules'].append(duplicate)
    assert 'layout.ambiguous-heading' in codes(read_markdown(grammar, '# Queue'))
    grammar = deepcopy(area['markdown']['model'])
    grammar['rules'][1]['select']['title_from'] = 'missing_field'
    assert 'layout.selector-invalid' in codes(read_markdown(grammar, MODEL))


def test_content_errors_are_reported_without_skipping_independent_files(repository, corpus, area, tmp_path):
    fixture_corpus(tmp_path)
    (tmp_path / 'model/architecture/service/queue.md').write_bytes(b'\xff')
    write(tmp_path, 'model/architecture/service/worker.md', '# Worker')
    result = read_members(repository, corpus, tmp_path, inspect_tree(corpus, tmp_path), facet_grammar=area['markdown']['facet'])
    assert codes(result) == {'layout.content-unreadable'}
    assert any(r['heading'] == 'Worker' for r in result['records'])
    write(tmp_path, 'model/corpus-context.yaml', 'schema: https://hirendra-rathor.github.io/continuous-assurance/schema/not-installed\n')
    assert 'layout.yaml-invalid' in codes(read_members(repository, corpus, tmp_path, inspect_tree(corpus, tmp_path), facet_grammar=area['markdown']['facet']))


@pytest.mark.parametrize('empty_path', ['model/architecture', 'model/architecture/service'])
def test_present_perspectives_and_kind_directories_require_content(corpus, tmp_path, empty_path):
    write(tmp_path, 'model/corpus-context.yaml')
    write(tmp_path, 'model/source.yaml')
    (tmp_path / empty_path).mkdir(parents=True)
    assert codes(inspect_tree(corpus, tmp_path)) == {'layout.count-invalid'}
    write(tmp_path, 'model/architecture/service/queue.md', '# Queue')
    assert not inspect_tree(corpus, tmp_path)['diagnostics']


def test_undeclared_roles_are_definition_errors(repository, corpus):
    corpus['tree']['children'][0]['role'] = 'invented'
    with pytest.raises(LayoutDefinitionError, match='Undeclared role'):
        load_layout(repository, corpus)


def test_existing_document_syntax_and_source_binding_are_reused(area, monkeypatch):
    from continuous_assurance.source_models import CapturedFile, FileSelection
    from continuous_assurance.source_markdown import parse_document
    from continuous_assurance.source_layouts import read_document
    from continuous_assurance.source_layouts import markdown

    document = parse_document(CapturedFile(FileSelection('repo:queue', 'model.md'), MODEL.encode()))
    monkeypatch.setattr(markdown, 'parse_document', lambda *_: pytest.fail('Parsed again'))
    result = read_document(area['markdown']['model'], document)
    assert not result['diagnostics']
    facet, aspect = result['records']
    assert facet['path'] == aspect['path'] == 'model.md'
    assert aspect['binding'] == {'rule': 'facet-kinds', 'line': facet['line']}


def test_read_rechecks_symlink_boundary_after_discovery(repository, corpus, area, tmp_path):
    fixture_corpus(tmp_path)
    inventory = inspect_tree(corpus, tmp_path)
    facet = tmp_path / 'model/architecture/service/queue.md'
    outside = write(tmp_path, 'outside.md', '# Outside')
    facet.unlink()
    facet.symlink_to(outside)
    result = read_members(repository, corpus, tmp_path, inventory, facet_grammar=area['markdown']['facet'])
    assert codes(result) == {'layout.path-invalid'}
    assert result['records'] == []


def test_unreadable_directory_does_not_suppress_siblings(corpus, tmp_path, monkeypatch):
    from continuous_assurance.repository_files import LocalFiles

    fixture_corpus(tmp_path)
    write(tmp_path, 'model/verification/case/admission.md', '# Admission')
    original = LocalFiles.directory_entries
    def read(reader, path):
        if path.endswith('/architecture'):
            raise PermissionError('No access')
        return original(reader, path)
    monkeypatch.setattr(LocalFiles, 'directory_entries', read)
    result = inspect_tree(corpus, tmp_path)
    assert codes(result) == {'layout.directory-unreadable'}
    assert any(entry['captures'].get('subject') == 'admission' for entry in result['entries'])


def test_parser_failure_is_a_located_diagnostic(area, monkeypatch):
    from continuous_assurance.source_layouts import markdown

    def fail(*_):
        raise ValueError('Malformed Markdown')
    monkeypatch.setattr(markdown, 'parse_document', fail)
    result = read_markdown(area['markdown']['facet'], '# Queue', 'broken.md')
    assert codes(result) == {'layout.markdown-invalid'}
    assert result['diagnostics'][0]['path'] == 'broken.md'
    assert result['records'] == []


@pytest.mark.parametrize('collision', ['table-extra', 'attribute-duplicate', 'attribute-description', 'attribute-columns', 'column-duplicate'])
def test_definitions_cannot_silently_overwrite_decoded_fields(repository, area, collision):
    if collision == 'table-extra':
        read = area['markdown']['model']['rules'][0]['read']
        read['extra_columns'] = 'preserve'
        read['columns'][0]['field'] = 'extra'
    else:
        read = area['markdown']['template']['rules'][2]['read']
        group = read['column_attributes' if collision == 'column-duplicate' else 'attributes']
        group['Required']['field'] = {
            'attribute-description': 'description', 'attribute-columns': 'columns',
        }.get(collision, 'type')
    with pytest.raises(LayoutDefinitionError, match='reserved'):
        load_layout(repository, area)


@pytest.mark.parametrize('root', ['../model', '/model', 'C:/model', 'model/../model', 'model\\child'])
def test_definition_rejects_roots_that_bypass_relative_path_rules(repository, corpus, root):
    corpus['tree']['path'] = root
    with pytest.raises(LayoutDefinitionError):
        load_layout(repository, corpus)


def test_root_symlink_policy_includes_ancestor_directories(repository, corpus, tmp_path):
    fixture_corpus(tmp_path / 'actual')
    (tmp_path / 'alias').symlink_to(tmp_path / 'actual', target_is_directory=True)
    corpus['tree']['path'] = 'alias/model'
    load_layout(repository, corpus)
    assert not inspect_tree(corpus, tmp_path)['diagnostics']
    corpus['tree']['symlinks'] = 'reject'
    assert codes(inspect_tree(corpus, tmp_path)) == {'layout.path-invalid'}


@pytest.mark.parametrize('allowed', [True, False])
def test_yaml_schema_dispatch_retains_package_and_fragment(repository, corpus, area, tmp_path, allowed):
    import shutil
    import yaml

    resources, base = tmp_path / 'resources', tmp_path / 'corpus'
    for name in ['layout-definition', 'corpus-common', 'modeler', 'model-source']:
        relative = f'contracts/continuous-assurance/schemas/{name}.schema.yaml'
        (resources / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repository / relative, resources / relative)
    schema_id = 'https://hirendra-rathor.github.io/continuous-assurance/schema/custom/corpus-context'
    write(resources, 'contracts/custom/schemas/corpus-context.schema.yaml', yaml.safe_dump({
        '$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': schema_id,
        # The root rejects all values: the fragment must also be preserved.
        'not': {}, '$defs': {'context': {'type': 'object', 'required': ['allowed'],
            'properties': {'allowed': {'const': True}}}},
    }))
    fixture_corpus(base)
    write(base, 'model/corpus-context.yaml', yaml.safe_dump({
        'schema': schema_id + '#/$defs/context', 'allowed': allowed,
    }))
    result = read_members(resources, corpus, base, inspect_tree(corpus, base), facet_grammar=area['markdown']['facet'])
    assert codes(result) == (set() if allowed else {'layout.yaml-invalid'})
    assert any(record['entity'] == 'facet' for record in result['records'])
