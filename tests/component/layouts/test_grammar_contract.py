"""Package regression tests for layout grammar qualification and accepted source forms.

Real layout definitions and synthetic source documents exercise the structural
reader. Semantic reference integrity and production graph compilation are separate.
"""

from copy import deepcopy

import pytest

from continuous_assurance.source_layouts import (
    LayoutDefinitionError, inspect_tree, load_layout, read_markdown, read_members, validate_grammar,
)


@pytest.fixture
def area(repository):
    return load_layout(repository, repository / 'contracts/continuous-assurance/semantic-area-layout-labels.yaml')


MODEL = '''# Model

## Facet Kinds

| Facet Kind | Section | Modeling Concern | Facet Boundary |
| --- | --- | --- | --- |
| demo:service | Services | Execution | One service |

## Services

| Aspect Kind | Meaning | Multiplicity |
| --- | --- | --- |
| demo:service:responsibility | Assigned work | Exactly one |

## Value Definitions

None.
'''
PREDICATES = '''## Relationships

| Predicate | Label | Source Kind | Target Kind | Meaning | Outgoing Count | Scope | Cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| demo:uses | uses | demo:service | demo:service | Uses | Any | same-perspective | allowed |
'''


def codes(result):
    return [fault['code'] for fault in result['diagnostics']]


@pytest.mark.parametrize('relationships', [
    '## Relationships\n\nNone.\n',
    '## Relationships\n\n| Content reference | Meaning |\n| --- | --- |\n| Link | Explains |\n',
    PREDICATES,
    PREDICATES.replace('Source Kind', 'Source Aspect kind').replace('Target Kind', 'Target Aspect kind'),
])
def test_relationships_accept_optional_predicate_table_and_paired_aliases(area, relationships):
    result = read_markdown(area['markdown']['model'], MODEL + '\n' + relationships)
    assert codes(result) == []
    records = [r for r in result['records'] if r['entity'] == 'predicate']
    assert len(records) == (1 if 'Predicate' in relationships else 0)
    if records:
        assert records[0]['data']['source_kind'] == 'demo:service'


@pytest.mark.parametrize('table', [
    PREDICATES.replace('Source Kind', 'Source Aspect kind'),
    PREDICATES.replace('Target Kind', 'Missing Kind'),
    PREDICATES + '\n' + PREDICATES.split('\n', 1)[1],
])
def test_optional_table_does_not_hide_mixed_headers_missing_columns_or_duplicates(area, table):
    result = read_markdown(area['markdown']['model'], MODEL + '\n' + table)
    assert codes(result) == ['layout.table-invalid']
    assert [r['entity'] for r in result['records']] == ['facet-kind', 'aspect-kind']


@pytest.mark.parametrize('name', ['architecture', 'domain'])
def test_example_areas_use_the_same_layout(repository, area, name):
    root = repository / 'contracts/continuous-assurance/examples/corpus/semantic-areas' / name
    result = read_members(repository, area, root, inspect_tree(area, root))
    assert result['diagnostics'] == []


def test_evidence_is_a_required_anchor_and_never_an_ordinary_field(area):
    text = '# Queue\n\n## Responsibility\n\n### Summary\nAccept work.\n\n### Evidence\nNone.\n'
    result = read_markdown(area['markdown']['facet'], text)
    assert codes(result) == []
    assert [r['name'] for r in result['records']] == ['queue', 'responsibility', 'summary']
    missing = read_markdown(area['markdown']['facet'], text.split('### Evidence')[0])
    assert [(d['code'], d['rule']) for d in missing['diagnostics']] == [('layout.count-invalid', 'evidence')]


@pytest.mark.parametrize('comment, expected', [
    ('<!-- Relationships of this subject. -->\n', []),
    ('', ['layout.declaration-invalid']),
    ('<!-- Relationships.\n\nRequired: true\n-->\n', ['layout.declaration-invalid']),
    ('<!-- Relationships.\nRequired: true\n-->\n', ['layout.declaration-invalid']),
])
def test_relationships_template_requires_an_unattributed_declaration(area, comment, expected):
    text = '<!-- One subject. -->\n# Queue\n<!-- Purpose. -->\n## Purpose\n' + comment + '## Relationships\n'
    assert codes(read_markdown(area['markdown']['template'], text)) == expected


@pytest.mark.parametrize('separator', ['\n', '\n\n'])
@pytest.mark.parametrize('description', ['The boundary.\nIts scope.', 'The boundary.\u2028Its scope.'])
@pytest.mark.parametrize('attributes, expected', [
    ('Required: true', {'required': True}),
    ('Required: true\nRequired: false', None),
    ('Invented: true', None),
    ('Required: true\nMore prose.', None),
])
def test_attribute_lines_cannot_be_hidden_in_the_description(area, separator, description, attributes, expected):
    text = ('<!-- Subject. -->\n# Queue\n<!-- ' + description + separator
            + attributes + '\n-->\n## Boundary\n')
    result = read_markdown(area['markdown']['template'], text)
    if expected is None:
        assert codes(result) == ['layout.declaration-invalid']
    else:
        assert result['diagnostics'] == []
        aspect = next(r for r in result['records'] if r['entity'] == 'aspect-definition')
        assert aspect['data'] == {'description': description, **expected}


def test_model_requires_value_definitions_and_rejects_nested_facet_declarations(area):
    missing = read_markdown(area['markdown']['model'], MODEL.split('## Value Definitions')[0])
    assert [(d['code'], d['rule']) for d in missing['diagnostics']] == [('layout.count-invalid', 'value-definitions')]
    nested = MODEL.replace('## Value Definitions', '### Field Definitions\n\n| Field | Type |\n| --- | --- |\n| Name | string |\n\n## Value Definitions')
    result = read_markdown(area['markdown']['model'], nested + '\n## Background\n\n### Example\nProse.\n')
    assert [(d['code'], d['rule']) for d in result['diagnostics']] == [('layout.heading-unmatched', 'aspect-kinds')]


def test_declared_column_order_is_checked_without_extra_columns(area):
    source = MODEL.replace('Facet Kind | Section', 'Section | Facet Kind').replace('demo:service | Services', 'Services | demo:service')
    assert codes(read_markdown(area['markdown']['model'], source)) == ['layout.table-invalid']


@pytest.mark.parametrize('attribute', ['', '\n\nType: string'])
def test_required_attribute_and_missing_comments_are_distinct_source_failures(area, attribute):
    text = '<!-- Subject. -->\n# Queue\n<!-- Purpose. -->\n## Purpose\n<!-- Summary.' + attribute + ' -->\n### Summary\n### Missing\n'
    result = read_markdown(area['markdown']['template'], text)
    assert codes(result) == (['layout.declaration-invalid', 'layout.declaration-invalid'] if not attribute else ['layout.declaration-invalid'])
    assert any('Missing adjacent' in d['detail'] for d in result['diagnostics'])


@pytest.mark.parametrize('path,value,match', [
    (('markdown','model','rules',1,'select','title_from'), 'sectoin', 'title_from'),
    (('markdown','model','rules',0,'unique_by'), ['nmae'], 'unique_by'),
    (('markdown','model','rules',0,'unique_by'), ['rows'], 'unique_by'),
    (('markdown','model','rules',1,'within'), 'facet-kinds', 'both within'),
    (('markdown','model','rules',1,'select','title'), 'Services', 'two title'),
    (('markdown','model','rules',0,'select'), {'levels':[2], 'title_from':'section'}, 'requires for_each'),
    (('markdown','model','rules',1,'id'), 'facet-kinds', 'Duplicate Markdown'),
    (('markdown','model','rules',1,'count'), {'min':2,'max':1}, 'heading minimum'),
    (('markdown','model','rules',0,'read','rows'), {'min':2,'max':1}, 'row minimum'),
    (('tree','children',0,'entity'), 'invented', 'Undeclared entity'),
    (('tree','children',1,'content','grammar'), 'invented', 'Unknown Markdown grammar'),
    (('markdown','model','rules',0,'read','columns',1,'heading'), 'Facet Kind', 'Ambiguous table'),
    (('markdown','model','rules',0,'read','columns',0,'field'), 'name', 'reserved'),
    (('tree','children',3,'name'), '{facet_kind}', 'shadows'),
    (('tree','children',3,'children',1,'name'), '{facet-kind}.template.md', 'Malformed'),
    (('tree','children',3,'children',1,'name'), '{facet_kind.template.md', 'Malformed'),
    (('path_variables',), {'facet-kind':'a'}, 'does not match'),
    (('markdown','model','rules',0,'read','columns',0,'decode'), 'name', 'one of'),
    (('markdown','template','rules',2,'read','attributes','Required','allowed'), ['true'], 'decoded boolean'),
    (('markdown','template','rules',2,'read','attributes','Minimum','allowed'), [True], 'decoded integer'),
    (('markdown','model','rules',2,'read','match_columns'), ['Missing'], 'Table matching'),
    (('markdown','model','rules',2,'read','column_aliases'), [{'Missing':'Old'}], 'Aliases must name'),
    (('markdown','model','rules',2,'read','column_aliases'), [{'Source Kind':'Target Kind'}], 'Ambiguous'),
    (('markdown','model','rules',2,'read','column_aliases'), [{}, {}], 'non-empty'),
])
def test_bad_definitions_fail_before_source_reading(repository, area, path, value, match):
    node = area
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    with pytest.raises(LayoutDefinitionError, match=match):
        load_layout(repository, area)


def test_optional_table_requires_a_discriminator(repository, area):
    area['markdown']['model']['rules'][2]['read'].pop('match_columns')
    with pytest.raises(LayoutDefinitionError, match='optional table needs'):
        load_layout(repository, area)


@pytest.mark.parametrize('shape', ['mapping-of-grammars', 'later-rule', 'unknown-decoder'])
def test_external_grammars_fail_before_touching_members(repository, area, tmp_path, shape):
    grammar = deepcopy(area['markdown']['facet'])
    if shape == 'mapping-of-grammars':
        grammar = area['markdown']
    elif shape == 'later-rule':
        grammar['rules'][0]['within'] = 'fields'
    else:
        grammar['rules'][-1]['read']['columns'][0]['decode'] = 'invented'
    with pytest.raises(LayoutDefinitionError):
        read_members(repository, area, tmp_path, {'entries': [None], 'diagnostics': []}, facet_grammar=grammar)


def test_boolean_and_integer_allowed_values_are_compared_after_decoding(repository, area):
    grammar = deepcopy(area['markdown']['template'])
    attributes = grammar['rules'][2]['read']['attributes']
    attributes['Required']['allowed'] = [True]
    attributes['Minimum']['allowed'] = [2]
    validate_grammar(repository, grammar)
    text = '<!-- Subject. -->\n# Queue\n<!-- Purpose. -->\n## Purpose\n<!-- Summary.\n\nType: strings\nRequired: true\nMinimum: 2\n-->\n### Summary\n'
    assert codes(read_markdown(grammar, text)) == []
    assert codes(read_markdown(grammar, text.replace('Minimum: 2', 'Minimum: 3'))) == ['layout.declaration-invalid']


def test_unvalidated_decoder_is_a_definition_fault_not_a_source_fault(area):
    grammar = area['markdown']['model']
    grammar['rules'][0]['read']['columns'][0]['decode'] = 'invented'
    with pytest.raises(LayoutDefinitionError, match='Unsupported decoder'):
        read_markdown(grammar, MODEL)


def test_global_unmatched_heading_is_located(area):
    result = read_markdown(area['markdown']['facet'], '# Queue\n\n##### Orphan\nBody.', 'queue.md')
    assert [(d['code'], d['line'], d['path']) for d in result['diagnostics']] == [('layout.heading-unmatched', 3, 'queue.md')]


def test_independent_markdown_failures_aggregate_without_discarding_usable_rows(area):
    text = MODEL.split('## Value Definitions')[0].replace(
        '| demo:service:responsibility | Assigned work | Exactly one |',
        '| | Missing identity | Exactly one |\n| demo:service:responsibility | Assigned work | Exactly one |')
    result = read_markdown(area['markdown']['model'], text)
    assert codes(result) == ['layout.value-invalid', 'layout.count-invalid']
    assert [r['entity'] for r in result['records']] == ['facet-kind', 'aspect-kind']
