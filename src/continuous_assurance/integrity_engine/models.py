"""Captured policy selection and validation-phase results shared with callers."""

from copy import deepcopy
from dataclasses import dataclass

from ..contract_validation.policy_runtime import PolicyBundle
from ..source_models import CapturedFile, FileSelection
from ..repository_sources.models import ResolvedArea


@dataclass(frozen=True)
class PolicyPlan:
    inputs: dict
    bundles: tuple[PolicyBundle, ...]
    captures: tuple[CapturedFile, ...]
    corpus_files: tuple[FileSelection, ...]
    diagnostics: tuple[dict, ...] = ()
    blocked: tuple[tuple[str, str], ...] = ()
    area_models: tuple[tuple[str, FileSelection], ...] = ()
    areas: tuple[ResolvedArea, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "inputs", deepcopy(self.inputs))
        object.__setattr__(self, "areas", deepcopy(self.areas))


@dataclass(frozen=True)
class PhaseResult:
    phase: str
    inputs: dict
    scope: dict
    diagnostics: tuple[dict, ...]
    completed: tuple[str, ...]
    blocked: tuple[str, ...]

    def __post_init__(self):
        for field in ("inputs", "scope", "diagnostics"):
            object.__setattr__(self, field, deepcopy(getattr(self, field)))

    @property
    def complete(self) -> bool:
        return not self.blocked
