"""Index document-level structure and raw section bodies for layout extraction.

Quoted and list-local headings remain prose. Source offsets preserve the
parser's line model and original line endings; rows share immutable body text.
"""

from continuous_assurance.source_markdown.comments import declaration_blocks
from continuous_assurance.source_markdown.headings import document_headings
from continuous_assurance.source_markdown.normalization import document_collections, document_source
from continuous_assurance.source_markdown.structure import structural_name


class DocumentSections:
    def __init__(self, document, tokens):
        self.headings = document_headings(document, tokens=tokens)
        blocks = declaration_blocks(document, self.headings, tokens)
        self.comments = {key: block['text'] for key, block in blocks.items()}
        source = document_source(document)
        self.ancestors, self.sections, self.tables = {}, {}, {}
        stack = []
        for index, heading in enumerate(self.headings):
            while stack and stack[-1]['level'] >= heading['level']:
                stack.pop()
            self.ancestors[heading['id']] = tuple(item['id'] for item in stack)
            start = source.raw_offset(heading['span']['end'])
            end = len(document['text'])
            if index + 1 < len(self.headings):
                following = self.headings[index + 1]
                end = blocks[following['id']]['start'] if following['id'] in blocks else source.raw_offset(following['span']['start'])
            self.sections[heading['id']] = {
                'heading': heading['text'], 'name': structural_name(heading['text']),
                'span': heading['span'], 'heading_id': heading['id'],
                'level': heading['level'], 'line': heading['span']['start']['line'],
                'heading_line': heading['span']['start']['line'],
                'parent': stack[-1]['span']['start']['line'] if stack else None,
                'body': document['text'][start:max(start, end)].strip(),
            }
            stack.append(heading)
        for fact in document_collections(document, tokens=tokens, source=source):
            if fact['kind'] == 'table' and fact['heading_path']:
                self.tables.setdefault(fact['heading_path'][-1], []).append(fact)
