"""Run selected production stages against retained, read-only corpus inputs."""

from collections import Counter
from contextlib import ExitStack
from dataclasses import replace
import json
from math import isfinite
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from continuous_assurance.contract_validation import policy_runtime
from continuous_assurance.contract_validation.policy_capabilities import deterministic_capabilities
from continuous_assurance.corpus_compiler import compilation_selection
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.corpus_snapshots import build, preparation
from continuous_assurance.corpus_snapshots.models import GRAPH_RECORDS
from continuous_assurance.corpus_snapshots.availability import _closure, _graph_scope
from continuous_assurance.corpus_sources import load_sources
from continuous_assurance.graph_access import GraphAccess
from continuous_assurance.integrity_engine import integrity_selection, validation_result

from .measure import BudgetExpired, Recorder, deadline


# Prerequisites are explicit: asking for a stage never starts an expensive parent.
DEPENDENCIES = {
    "workspace": (), "capture": ("workspace",), "parse": ("capture",),
    "policies": ("capture",), "prepare": ("parse",), "compile": ("prepare",),
    "source": ("compile", "policies"), "graph": ("compile", "policies"),
    "availability": ("source", "graph"), "snapshot": ("availability",),
    "access": ("snapshot",),
}


class TimingSession:
    def __init__(self, *, source_root, tooling_root, emit, files=None, modeler_root=None):
        self.source_root = source_root
        self.modeler_root = modeler_root
        self.tooling = tooling_root
        self.files = files
        self.values = {}
        self.recorder = Recorder(emit)
        self.emit = emit

    def require(self, *names):
        missing = [name for name in names if name not in self.values]
        if missing:
            raise ValueError("Run these prerequisite stages first: " + ", ".join(missing))

    def invalidate(self, name):
        removed = {name}
        while True:
            next_removed = removed | {key for key, deps in DEPENDENCIES.items() if removed.intersection(deps)}
            if next_removed == removed:
                break
            removed = next_removed
        for key in removed:
            self.values.pop(key, None)

    def run(self, name, seconds=20):
        if name not in DEPENDENCIES:
            raise ValueError(f"Unknown stage: {name}")
        self.require(*DEPENDENCIES[name])
        self.invalidate(name)
        with deadline(seconds), self.recorder.policies():
            value = self.recorder.call(name, lambda: getattr(self, "_" + name)())
        self.values[name] = value
        self.emit(dict(event="summary", stage=name, **self.summary(name)))
        return value

    def batch(self, names, *, seconds=20, budget=120):
        if not all(isfinite(value) and value > 0 for value in (seconds, budget)):
            raise ValueError("Stage and batch budgets must be finite positive seconds.")
        started = perf_counter()
        for name in names:
            remaining = budget - (perf_counter() - started)
            if remaining <= 0:
                raise BudgetExpired("Batch budget exhausted.")
            self.run(name, min(seconds, remaining))

    def _workspace(self):
        workspace = WorkspaceSelection.load(self.source_root, tooling_root=self.tooling,
                                            modeler_root=self.modeler_root)
        selection = workspace.capture(())
        if self.files is not None:
            selection = replace(selection, repositories=tuple(
                replace(repo, files=self.files) for repo in selection.repositories))
        self.selection = compilation_selection(integrity_selection(selection))
        return workspace

    def _capture(self):
        return load_sources(self.selection, tooling_root=self.tooling)

    def _parse(self):
        return preparation.parse_sources(self.values["capture"])

    def _policies(self):
        return build.prepare_policies(self.values["capture"], tooling_root=self.tooling)

    def _prepare(self):
        facts, diagnostics = self.values["parse"]
        return preparation.prepare_corpus(self.values["capture"], facts, diagnostics=diagnostics, tooling_root=self.tooling)

    def _compile(self):
        return preparation.compile_sources(self.values["prepare"], tooling_root=self.tooling)

    def scope(self):
        return {"perspectives": sorted(self.values["compile"].scope_index.perspectives),
                "files": [item.binding() for item in sorted(self.values["capture"].corpus_files)]}

    def _source(self):
        return build.evaluate_source(self.values["prepare"], self.values["policies"],
                                     scope=self.scope(), tooling_root=self.tooling)

    def _graph(self):
        return build.evaluate_graph(self.values["compile"].graph_facts, self.values["policies"],
                                    scope=self.scope(), tooling_root=self.tooling)

    def _availability(self):
        compiled = self.values["compile"]
        report = validation_result(self.values["source"], self.values["graph"],
                                   compilation_complete=bool(compiled.graph_facts and compiled.graph_facts["complete"]),
                                   diagnostics=compiled.diagnostics)
        return build.scope_availability(compiled, self.values["source"], self.values["graph"],
                                        self.values["policies"], report, tooling_root=self.tooling)

    def _snapshot(self):
        # Reuse the production assembler and real completed evidence. Only the
        # already measured stages are replaced; qualification still executes.
        retained = (
            (preparation, {"parse_sources": "parse", "prepare_corpus": "prepare", "compile_sources": "compile"}),
            (build, {"prepare_policies": "policies", "evaluate_source": "source", "evaluate_graph": "graph",
                     "scope_availability": "availability"}),
        )
        with ExitStack() as stack:
            for module, functions in retained:
                for function, stage in functions.items():
                    stack.enter_context(patch.object(module, function, return_value=self.values[stage]))
            return build.build_loaded_sources(self.values["capture"], tooling_root=self.tooling)

    def _access(self):
        snapshot = self.values["snapshot"].snapshot
        if snapshot is None:
            raise ValueError("The completed evidence did not qualify a queryable snapshot.")
        graph = GraphAccess(snapshot, tooling_root=self.tooling)
        return self.values["workspace"].bind(snapshot, graph, ())

    def policy_input(self, entrypoint, perspective=None):
        self.require("policies")
        matches = [(bundle, binding) for bundle in self.values["policies"].bundles
                   for binding in bundle.bindings if binding.entrypoint == entrypoint]
        if len(matches) != 1:
            raise ValueError("Select one declared entrypoint from the policies summary.")
        bundle, binding = matches[0]
        self.require("compile" if bundle.phase == "graph" else "parse")
        facts = self.values["compile"].graph_facts if bundle.phase == "graph" else self.values["parse"][0]
        if facts is None:
            raise ValueError("Compilation did not produce graph facts.")
        if perspective:
            if bundle.phase != "graph":
                raise ValueError("Perspective probes require a graph policy.")
            index = self.values["compile"].scope_index
            if perspective not in index.perspectives:
                raise ValueError(f"Unknown Perspective: {perspective}")
            closure = _closure(perspective, index.perspectives)
            scopes = {item.perspective: item for item in self.values["compile"].scopes}
            if any(identity not in scopes or not scopes[identity].complete for identity in closure):
                raise ValueError("Compile the Perspective and its dependency scopes completely before a scoped policy probe.")
            facts = _graph_scope(facts, closure, index)
        return replace(bundle, bindings=(binding,)), facts

    def policy(self, entrypoint, *, seconds=35, perspective=None):
        # Scope construction is setup; it does not run the policy or alter the
        # full phase evidence used by availability/snapshot qualification.
        with deadline(seconds), self.recorder.policies():
            bundle, facts = self.recorder.call("policy-input", lambda: self.policy_input(entrypoint, perspective))
            result = self.recorder.call("policy", lambda: policy_runtime.evaluate_bundle(self.tooling, bundle, facts),
                                        entrypoint=entrypoint, perspective=perspective,
                                        records={key: len(facts[key]) for key in GRAPH_RECORDS if key in facts})
        self.emit(dict(event="policy-result", entrypoint=entrypoint, completed=result.completed,
                       blocked=result.blocked, diagnostics=result.diagnostics))
        return result

    def export_policy(self, entrypoint, directory, perspective=None):
        """Write replay inputs explicitly, outside policy measurement intervals."""
        bundle, facts = self.policy_input(entrypoint, perspective)
        opa = policy_runtime.opa_executable(policy_runtime._configured_opa.get())
        capabilities = deterministic_capabilities(opa)
        directory = Path(directory).resolve()
        directory.mkdir(parents=True, exist_ok=False)
        (directory / "input.json").write_text(json.dumps(facts))
        (directory / "capabilities.json").write_text(json.dumps(capabilities))
        command = [opa, "eval", "--input", str(directory / "input.json"), "--format=json",
                   "--strict-builtin-errors", "--capabilities", str(directory / "capabilities.json")]
        for i, module in enumerate(bundle.modules):
            path = directory / f"module-{i}.rego"
            path.write_bytes(module.content)
            command.extend(["--data", str(path)])
        command.append(entrypoint)
        (directory / "replay.json").write_text(json.dumps({"command": command, "perspective": perspective,
            "modules": [module.source.binding() for module in bundle.modules]}, indent=2) + "\n")
        self.emit(dict(event="export", directory=str(directory), entrypoint=entrypoint))

    def summary(self, name):
        value = self.values[name]
        if name == "workspace":
            return dict(selection=value.context, repository_ids=list(value.repository_ids))
        if name == "capture":
            return dict(files=len(value.files), documents=len(value.documents), corpus_files=len(value.corpus_files),
                        bytes=sum(len(item.content) for item in value.files),
                        roles=dict(Counter(role for item in value.files for role in item.roles)),
                        diagnostics=value.diagnostics, areas=[{"id": area.id, "version": area.version} for area in value.areas])
        if name == "parse":
            return dict(documents=len(value[0]["documents"]), complete=value[0]["complete"], diagnostics=value[1])
        if name == "policies":
            return dict(entrypoints=[binding.entrypoint for bundle in value.bundles for binding in bundle.bindings],
                        diagnostics=value.diagnostics)
        if name == "prepare":
            return dict(usable=value.usable, declarations=len(value.declarations.declarations),
                        diagnostics=value.diagnostics)
        if name == "compile":
            return dict(records=None if value.graph_facts is None else
                        {key: len(value.graph_facts[key]) for key in GRAPH_RECORDS},
                        complete=bool(value.graph_facts and value.graph_facts["complete"]), diagnostics=value.diagnostics)
        if name in {"source", "graph"}:
            return dict(completed=value.completed, blocked=value.blocked, diagnostics=value.diagnostics)
        if name == "availability":
            return dict(perspectives=[{"perspective": item.perspective, "available": item.available} for item in value])
        if name == "snapshot":
            return dict(snapshot=value.snapshot is not None, validation=value.validation_result["outcome"])
        return dict(ready=True)
