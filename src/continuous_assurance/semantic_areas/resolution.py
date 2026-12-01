"""Assemble models, value sets and profiles for definition and corpus consumers.

Readers aggregate independent faults at their owning boundaries. Unusable value
sets or model inventories stop profile binding because its prerequisites fail.
"""

from .model_definitions import dependency_errors, read_model_definition
from .explanations import read_explanation
from .model_layout import area_layout
from ..repository_sources.models import area_layout_conflict
from ..source_layouts import read_document
from .profile_definitions import bind_captured_profile, bind_profile
from .value_sets import project_value_sets


def resolve_model_definition(
    document,
    *,
    tooling_root,
    area_id,
    version,
    area=None,
    documents=None,
    profile=None,
    templates=None,
    shared_document=None,
    shared_names=(),
    shared_inspection=None,
    shared_cache=None,
    model_diagnostics=(),
    inspection=None,
    layout=None,
    dependencies=None,
    explanation=None,
    profile_bindings=None,
    profile_diagnostics=(),
    template_inspections=None,
):
    """Resolve captured bindings or explicit documents after model qualification.

    Caller-supplied model faults join independent inventory faults before
    profile binding. An unusable model must not cause dependent profile errors.
    """
    layout = area_layout(layout or (area.layout if area is not None else None), tooling_root=tooling_root)
    if inspection is None:
        inspection = read_document(layout["markdown"]["model"], document)
    _, explanation_errors = explanation if explanation is not None else read_explanation(document)
    model_diagnostics = [*model_diagnostics, *explanation_errors]
    values, value_errors = project_value_sets(tooling_root, document, area_id, layout=layout, inspection=inspection)
    model, errors = read_model_definition(document, area_id=area_id, version=version, layout=layout, inspection=inspection)
    if dependencies is None and area is not None:
        dependencies = [item["target"] for item in area.definition["dependencies"]]
    if model is not None and dependencies is not None:
        errors.extend(dependency_errors(model, dependencies))
    errors = [*model_diagnostics, *value_errors, *errors]
    if errors:
        return None, values, [*errors, *profile_diagnostics]
    constraints = {record["id"]: tuple(record["values"]) for record in values}
    if templates is not None:
        model, errors = bind_profile(model, profile, templates, value_sets=constraints,
                                     shared_document=shared_document, shared_names=shared_names,
                                     shared_inspection=shared_inspection, shared_cache=shared_cache,
                                     bindings=profile_bindings, input_diagnostics=profile_diagnostics,
                                     template_inspections=template_inspections)
    else:
        model, errors = bind_captured_profile(
            model,
            area,
            documents or {},
            value_sets=constraints,
            shared_cache=shared_cache,
        )
    return model, values, errors


class CapturedDefinitions:
    """Resolve each governing model once from one prepared document set.

    The owner keeps this preparation object local to a build. Readers receive
    the resulting catalog, never this mutable preparation cache.
    """

    def __init__(self, areas, documents, *, tooling_root):
        self.areas = {area.id: area for area in areas}
        self.documents = documents
        self.tooling_root = tooling_root
        self._resolved = {}
        self._shared_profiles = {}
        self._explanations = {}
        self._layout_conflict = area_layout_conflict(
            area.layout["version"] for area in self.areas.values() if area.layout
        )

    def resolve(self, area_id, document):
        """Reuse the resolution of the caller's selected captured document."""
        if self._layout_conflict:
            return None, [], [self._layout_conflict]
        if area_id not in self._resolved:
            area = self.areas[area_id]
            self._resolved[area_id] = resolve_model_definition(
                document, tooling_root=self.tooling_root, area_id=area_id,
                version=area.version, area=area, documents=self.documents,
                shared_cache=self._shared_profiles,
                explanation=self.explanation(area_id, document),
            )
        return self._resolved[area_id]

    def explanation(self, area_id, document):
        """Reuse the same explanatory qualification for catalog and model consumers."""
        if area_id not in self._explanations:
            self._explanations[area_id] = read_explanation(document)
        return self._explanations[area_id]
