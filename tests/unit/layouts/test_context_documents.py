"""Schema unit tests for current Corpus Layout document membership.

Supporting reading assets live outside the model's Perspective directories.
"""

import pytest
from tools.yaml_loader import load_yaml

from continuous_assurance.contract_validation.schemas import validate_payload


pytestmark = pytest.mark.contract


@pytest.mark.parametrize('documents', [[], [{'path': 'README.md', 'role': 'navigation'}],
                                        [{'path': 'architecture/overview.md', 'role': 'supporting'}]])
def test_context_documents_match_selected_layout_positions(repository, documents):
    context = load_yaml(repository / 'contracts/continuous-assurance/examples/model-workspace/context.yaml')
    context['documents'] = documents
    faults = validate_payload(repository, 'corpus-context', context)
    assert [(f['code'], f['pointer']) for f in faults] == (
        [('corpus.schema-invalid', '/documents')] if documents else [])
