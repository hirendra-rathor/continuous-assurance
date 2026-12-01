"""Decode caller-supplied source facts through the checked declaration boundary."""

from .source_checks import prepare_sources


def decode_corpus(repository, payload, *, corpus_files=None, area_models=None,
                  area_bindings=None, definitions=None, context_layouts=None):
    result = prepare_sources(
        repository, payload, corpus_files=corpus_files, area_models=area_models,
        area_bindings=area_bindings, definitions=definitions, context_layouts=context_layouts,
    )
    return list(result.declarations), list(result.diagnostics)
