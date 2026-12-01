"""Validate the worked corpus and dependency contrasts through real compilation.

Populated example Facets and complete context files are copied into disposable
Git repositories; the shared compiler and real Rego policies decide validity.
"""

import shutil

import pytest

from continuous_assurance.corpus_validation import validate_corpus


@pytest.mark.parametrize("context, expected_code", [
    ("corpus-context.yaml", None),
    ("rejected/mismatched-area-version.yaml", "corpus.context-invalid"),
    ("rejected/unknown-dependency-target.yaml", "corpus.reference-unresolved"),
])
def test_worked_corpus_contexts(validation_inputs, repository, context, expected_code):
    inputs = validation_inputs
    shutil.copyfile(repository / "contracts/continuous-assurance/examples/corpus" / context,
                    inputs.corpus / "corpus-context.yaml")
    if inputs.git("status", "--porcelain"):
        inputs.commit()
    report = validate_corpus(inputs.selection, tooling_root=inputs.tooling)
    if expected_code is None:
        assert report["outcome"] == "pass", report
        assert report["coverage"] == "complete"
    else:
        assert report["outcome"] == "fail", report
        findings = [item for item in report["diagnostics"] if item["code"] == expected_code]
        assert findings, report
        assert any(item["location"]["path"] == "corpus-context.yaml" for item in findings)
