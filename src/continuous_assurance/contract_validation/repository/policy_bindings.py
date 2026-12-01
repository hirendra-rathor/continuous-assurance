"""Check captured phase modules and each independently qualified decision."""

from __future__ import annotations

from collections.abc import Sequence
import json
import os
from pathlib import Path, PurePosixPath

from ...private_workspace import private_directory
from ...repository_files import InputError, ToolingConfigurationError, ToolingFiles, TOOLING_REPOSITORY
from ...source_models import CapturedFile, FileSelection
from ...yaml_loader import YamlLoadError, load_yaml_bytes
from ..policy_capabilities import deterministic_capabilities
from ..policy_contract import PolicyBinding, PolicyBundle, entrypoint_is_valid, qualify_bindings
from ..policy_process import PolicyResourceError, policy_execution_scope, run_policy
from ..policy_executable import PolicyEvaluatorError, opa_executable
from ..policy_diagnostics import failure_message
from ..schemas import diagnostic, validate_payload


POLICY_ROOT = "contracts/continuous-assurance/validation-policy"


def shared_policy_modules(repository: Path) -> list[Path]:
    """Select only libraries declared by the installed shared policy suite."""
    files = ToolingFiles(repository)
    try:
        _, content, _ = files.read(f"{POLICY_ROOT}/manifest.yaml")
        manifest = load_yaml_bytes(content)
        errors = validate_payload(repository, "policy-suite", manifest)
        if errors:
            raise ToolingConfigurationError("The installed shared policy suite is invalid.")
        selected = []
        for member in manifest["libraries"]:
            resolved, kind, _ = files.entry_info(f"{POLICY_ROOT}/{member}")
            if kind != "file" or not PurePosixPath(resolved).is_relative_to(POLICY_ROOT):
                raise ToolingConfigurationError("Shared policy libraries must remain inside their package.")
            path = files.root / resolved
            if path in selected:
                raise ToolingConfigurationError("Shared policy library bindings alias the same file.")
            selected.append(path)
        return sorted(selected)
    except (InputError, OSError, YamlLoadError, RecursionError) as exc:
        raise ToolingConfigurationError(f"Cannot read the installed shared policy suite: {exc}") from exc


@policy_execution_scope()
def validate_policy_bindings(
    package: Path, bindings: list[tuple[int, dict]], *, repository: Path,
    owner: str, version: str, phase: str, libraries: Sequence[Path] = (),
) -> list[dict]:
    """Qualify and compile one phase; evaluate no corpus data.

    Metadata errors do not prevent independent decision-existence checks. A
    compilation failure stops them because every entry uses the same closure.
    """
    if not bindings:
        return []
    modules = {}
    for path in libraries:
        source = FileSelection(TOOLING_REPOSITORY, path.relative_to(repository.resolve()).as_posix())
        modules[source] = CapturedFile(source, path.read_bytes())
    selected = []
    for index, binding in bindings:
        source = FileSelection("repo:area", binding["path"])
        if source not in modules:
            modules[source] = CapturedFile(source, (package / binding["path"]).read_bytes())
        selected.append(PolicyBinding(binding["entrypoint"], source,
                                      tuple(binding.get("prerequisite_codes", ())),
                                      tuple(binding.get("requires_checks", ())), f"/policies/{index}"))
    bundle = PolicyBundle(owner, version, phase, tuple(modules.values()), tuple(selected))
    _, errors, _ = qualify_bindings(repository, bundle)
    opa = opa_executable()
    capability_data = deterministic_capabilities(opa)
    identities = {}

    def run(arguments, pointer):
        try:
            completed = run_policy(
                [opa, *arguments]
            )
        except OSError as exc:
            raise PolicyEvaluatorError(f"Cannot run OPA: {exc}") from exc
        except PolicyResourceError as exc:
            message = str(exc)
        else:
            if completed.returncode == 0:
                return True
            message = failure_message(completed.stderr, completed.stdout, identities)
        errors.append(diagnostic("corpus.policy-binding-invalid", message[:512], pointer=pointer))
        return False

    with private_directory(prefix="corpus-policy-binding-") as directory:
        identities[str(directory)] = "<policy-workspace>"
        capabilities = directory / "capabilities.json"
        capabilities.write_text(json.dumps(capability_data), encoding="utf-8")
        paths = []
        for index, (source, captured) in enumerate(sorted(modules.items())):
            path = directory / f"module-{index}.rego"
            path.write_bytes(captured.content)
            paths.append(str(path))
            identities[str(path)] = f"{source.repository}:{source.path}"
        arguments = ["--capabilities", str(capabilities), *paths]
        if not run(["check", *arguments], "/policies"):
            return errors
        # POSIX bounds regular-file output. Windows discards the unused plan at the device.
        output = os.devnull if os.name == "nt" else str(directory / "plan.tar.gz")
        checked = set()
        for binding in selected:
            if not entrypoint_is_valid(binding.entrypoint) or binding.entrypoint in checked:
                continue
            checked.add(binding.entrypoint)
            run(["build", "--target=plan", "--entrypoint",
                 binding.entrypoint.removeprefix("data.").replace(".", "/"),
                 "--output", output, *arguments], binding.pointer + "/entrypoint")
    return errors
