"""Execute declarative Markdown selection and decoding rules over shared syntax facts.

The reader extracts located records, not graph meaning. It reuses the
production Markdown tokenizer, source spans, normalization, and adjacent-comment
index. Independent sections aggregate diagnostics; failed tables emit no bad rows.
"""

from __future__ import annotations

import json
import re

from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.source_markdown.normalization import parse_document, document_tokens
from continuous_assurance.source_markdown.parser import markdown_parser
from continuous_assurance.source_markdown.structure import column_name, scalar_cell, structural_name
from .definitions import LayoutDefinitionError, table_variants
from .sections import DocumentSections


def _decode(raw, spec):
    kind = spec['decode']
    value = raw.strip()
    if kind in {'scalar', 'boolean', 'integer'}:
        value = scalar_cell(value)
    if kind == 'json-string':
        tokens = markdown_parser().parseInline(value)[0].children or []
        if len(tokens) != 1 or tokens[0].type != 'code_inline':
            raise ValueError('Expected one code span containing a JSON string.')
        try:
            value = json.loads(tokens[0].content)
        except RecursionError as exc:
            raise ValueError('JSON string decoding exceeds the nesting limit.') from exc
        if not isinstance(value, str) or not value.strip():
            raise ValueError('Expected a nonempty JSON string.')
    elif kind == 'link':
        tokens = markdown_parser().parseInline(value)[0].children or []
        if not tokens or tokens[0].type != 'link_open' or tokens[-1].type != 'link_close' or sum(t.type == 'link_open' for t in tokens) != 1:
            raise ValueError('Expected one Markdown link.')
        value = tokens[0].attrGet('href')
    elif kind == 'boolean':
        if value not in {'true', 'false'}:
            raise ValueError('Expected true or false.')
        value = value == 'true'
    elif kind == 'integer':
        if not re.fullmatch(r'0|[1-9][0-9]*', value):
            raise ValueError('Expected a nonnegative integer.')
        value = int(value)
    elif kind not in {'text', 'scalar'}:
        raise LayoutDefinitionError(f'Unsupported decoder: {kind}')
    if spec.get('required') and value == '':
        raise ValueError('Required value is empty.')
    if 'allowed' in spec and value not in spec['allowed']:
        raise ValueError(f'Value {value!r} is not allowed.')
    return value


def _attributes(raw, definitions):
    unknown = set(raw) - set(definitions)
    if unknown:
        raise ValueError(f'Undeclared attributes: {sorted(unknown)}')
    result = {}
    for key, spec in definitions.items():
        if key in raw:
            result[spec['field']] = _decode(raw[key], spec)
        elif spec.get('required'):
            raise ValueError(f'Missing required attribute: {key}')
    return result


def _comment(raw, read):
    if raw is None:
        raise ValueError('Missing adjacent declaration comment.')
    paragraphs = re.split(r'\n\s*\n', raw.strip())
    first = paragraphs.pop(0).split('\n')
    attribute_start = next((i for i, line in enumerate(first) if re.match(r'[^\s:]+:', line.strip())), len(first))
    description = '\n'.join(first[:attribute_start])
    if not description:
        raise ValueError('A declaration starts with a descriptive paragraph.')
    raw_attributes, columns = {}, {}
    seen = set()
    for line in [*first[attribute_start:], *'\n'.join(paragraphs).splitlines()]:
        if not line.strip():
            continue
        key, separator, value = line.strip().partition(':')
        if not separator or not value.strip() or key in seen:
            raise ValueError('Attributes require unique keys and nonempty values.')
        seen.add(key)
        column = re.fullmatch(r'Column\.([^\s:]+)\.([^\s:.]+)', key)
        if column:
            columns.setdefault(column[1], {})[column[2]] = value.strip()
        else:
            raw_attributes[key] = value.strip()
    result = {'description': description, **_attributes(raw_attributes, read['attributes'])}
    if columns:
        result['columns'] = {key: _attributes(attrs, read['column_attributes']) for key, attrs in columns.items()}
    return result


def read_markdown(grammar: dict, text: str, path: str = 'document.md') -> dict:
    """Extract entity records and stable structural diagnostics using only rules."""
    try:
        document = parse_document(CapturedFile(FileSelection('layout:input', path), text.encode('utf-8')))
    except (ValueError, RecursionError) as exc:
        return {'records': [], 'diagnostics': [
            {'code': 'layout.markdown-invalid', 'path': path, 'line': 1, 'rule': '', 'detail': str(exc)}
        ]}
    return read_document(grammar, document)


def read_document(grammar: dict, document: dict) -> dict:
    """Apply a validated grammar to an existing normalized source document.

    Reuses retained parser syntax when available. Results are structural records,
    not qualified domain declarations; consumers must inspect diagnostics and
    apply the governing Semantic Area's checks before compilation.
    """
    result = {'records': [], 'sections': [], 'diagnostics': []}
    path = document['source']['path']
    tokens = document_tokens(document)
    structure = DocumentSections(document, tokens)
    headings, comments = structure.headings, structure.comments
    matched_by_rule, records_by_rule, consumed = {}, {}, {}

    def error(code, line, rule, detail):
        result['diagnostics'].append({'code': code, 'path': path, 'line': line, 'rule': rule, 'detail': detail})

    def check_count(actual, count, line, rule):
        if actual < count['min'] or (count['max'] is not None and actual > count['max']):
            error('layout.count-invalid', line, rule, f'Found {actual}; expected {count}.')

    def section(heading):
        return structure.sections[heading['id']]

    def table_records(heading, read, rule):
        owned = structure.tables.get(heading['id'], [])
        canonical = [column_name(c['heading']) for c in read['columns']]
        variants = table_variants(read)
        matching = [canonical.index(column_name(label)) for label in read.get('match_columns', [])]
        required = [i for i, spec in enumerate(read['columns']) if spec['required']]
        candidates = [table for table in owned if any(
            {variant[i] for i in (matching or required)} <= {column_name(c['text']) for c in table['columns']}
            for variant in variants)]
        line = heading['span']['start']['line']
        limits = read.get('tables', {'min': 1, 'max': 1})
        if not limits['min'] <= len(candidates) <= limits['max'] or (read['other_tables'] == 'reject' and len(owned) != len(candidates)):
            error('layout.table-invalid', line, rule, f'Expected {limits} matching direct tables.')
            return []
        if not candidates:
            return []
        table = candidates[0]
        labels = [column_name(c['text']) for c in table['columns']]
        accepted = [variant for variant in variants if {variant[i] for i in required} <= set(labels)
                    and (read['extra_columns'] == 'preserve' or not set(labels) - set(variant))]
        if len(set(labels)) != len(labels) or len(accepted) != 1:
            error('layout.table-invalid', line, rule, 'Missing, duplicate, undeclared, or mixed alias columns.')
            return []
        expected = accepted[0]
        if read['column_order'] == 'declared' and [c for c in labels if c in expected] != [c for c in expected if c in labels]:
            error('layout.table-invalid', line, rule, 'Columns are not in declared order.')
            return []
        check_count(len(table['rows']), read['rows'], line, rule)
        records = []
        for row in table['rows']:
            field, span = None, row['span']
            try:
                if len(row['cells']) != len(labels):
                    raise ValueError('Row width differs from its header.')
                values = {}
                for spec, label in zip(read['columns'], expected, strict=True):
                    if label in labels:
                        field = spec['field']
                        span = row['cells'][labels.index(label)]['span']
                        values[spec['field']] = _decode(row['cells'][labels.index(label)]['text'], spec)
                if read['extra_columns'] == 'preserve':
                    values['extra'] = {label: row['cells'][i]['text'] for i, label in enumerate(labels) if label not in expected}
                spans = {spec['field']: row['cells'][labels.index(label)]['span']
                         for spec, label in zip(read['columns'], expected, strict=True) if label in labels}
                records.append({**section(heading), 'line': row['span']['start']['line'],
                                'span': row['span'], 'field_spans': spans, 'data': values})
            except LayoutDefinitionError:
                raise
            except ValueError as exc:
                error('layout.value-invalid', row['span']['start']['line'], rule, str(exc))
                result['diagnostics'][-1].update(field=field, span=span)
        if read['emit'] == 'section':
            return [{**section(heading), 'data': {'rows': [r['data'] for r in records]},
                     'row_spans': [r['span'] for r in records]}]
        return records

    for rule in grammar['rules']:
        identity = rule['id']
        selected, emitted = [], []
        if 'within' in rule:
            scopes = [(heading, {}) for heading in matched_by_rule[rule['within']]]
            owners = {heading['id'] for heading, _ in scopes}
        elif 'for_each' in rule:
            scopes = [(None, record) for record in records_by_rule[rule['for_each']]]
        else:
            scopes = [(None, {})]
        # Assign nearest owners and normalized names once per rule. Heading
        # ancestry has at most six levels; no owner rescans the document.
        select = rule['select']
        excluded = {structural_name(v) for v in select.get('exclude', [])}
        by_owner, by_title = {}, {}
        for heading in headings:
            name = structure.sections[heading['id']]['name']
            if heading['level'] not in select['levels'] or name in excluded:
                continue
            owner_id = (next((a for a in reversed(structure.ancestors[heading['id']])
                              if a in owners), None) if 'within' in rule else None)
            by_owner.setdefault(owner_id, []).append(heading)
            by_title.setdefault((owner_id, name), []).append(heading)
        for owner, context in scopes:
            title = select.get('title')
            if 'title_from' in select:
                title = context['data'].get(select['title_from'])
                if not isinstance(title, str):
                    error('layout.selector-invalid', context['line'], identity, 'Source record lacks the selected heading name.')
                    continue
            owner_id = owner['id'] if owner is not None else None
            matches = (by_owner.get(owner_id, ()) if title is None else
                       by_title.get((owner_id, structural_name(title)), ()))
            check_count(len(matches), rule['count'], owner['span']['start']['line'] if owner else context.get('line', 1), identity)
            for heading in matches:
                if heading['id'] in consumed:
                    previous_rule, previous_line = consumed[heading['id']]
                    if previous_rule == identity and 'for_each' in rule:
                        error('layout.binding-ambiguous', context['line'], identity,
                              f"Rows {previous_line} and {context['line']} select the same heading at line {heading['span']['start']['line']}.")
                    else:
                        error('layout.ambiguous-heading', heading['span']['start']['line'], identity, 'Several rules select this heading.')
                    continue
                consumed[heading['id']] = (identity, context.get('line'))
                selected.append(heading)
                result['sections'].append({**section(heading), 'rule': identity, 'entity': rule.get('entity')})
                read = rule['read']
                if read['kind'] == 'table':
                    values = table_records(heading, read, identity)
                elif read['kind'] == 'declaration-comment':
                    try:
                        values = [{**section(heading), 'data': _comment(comments.get(heading['id']), read)}]
                    except LayoutDefinitionError:
                        raise
                    except ValueError as exc:
                        error('layout.declaration-invalid', heading['span']['start']['line'], identity, str(exc))
                        values = []
                else:
                    values = [{**section(heading), 'data': {}}]
                if 'for_each' in rule:
                    for value in values:
                        value['binding'] = {'rule': rule['for_each'], 'line': context['line']}
                emitted.extend(values)
        seen, usable = set(), []
        for record in emitted:
            if rule.get('unique_by'):
                key = tuple(record['data'].get(field, record.get(field)) for field in rule['unique_by'])
                # Structured values are not usable record keys.
                try:
                    duplicate = key in seen
                    seen.add(key)
                except TypeError:
                    duplicate = True
                if duplicate or any(value is None for value in key):
                    error('layout.identity-invalid', record['line'], identity, 'Record key is missing, duplicated, or not scalar.')
                    key_field = rule['unique_by'][0] if len(rule['unique_by']) == 1 else None
                    result['diagnostics'][-1]['span'] = record.get('field_spans', {}).get(key_field, record['span'])
                    continue
            if rule.get('entity'):
                result['records'].append({**record, 'path': path, 'rule': identity, 'entity': rule['entity']})
            usable.append(record)
        matched_by_rule[identity], records_by_rule[identity] = selected, usable
    restricted = {heading['id']: rule['id'] for rule in grammar['rules']
                  if rule.get('unmatched_descendants') == 'reject' for heading in matched_by_rule[rule['id']]}
    for heading in headings:
        if heading['id'] not in consumed:
            owner = next((a for a in reversed(structure.ancestors[heading['id']]) if a in restricted), None)
            if grammar['unmatched_headings'] == 'reject' or owner is not None:
                error('layout.heading-unmatched', heading['span']['start']['line'], restricted.get(owner, ''), 'No structural rule selects this heading.')
    return result
