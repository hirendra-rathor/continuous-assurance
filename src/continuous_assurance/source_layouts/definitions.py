"""Validate directory and Markdown layout contracts before source inspection.

Unknown operations and inconsistent rule references fail as definition errors.
Descriptions are explanatory; only schema-defined operations affect reading.
"""

from __future__ import annotations

import re
from pathlib import Path

from continuous_assurance.contract_validation.schemas import validate_payload, validate_payload_uri
from continuous_assurance.repository_files import checked_path
from continuous_assurance.source_markdown.structure import column_name
from continuous_assurance.yaml_loader import load_trusted_yaml, YamlLoadError


class LayoutDefinitionError(ValueError):
    """An invalid or unsupported definition must not be partly interpreted."""


SECTION_FIELDS = {'heading', 'name', 'level', 'parent', 'body', 'line', 'heading_line'}


def _count_valid(count):
    return count['max'] is None or count['min'] <= count['max']


def _name_pattern(name, variables):
    parts, position, captures = [], 0, set()
    for match in re.finditer(r'\{([a-z][a-z0-9_]*)\}', name):
        if '{' in name[position:match.start()] or '}' in name[position:match.start()]:
            raise LayoutDefinitionError(f'Malformed path variable: {name}')
        variable = match[1]
        if variable not in variables or variable in captures:
            raise LayoutDefinitionError(f'Unknown or repeated path variable: {variable}')
        parts.extend([re.escape(name[position:match.start()]), f'(?P<{variable}>{variables[variable]})'])
        captures.add(variable)
        position = match.end()
    if '{' in name[position:] or '}' in name[position:]:
        raise LayoutDefinitionError(f'Malformed path variable: {name}')
    parts.append(re.escape(name[position:]))
    try:
        return re.compile(''.join(parts))
    except re.error as exc:
        raise LayoutDefinitionError(f'Invalid basename pattern: {name}: {exc}') from exc


def table_variants(read):
    """Return complete normalized header variants; aliases apply as a group."""
    labels = [column_name(column['heading']) for column in read['columns']]
    variants = [labels]
    for aliases in read.get('column_aliases', []):
        normalized = {column_name(key): column_name(value) for key, value in aliases.items()}
        if len(normalized) != len(aliases) or set(normalized) - set(labels):
            raise LayoutDefinitionError('Aliases must name distinct declared columns.')
        variant = [normalized.get(label, label) for label in labels]
        if len(set(variant)) != len(variant) or variant in variants:
            raise LayoutDefinitionError('Ambiguous or duplicate column alias group.')
        variants.append(variant)
    return variants


def _check_values(spec):
    kind = spec['decode']
    for value in spec.get('allowed', []):
        if kind == 'boolean':
            valid = type(value) is bool
        elif kind == 'integer':
            valid = type(value) is int and value >= 0
        else:
            valid = isinstance(value, str) and bool(value.strip())
        if not valid:
            raise LayoutDefinitionError(f'Allowed values must use the decoded {kind} type.')


def _output_fields(read):
    """Validate output declarations and return their scalar and structured fields."""
    if read['kind'] == 'table':
        labels = [column_name(c['heading']) for c in read['columns']]
        fields = [c['field'] for c in read['columns']]
        if len(set(labels)) != len(labels) or len(set(fields)) != len(fields):
            raise LayoutDefinitionError('Ambiguous table columns or output fields.')
        if SECTION_FIELDS.intersection(fields):
            raise LayoutDefinitionError('Section output fields are reserved.')
        if not _count_valid(read['rows']):
            raise LayoutDefinitionError('A row minimum exceeds its maximum.')
        if read['extra_columns'] == 'preserve' and 'extra' in fields:
            raise LayoutDefinitionError('The extra output field is reserved for undeclared columns.')
        table_variants(read)
        match = [column_name(label) for label in read.get('match_columns', [])]
        if len(match) != len(set(match)) or set(match) - set(labels):
            raise LayoutDefinitionError('Table matching must name distinct declared columns.')
        if read.get('tables', {}).get('min') == 0 and not match:
            raise LayoutDefinitionError('An optional table needs match_columns to identify malformed tables.')
        for spec in read['columns']:
            _check_values(spec)
        if read['emit'] == 'section':
            return {'rows': 'structured'}
        return {**{c['field']: c['decode'] for c in read['columns']},
                **({'extra': 'structured'} if read['extra_columns'] == 'preserve' else {})}
    if read['kind'] == 'declaration-comment':
        for group in ('attributes', 'column_attributes'):
            fields = [spec['field'] for spec in read[group].values()]
            reserved = SECTION_FIELDS | {'description', 'columns'} if group == 'attributes' else set()
            if len(fields) != len(set(fields)) or reserved.intersection(fields):
                raise LayoutDefinitionError('Ambiguous or reserved declaration output fields.')
            for spec in read[group].values():
                _check_values(spec)
        return {'description': 'text', 'columns': 'structured',
                **{spec['field']: spec['decode'] for spec in read['attributes'].values()}}
    return {}


def _check_grammar(grammar, entities=None):
    previous = {}
    for rule in grammar['rules']:
        if rule['id'] in previous:
            raise LayoutDefinitionError('Duplicate Markdown rule identity.')
        for dependency in ('within', 'for_each'):
            if rule.get(dependency) and rule[dependency] not in previous:
                raise LayoutDefinitionError(f'Missing earlier rule: {rule[dependency]}')
        if 'within' in rule and 'for_each' in rule:
            raise LayoutDefinitionError('A rule cannot use both within and for_each.')
        select = rule['select']
        if 'title' in select and 'title_from' in select:
            raise LayoutDefinitionError('A heading cannot have two title selectors.')
        if 'title_from' in select:
            if 'for_each' not in rule:
                raise LayoutDefinitionError('title_from requires for_each.')
            if previous[rule['for_each']].get(select['title_from']) not in {'text', 'scalar', 'json-string', 'link'}:
                raise LayoutDefinitionError('title_from must name a declared string output of the earlier rule.')
        if not _count_valid(rule['count']):
            raise LayoutDefinitionError('A heading minimum exceeds its maximum.')
        if entities is not None and rule.get('entity') and rule['entity'] not in entities:
            raise LayoutDefinitionError(f"Undeclared entity: {rule['entity']}")
        fields = _output_fields(rule['read'])
        for field in rule.get('unique_by', []):
            if field not in SECTION_FIELDS and (field not in fields or fields[field] == 'structured'):
                raise LayoutDefinitionError(f'Unknown or nonscalar unique_by field: {field}')
        previous[rule['id']] = fields


def validate_grammar(repository: Path, grammar: dict) -> None:
    """Fail before member reads when a supplied grammar has invalid operations."""
    errors = validate_payload(repository, 'layout-definition', grammar, definition='grammar')
    if errors:
        raise LayoutDefinitionError(str(errors))
    _check_grammar(grammar)


def load_layout(repository: Path, source: Path | dict) -> dict:
    """Validate the layout document and cross-references in its operation graph."""
    try:
        # Layout definitions are trusted executable reader configuration, unlike
        # the documents and package manifests inspected under that definition.
        layout = load_trusted_yaml(source) if isinstance(source, Path) else source
        errors = validate_payload(repository, 'layout-definition', layout)
        if not errors:
            errors = validate_payload_uri(repository, layout['schema'], layout)
        if errors:
            raise LayoutDefinitionError(str(errors))
        if layout['tree']['path'] != '.':
            checked_path(layout['tree']['path'])
        def check_nodes(nodes, ancestors=frozenset()):
            for node in nodes:
                pattern = _name_pattern(node['name'], layout['path_variables'])
                captures = set(pattern.groupindex)
                if ancestors & captures:
                    raise LayoutDefinitionError('A path variable shadows an ancestor capture.')
                if not _count_valid(node['count']):
                    raise LayoutDefinitionError('A minimum exceeds its maximum.')
                if node['role'] not in layout['roles']:
                    raise LayoutDefinitionError(f"Undeclared role: {node['role']}")
                if node.get('entity') and node['entity'] not in layout['entities']:
                    raise LayoutDefinitionError(f"Undeclared entity: {node['entity']}")
                if node['kind'] == 'directory':
                    check_nodes(node['children'], ancestors | captures)
                else:
                    grammar = node['content'].get('grammar')
                    if grammar and grammar != '@facet-profile' and grammar not in layout['markdown']:
                        raise LayoutDefinitionError(f'Unknown Markdown grammar: {grammar}')
        check_nodes(layout['tree']['children'])
        for grammar in layout['markdown'].values():
            _check_grammar(grammar, layout['entities'])
    except LayoutDefinitionError:
        raise
    except (KeyError, TypeError, OSError, ValueError, YamlLoadError, RecursionError) as exc:
        raise LayoutDefinitionError(str(exc)) from exc
    return layout
