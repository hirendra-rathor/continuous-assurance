"""Exercise layout Markdown decoding for locations, containment, and failure isolation.

Synthetic grammars isolate structural extraction from Semantic Area meanings;
real parser facts preserve authored spans and text without a filesystem loader.
Operation counts cover repeated heading selection and comment adjacency.
"""

import pytest

from continuous_assurance.source_layouts import load_layout, read_markdown


@pytest.fixture
def grammar():
    rules = []
    for name, levels, owner in [('facet', [1], None), ('aspects', [2], 'facet'), ('fields', [3, 4, 5, 6], 'aspects')]:
        rule = {'id': name, 'entity': name, 'select': {'levels': levels},
                'count': {'min': 0, 'max': None}, 'read': {'kind': 'section'}}
        if owner:
            rule['within'] = owner
        rules.append(rule)
    return {'unmatched_headings': 'reject', 'rules': rules}


def by_name(result):
    return {r['name']: r for r in result['records']}


@pytest.mark.parametrize('text, expected', [
    ('# Queue\n## Responsibility\n### Summary\nAccept work.\n', {'queue': '', 'responsibility': '', 'summary': 'Accept work.'}),
    ('# Queue\n\n## Purpose\nThe purpose text.\n', {'queue': '', 'purpose': 'The purpose text.'}),
    ('Queue\n=====\n\nResponsibility\n---\nAspect body.', {'queue': '', 'responsibility': 'Aspect body.'}),
    ('# Queue\r\n\r\nA\u2028B\u0085C\r\nD\r\n\r\n## Purpose\r\nText.\r\n', {'queue': 'A\u2028B\u0085C\r\nD', 'purpose': 'Text.'}),
])
def test_section_bodies_follow_raw_source_offsets(grammar, text, expected):
    result = read_markdown(grammar, text)
    assert result['diagnostics'] == []
    assert {r['name']: r['body'] for r in result['records']} == expected


def test_adjacent_declaration_belongs_to_following_heading(grammar):
    result = read_markdown(grammar, '# Queue\nIntro.\n\n<!--\nResponsibility.\n\nRequired: true\n-->\n## Purpose\nText.')
    assert result['diagnostics'] == []
    assert by_name(result)['queue']['body'] == 'Intro.'


@pytest.mark.parametrize('note', ['> ## Quoted note\n', '- ## List note\n'])
def test_nonstructural_headings_do_not_reparent_fields(grammar, note):
    text = '# Queue\n\n## Responsibility\n\n' + note + '\n### Summary\nAccept work.\n\n## Scope\n\n### Summary\nOnly queues.'
    result = read_markdown(grammar, text)
    assert result['diagnostics'] == []
    aspects = [r for r in result['records'] if r['entity'] == 'aspects']
    fields = [r for r in result['records'] if r['entity'] == 'fields']
    assert [r['parent'] for r in fields] == [r['heading_line'] for r in aspects]
    assert [r['body'] for r in fields] == ['Accept work.', 'Only queues.']


def test_nested_within_owners_select_a_heading_once(grammar):
    grammar['rules'][2]['select']['levels'] = [3, 4]
    grammar['rules'].append({'id': 'details', 'entity': 'details', 'within': 'fields', 'select': {'levels': [5, 6]},
                             'count': {'min': 0, 'max': None}, 'read': {'kind': 'section'}})
    result = read_markdown(grammar, '# Queue\n## Responsibility\n### Summary\n#### Scope\n##### Detail\nValue.')
    assert result['diagnostics'] == []
    assert len([r for r in result['records'] if r['entity'] == 'details']) == 1


@pytest.fixture
def area(repository):
    return load_layout(repository, repository / 'contracts/continuous-assurance/semantic-area-layout-labels.yaml')


MODEL = '''# Model

## Facet Kinds

> ### Quoted note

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


def test_table_ownership_ignores_quoted_headings(area):
    result = read_markdown(area['markdown']['model'], MODEL)
    assert result['diagnostics'] == []
    assert [r['entity'] for r in result['records']] == ['facet-kind', 'aspect-kind']


def test_for_each_faults_retain_requesting_row_and_duplicate_binding(area):
    text = MODEL.replace('demo:service | Services', 'demo:service | Missing')
    result = read_markdown(area['markdown']['model'], text)
    assert [(d['code'], d['line']) for d in result['diagnostics']] == [('layout.count-invalid', 9)]
    text = MODEL.replace('| demo:service | Services | Execution | One service |', '| demo:service | Services | Execution | One service |\n| demo:worker | Services | Work | One worker |')
    result = read_markdown(area['markdown']['model'], text)
    assert [(d['code'], d['line']) for d in result['diagnostics']] == [('layout.binding-ambiguous', 10)]
    assert 'Rows 9 and 10' in result['diagnostics'][0]['detail']


# Keep the nested JSON inside one accepted Markdown cell to exercise the layout decoder.
@pytest.mark.parametrize('value', ['`" "`', '`' + '[' * 8000 + '0' + ']' * 8000 + '`'],
                         ids=['blank-string', 'deep-json'])
def test_invalid_json_row_preserves_usable_rows_and_independent_sections(area, value):
    text = MODEL.replace('None.', '### Status\n\n| Value | Meaning |\n| --- | --- |\n| ' + value + ' | Invalid |\n| `"ready"` | Ready |')
    result = read_markdown(area['markdown']['model'], text)
    assert [d['code'] for d in result['diagnostics']] == ['layout.value-invalid']
    assert [r['entity'] for r in result['records']] == ['facet-kind', 'aspect-kind', 'value-set']
    assert result['records'][-1]['data']['rows'] == [{'value': 'ready', 'meaning': 'Ready'}]


def test_table_rows_share_body_text_and_retain_independent_data(area):
    text = MODEL.replace('| demo:service | Services | Execution | One service |',
                         '\n'.join(f'| demo:kind-{i} | Services | Execution | One kind |' for i in range(200)))
    result = read_markdown(area['markdown']['model'], text)
    rows = [r for r in result['records'] if r['entity'] == 'facet-kind']
    assert len(rows) == 200
    assert len({id(r['body']) for r in rows}) == 1
    assert len({id(r['data']) for r in rows}) == 200


def test_dotted_column_declaration_and_quoted_template_note(area):
    text = '''<!-- One service. -->
# Queue

<!-- Assigned work. -->
## Responsibility

> ## Authoring tip

<!-- An account.

Type: records
Column.api-v1.0.Type: string
-->
### Summary

'''
    result = read_markdown(area['markdown']['template'], text)
    assert result['diagnostics'] == []
    assert result['records'][-1]['data']['columns']['api-v1.0'] == {'type': 'string'}


@pytest.mark.parametrize('count', [100, 200])
def test_heading_selection_visits_each_heading_once_per_rule(grammar, monkeypatch, count):
    from continuous_assurance.source_layouts import markdown

    original = markdown.DocumentSections
    visits = 0

    class CountedHeadings(list):
        def __iter__(self):
            nonlocal visits
            for heading in super().__iter__():
                visits += 1
                yield heading

    def structure(*args):
        result = original(*args)
        result.headings = CountedHeadings(result.headings)
        return result

    monkeypatch.setattr(markdown, 'DocumentSections', structure)
    result = read_markdown(grammar, '# Root\n' + ''.join(f'## a{i}\n### Evidence\ntext\n' for i in range(count)))
    assert not result['diagnostics']
    assert len(result['records']) == 1 + count * 2
    assert visits <= (1 + count * 2) * (len(grammar['rules']) + 2)


@pytest.mark.parametrize('count', [100, 200])
def test_comment_adjacency_is_scanned_once_for_later_headings(grammar, monkeypatch, count):
    from continuous_assurance.source_markdown import comments

    original = comments._whitespace_end
    scans = 0

    def counted(*args):
        nonlocal scans
        scans += 1
        return original(*args)

    monkeypatch.setattr(comments, '_whitespace_end', counted)
    result = read_markdown(grammar, '<!-- Declaration -->' + '\n' * count + '# Root\n' +
                           ''.join(f'## a{i}\ntext\n' for i in range(count)))
    assert not result['diagnostics'] and len(result['records']) == count + 1
    assert scans == 1
