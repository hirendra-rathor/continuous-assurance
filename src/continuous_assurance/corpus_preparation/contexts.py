"""Inventory captured context roots before semantic declaration checks.

The context schema locates the declarations used to attribute diagnostics.
Layout and semantic failures must not erase a selected root's contribution to scope.
"""

from dataclasses import dataclass

from ..contract_validation.corpus.context import context_location, read_context, read_system_context
from ..diagnostics import diagnostic, document_location, ordered_diagnostics
from ..repository_files import ToolingConfigurationError
from ..source_layouts import select_layout, LayoutSelectionError, LayoutDefinitionError
from ..source_layouts.results import selection_diagnostic
from ..source_models import FileSelection


@dataclass(frozen=True)
class PreparedContext:
    source: FileSelection
    value: dict
    locations: dict
    layout: dict | None
    members_usable: bool


@dataclass(frozen=True)
class ContextInventory:
    contexts: tuple[PreparedContext, ...]
    diagnostics: tuple[dict, ...]


def read_context_inventory(repository, captures, systems, *, layouts=None):
    """Decode selected captures once, retaining scope despite member failures."""
    systems = tuple(systems)
    if len(systems) > 1:
        return ContextInventory((), (diagnostic(
            "corpus.input-selection-invalid", "Select one model context per operation."
        ),))
    contexts, errors = [], []
    for source in sorted(systems):
        entrypoint = captures.get(source)
        if entrypoint is None:
            errors.append(diagnostic(
                "corpus.context-invalid",
                "The selected system context has no captured text.",
                location=document_location(source),
            ))
            continue
        decoded = read_context(repository, entrypoint)
        value, marks, invalid = decoded
        if invalid:
            errors.extend(invalid)
            continue
        try:
            layout = (layouts or {}).get(source)
            if layout is None:
                layout = select_layout(repository, entrypoint)
        except LayoutSelectionError as exc:
            errors.append(selection_diagnostic(exc, "corpus.context-invalid"))
            locations = {pointer: context_location(source, marks, pointer) for pointer in marks}
            contexts.append(PreparedContext(source, value, locations, None, False))
            continue
        except LayoutDefinitionError as exc:
            raise ToolingConfigurationError(str(exc)) from exc
        value, locations, invalid = read_system_context(
            repository, entrypoint, captures, decoded=decoded, check_identities=False
        )
        errors.extend(invalid)
        contexts.append(PreparedContext(source, value, locations, layout, not invalid))
    return ContextInventory(tuple(contexts), tuple(ordered_diagnostics(errors)))
