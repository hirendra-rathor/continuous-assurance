"""Package tests for source_layouts YAML selection and declared-schema boundaries.

Real schema preparation distinguishes authored faults from broken repository
resources. These tests do not exercise production source acquisition.
"""

import shutil

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import SchemaConfigurationError
from continuous_assurance.source_layouts import (
    LayoutDefinitionError, LayoutSelectionError, inspect_tree, load_layout, read_members, select_layout,
)
from continuous_assurance.source_models import CapturedFile, FileSelection
from tools.schema_uris import schema_id_for_path

PREFIX = 'https://hirendra-rathor.github.io/continuous-assurance/schema/'


@pytest.fixture
def resource_root(repository, tmp_path):
    root = tmp_path / 'resources'
    shutil.copytree(repository / 'contracts/continuous-assurance', root / 'contracts/continuous-assurance')
    return root


def write_schema(root, name, **body):
    path = root / 'contracts' / name.split('/')[0] / 'schemas' / (name.split('/')[1] + '.schema.yaml')
    uri = schema_id_for_path(root, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({'$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': uri, **body}))
    return uri


def test_layout_validates_its_complete_declared_uri(repository, resource_root):
    layout = load_layout(repository, repository / 'contracts/continuous-assurance/corpus-layout-release-resources.yaml')
    uri = write_schema(resource_root, 'custom/layout-definition', **{'not': {}, '$defs': {'layout': {'type': 'object'}}})
    layout['schema'] = uri
    with pytest.raises(LayoutDefinitionError):
        load_layout(resource_root, layout)
    layout['schema'] += '#/$defs/layout'
    assert load_layout(resource_root, layout) == layout
    layout['schema'] = PREFIX + 'layout-definition#/$defs/count'
    with pytest.raises(LayoutDefinitionError):
        load_layout(resource_root, layout)


@pytest.mark.parametrize('damaged', ['layout-definition', 'corpus-layout', 'corpus-common', 'corpus-context'])
def test_selection_preserves_schema_configuration_failures(resource_root, damaged):
    write_schema(resource_root, 'continuous-assurance/' + damaged, type='invented')
    entry = CapturedFile(FileSelection('repo:fixture', 'model/corpus-context.yaml'), yaml.safe_dump({
        'schema': PREFIX + 'corpus-context', 'layout_version': '0.9.0',
        'corpus': 'corpus:fixture',
        'namespace': 'queue', 'system': 'queue:system', 'documents': [],
    }).encode())
    with pytest.raises(SchemaConfigurationError):
        select_layout(resource_root, entry)


def members(repository, tmp_path, text):
    layout = load_layout(repository, repository / 'contracts/continuous-assurance/corpus-layout-release-resources.yaml')
    root = tmp_path / 'model'
    root.mkdir()
    (root / 'corpus-context.yaml').write_text(text)
    (root / 'source.yaml').write_bytes((repository / 'contracts/continuous-assurance/examples/model-workspace/source.yaml').read_bytes())
    return layout, inspect_tree(layout, tmp_path)


def test_yaml_faults_aggregate_with_pointers_and_bounded_messages(repository, tmp_path):
    layout, inventory = members(repository, tmp_path, yaml.safe_dump({
        'schema': PREFIX + 'corpus-context',
        'corpus': 'corpus:fixture',
        'title': 3, 'perspective': False, 'documents': [], 'extra': 'x' * 10000,
    }))
    result = read_members(repository, layout, tmp_path, inventory)
    faults = [d for d in result['diagnostics'] if d['code'] == 'layout.yaml-invalid']
    assert {d['pointer'] for d in faults} == {'', '/title', '/perspective'}
    assert all(len(d['detail']) <= 512 for d in faults)


@pytest.mark.parametrize('tail', ['when: 2026-09-23\n', '1: value\n'])
def test_yaml_members_reject_non_json_values(repository, resource_root, tmp_path, tail):
    uri = write_schema(resource_root, 'custom/member', type='object')
    layout, inventory = members(repository, tmp_path, f'schema: {uri}\n' + tail)
    faults = read_members(resource_root, layout, tmp_path, inventory)['diagnostics']
    assert any(d['code'] == 'layout.yaml-invalid' and ('JSON' in d['detail']) for d in faults)


@pytest.mark.parametrize('schema', [{'type': 'invented'}, {'$schema': 'http://json-schema.org/draft-07/schema#'}])
@pytest.mark.parametrize('fragment', ['', '#/$defs/missing'])
def test_member_schema_configuration_is_not_an_authored_fault(repository, resource_root, tmp_path, schema, fragment):
    uri = write_schema(resource_root, 'custom/member', **schema)
    layout, inventory = members(repository, tmp_path, f'schema: {uri}{fragment}\n')
    with pytest.raises(SchemaConfigurationError):
        read_members(resource_root, layout, tmp_path, inventory)


@pytest.mark.parametrize('fragment', ['#/$defs/missing', '#missing-anchor'])
def test_authored_schema_fragment_fault_keeps_independent_member_diagnostics(
    repository, resource_root, tmp_path, fragment
):
    from copy import deepcopy

    uri = write_schema(resource_root, 'custom/member', **{
        '$defs': {'member': {'type': 'object', 'properties': {'value': {'type': 'string'}}}},
    })
    layout, _ = members(repository, tmp_path, f'schema: {uri}{fragment}\n')
    next(child for child in layout['tree']['children'] if child['role'] == 'perspective')['count']['min'] = 0
    rule = deepcopy(layout['tree']['children'][0])
    rule['name'] = 'other.yaml'
    layout['tree']['children'].append(rule)
    (tmp_path / 'model/other.yaml').write_text(f'schema: {uri}#/$defs/member\nvalue: false\n')
    faults = read_members(resource_root, layout, tmp_path, inspect_tree(layout, tmp_path))['diagnostics']
    assert {(d['code'], d['path'], d['pointer']) for d in faults} == {
        ('layout.yaml-invalid', 'model/corpus-context.yaml', '/schema'),
        ('layout.yaml-invalid', 'model/other.yaml', '/value'),
    }


def test_valid_member_schema_fragment_remains_supported(repository, resource_root, tmp_path):
    uri = write_schema(resource_root, 'custom/member', **{
        'not': {}, '$defs': {'member': {'type': 'object'}},
    })
    layout, _ = members(repository, tmp_path, f'schema: {uri}#/$defs/member\n')
    next(child for child in layout['tree']['children'] if child['role'] == 'perspective')['count']['min'] = 0
    assert read_members(resource_root, layout, tmp_path, inspect_tree(layout, tmp_path))['diagnostics'] == []


@pytest.mark.parametrize('lexical', ['namespace: !!str queue\n', 'namespace: &n queue\nsystem: *n\n'])
def test_context_aliases_and_tags_are_rejected_by_both_entrypoints(repository, tmp_path, lexical):
    text = f'schema: {PREFIX}corpus-context\nlayout_version: 0.9.0\n' + lexical
    source = CapturedFile(FileSelection('repo:fixture', 'model/corpus-context.yaml'), text.encode())
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, source)
    assert failure.value.code == 'layout.metadata-invalid'
    layout, inventory = members(repository, tmp_path, text)
    assert any(d['code'] == 'layout.yaml-invalid' and ('explicit tags' if '!!' in lexical else 'aliases') in d['detail']
               for d in read_members(repository, layout, tmp_path, inventory)['diagnostics'])


def test_deep_metadata_is_a_selection_failure(repository):
    content = ('items: ' + '[' * 20000 + '0' + ']' * 20000).encode()
    source = CapturedFile(FileSelection('repo:fixture', 'context.yaml'), content)
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, source)
    assert failure.value.code == 'layout.metadata-invalid'


@pytest.mark.parametrize("owner", ["corpus", "perspective"])
def test_context_rejects_removed_publication_counter(repository, owner):
    context = yaml.safe_load((repository / "contracts/continuous-assurance/examples/corpus/corpus-context.yaml").read_text())
    target = context if owner == "corpus" else context["perspective"][0]
    target["publication_revision"] = 1
    entry = CapturedFile(FileSelection("repo:fixture", "model/corpus-context.yaml"), yaml.safe_dump(context).encode())
    with pytest.raises(LayoutSelectionError) as failure:
        select_layout(repository, entry)
    assert failure.value.code == "layout.metadata-invalid"
    assert "publication_revision" in str(failure.value)


def test_method_records_identity_without_a_second_version(repository):
    from continuous_assurance.contract_validation.schemas import validate_payload

    method = {"id": "compact/architecture"}
    assert not validate_payload(repository, "model-lifecycle-common", method, definition="method")
    assert validate_payload(repository, "model-lifecycle-common", {**method, "version": "4"}, definition="method")
