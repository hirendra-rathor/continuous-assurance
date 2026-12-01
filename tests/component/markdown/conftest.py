"""Provide parsed source facts for the Markdown reader and decoder component tests."""

import pytest

from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.corpus_sources import LoadedSources
from continuous_assurance.corpus_markdown import parse_sources


@pytest.fixture
def source_facts_from_text():
    def read(text, path="example.md"):
        files = (
            CapturedFile(FileSelection("repo:example", path), text.encode("utf-8")),
        )
        loaded = LoadedSources((("repo:example", "a" * 40),), files, (), (), ())
        payload, errors = parse_sources(loaded)
        assert errors == []
        return payload

    return read
