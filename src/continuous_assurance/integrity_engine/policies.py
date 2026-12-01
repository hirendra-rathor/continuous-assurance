"""Bind captured tooling and Semantic Area policies without rereading their files."""

from collections import Counter
from dataclasses import replace
from pathlib import Path

from ..contract_validation.policy_runtime import (
    PolicyBinding,
    PolicyBundle,
)
from ..contract_validation.schemas import validate_payload
from ..corpus_sources import LoadedSources, SourceSelection
from ..repository_files import software_release
from ..diagnostics import diagnostic, ordered_diagnostics
from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes
from .models import PolicyPlan
from ..contract_validation.policy_contract import qualify_bindings


def integrity_selection(selection: SourceSelection) -> SourceSelection:
    """Request shared policies before the loader fixes the compilation input set."""
    return replace(selection, include_integrity_policies=True)


def prepare_policies(loaded: LoadedSources, *, tooling_root: Path) -> PolicyPlan:
    """Keep usable phases after independent binding failures; never select a release.

    The loader owns source acquisition. Here the decoded definitions must agree
    with their captured manifests, and each module must have a captured binding.
    """
    errors = list(loaded.diagnostics)
    blocked, bundles = [], []
    if not loaded.complete:
        blocked.extend((phase, "source-loading") for phase in ("source", "graph"))
    captures = {item.source: item for item in loaded.files}

    def reject(message, phases=("source", "graph"), subject=None):
        manifests = {
            area.id: area.manifest
            for area in loaded.areas
        }
        origin = manifests.get(subject)
        if origin is None and loaded.policy_suite is not None:
            origin = loaded.policy_suite.manifest
        location = (
            None
            if origin is None
            else {
                **origin.binding(),
                "span": {
                    "start": {"line": 1, "column": 1},
                    "end": {"line": 1, "column": 1},
                },
            }
        )
        errors.append(
            diagnostic(
                "corpus.policy-selection-invalid",
                message,
                subject=subject if subject and ":" in subject else None,
                location=location,
            )
        )
        blocked.extend((phase, subject or "policy-selection") for phase in phases)

    def result():
        return PolicyPlan(
            loaded.inputs,
            tuple(bundles),
            loaded.files,
            loaded.corpus_files,
            tuple(ordered_diagnostics(errors)),
            tuple(sorted(set(blocked))),
            tuple(
                (area.id, area.model) for area in loaded.areas if area.model is not None
            ),
            loaded.areas,
        )

    if len(captures) != len(loaded.files):
        reject(
            "Each policy source requires one captured file; duplicate captures are ambiguous."
        )
        return result()

    def definition(source, expected, schema, subject=None):
        captured = captures.get(source)
        if captured is None:
            reject("The policy manifest has no captured bytes.", subject=subject)
            return None
        try:
            value = load_yaml_bytes(captured.content)
        except (ValueError, TypeError, RecursionError, YamlLoadError):
            reject("The captured policy manifest cannot be decoded.", subject=subject)
            return None
        faults = validate_payload(tooling_root, schema, value)
        if faults or value != expected:
            reject(
                "The resolved policy definition must agree with a usable captured manifest.",
                subject=subject,
            )
            return None
        return value

    def modules(names, members, phase, owner):
        sources = [members.get(name) for name in names]
        if any(source not in captures for source in sources):
            reject(
                "A required policy module has no captured member binding.",
                (phase,),
                owner,
            )
            return None
        # Two named modules resolving to one file is ambiguous rather than a
        # way to silently replace one policy. Shared dependencies are deduped by name.
        if len(set(sources)) != len(sources):
            reject(
                "Distinct policy module names resolve to the same captured file.",
                (phase,),
                owner,
            )
            return None
        return tuple(captures[source] for source in sorted(sources))

    def append_bundle(bundle):
        accepted, faults, failed = qualify_bindings(
            tooling_root, bundle, code="corpus.policy-selection-invalid"
        )
        errors.extend(faults)
        if failed:
            # Invalid metadata leaves this area's coverage partial, while its
            # usable bindings still run. Shared checks keep their own identity.
            blocked.extend((bundle.phase, name) for name in (
                ("area:" + bundle.owner,) if bundle.owner != "corpus" else failed
            ))
        if accepted:
            bundles.append(replace(bundle, bindings=accepted))

    suite = loaded.policy_suite
    if suite is None:
        reject(
            "Select the shared integrity policy suite before loading and parsing sources."
        )
        return result()
    shared = definition(suite.manifest, suite.definition, "policy-suite")
    if shared is None:
        return result()
    shared_members = dict(suite.members)
    seen = set()
    for index, check in enumerate(shared["checks"]):
        phase, entrypoint = check["phase"], check["entrypoint"]
        if (phase, entrypoint) in seen:
            reject(f"The shared policy suite repeats {entrypoint}.", (phase,))
            continue
        seen.add((phase, entrypoint))
        required = sorted({check["path"], *check["dependencies"]})
        captured = modules(required, shared_members, phase, "corpus")
        if captured is not None:
            append_bundle(
                PolicyBundle(
                    "corpus",
                    software_release(),
                    phase,
                    captured,
                    (PolicyBinding(entrypoint, shared_members[check["path"]],
                                   tuple(check["prerequisite_codes"]),
                                   tuple(check.get("requires_checks", ())), f"/checks/{index}"),),
                    origin=suite.manifest,
                )
            )

    counts = Counter(area.id for area in loaded.areas)
    for area in loaded.areas:
        if counts[area.id] != 1:
            reject("Select one governing release per Semantic Area.", subject=area.id)
            continue
        manifest = definition(
            area.manifest,
            area.definition,
            "semantic-area",
            area.id,
        )
        if manifest is None:
            continue
        if manifest["id"] != area.id or manifest["version"] != area.version:
            reject(
                "The area identity and release must agree with the captured manifest.",
                subject=area.id,
            )
            continue
        members = dict(area.members)
        for phase in ("source", "graph"):
            checks = [(index, item) for index, item in enumerate(manifest["policies"]) if item["phase"] == phase]
            if not checks:
                continue
            captured = modules(
                sorted({c["path"] for _, c in checks}), members, phase, area.id
            )
            libraries = modules(shared["libraries"], shared_members, phase, area.id)
            if captured is None or libraries is None:
                continue
            append_bundle(
                PolicyBundle(
                    area.id.removeprefix("area:"),
                    area.version,
                    phase,
                    tuple(
                        sorted((*captured, *libraries), key=lambda item: item.source)
                    ),
                    tuple(
                        PolicyBinding(c["entrypoint"], members[c["path"]],
                                      tuple(c.get("prerequisite_codes", ())),
                                      tuple(c.get("requires_checks", ())), f"/policies/{index}")
                        for index, c in checks
                    ),
                    origin=area.manifest,
                )
            )
    return result()
