"""Assemble parsed documents and corpus metadata into the source-fact exchange."""

from continuous_assurance.contract_validation.schema_uris import schema_id

from ..corpus_sources.models import LoadedSources
from ..diagnostics import diagnostic, ordered_diagnostics
from ..source_markdown import parse_document
from ..source_markdown.parser import parse_error_location

SOURCE_SCHEMA = schema_id("source-facts")


def parse_sources(loaded: LoadedSources) -> tuple[dict, list[dict]]:
    documents, metadata, errors = [], [], list(loaded.diagnostics)
    complete = loaded.complete
    for captured in loaded.documents:
        try:
            # The exchange owns plain JSON values. Definition readers can keep
            # ParsedDocument's local indexes, but corpus copies must not carry
            # parser tokens or position tables across this boundary.
            documents.append(dict(parse_document(captured)))
        except (UnicodeDecodeError, ValueError, RecursionError) as exc:
            complete = False
            code = "corpus.markdown-unusable"
            message = f"Cannot parse {captured.source.repository}:{captured.source.path}: {str(exc)[:512]}"
            errors.append(diagnostic(code, message, location=parse_error_location(captured.source, exc)))
    for captured in loaded.files:
        if captured.source not in loaded.systems and not captured.roles & {"model-source", "source-references"}:
            continue
        try:
            metadata.append(
                {
                    "source": captured.source.binding(),
                    "text": captured.content.decode("utf-8"),
                }
            )
        except UnicodeDecodeError as exc:
            complete = False
            errors.append(
                diagnostic(
                    "corpus.context-invalid",
                    f"Cannot decode {captured.source.path}: {exc}",
                    location={
                        **captured.source.binding(),
                        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}},
                    },
                )
            )
    return {
        "schema": SOURCE_SCHEMA,
        "inputs": loaded.inputs,
        "complete": complete,
        "documents": documents,
        "metadata": metadata,
    }, ordered_diagnostics(errors)
