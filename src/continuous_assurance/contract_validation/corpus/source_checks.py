"""Check caller-supplied facts before preparing structural declarations."""

from pathlib import Path

from ...corpus_preparation.declarations import PreparedSources, prepare_checked_sources
from ...source_models import FileSelection
from . import source_facts


def prepare_sources(
    repository: Path,
    payload: dict,
    *,
    corpus_files: tuple[FileSelection, ...] | None = None,
    area_models: dict[str, FileSelection] | None = None,
    area_bindings: dict | None = None,
    definitions=None,
    context_layouts=None,
) -> PreparedSources:
    errors = source_facts.validate_source_facts(repository, payload)
    if errors:
        return PreparedSources((), tuple(errors), False, False)
    return prepare_checked_sources(
        repository,
        payload,
        corpus_files=corpus_files,
        area_models=area_models,
        area_bindings=area_bindings,
        definitions=definitions,
        context_layouts=context_layouts,
    )


def check_sources(
    repository: Path,
    payload: dict,
    *,
    corpus_files: tuple[FileSelection, ...] | None = None,
    area_models: dict[str, FileSelection] | None = None,
    area_bindings: dict | None = None,
) -> list[dict]:
    return list(
        prepare_sources(
            repository,
            payload,
            corpus_files=corpus_files,
            area_models=area_models,
            area_bindings=area_bindings,
        ).diagnostics
    )
