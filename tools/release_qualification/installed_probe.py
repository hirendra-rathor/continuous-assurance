"""Observe a candidate with its own isolated interpreter, without driver imports.

This file is passed by absolute path to Python -I. Keep its bootstrap in the
standard library; imports of the application must come from the candidate wheel.
"""

import argparse
import csv
from importlib import import_module, metadata
import io
import hashlib
import json
from pathlib import Path
import sys
import re


WORKBENCH_NAMESPACE = "continuous_assurance_workbench"
DESIGN_EXPLORER_NAMESPACE = "continuous_assurance_design_explorer"
SKILLS = ("design-graph", "explore-design", "design-proposal", "trace-modeling")
PREFIXED_SKILLS = ("ca-design-graph", "ca-explore-design", "ca-design-proposal", "ca-trace-modeling")


def namespaces(explorer):
    return ("continuous_assurance", "continuous_assurance_resources", "agent_tools", "corpus_mcp", explorer)


RESOURCE_FILES = (
    "contracts/continuous-assurance/schemas/corpus-snapshot.schema.yaml",
    "modelers/compact/modeler.yaml",
    "modelers/shared/vocabulary/main.md",
    *(f"modelers/compact/workflows/system-model-{operation}/main.md"
      for operation in ("construction", "reconciliation", "maintenance", "review")),
)
DESIGN_EXPLORER_FILES = (
    "resources/continuous-assurance-api.openapi.yaml",
    "static/continuous-assurance/app.mjs",
)


class ProbeError(ValueError):
    """A candidate observation could not satisfy an installation requirement."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class PackageFiles:
    """Check that observed files belong to the candidate's wheel and environment."""

    def __init__(self):
        self.distribution = metadata.distribution("continuous-assurance")
        self.root = Path(self.distribution.locate_file("")).resolve()
        record = self.distribution.read_text("RECORD")
        origin = json.loads(self.distribution.read_text("direct_url.json") or "{}")
        if (not record or self.distribution.read_text("WHEEL") is None
                or origin.get("dir_info", {}).get("editable", False)
                or not self.root.is_relative_to(Path(sys.prefix).resolve())):
            raise ProbeError("smoke-wheel", "Expected an installed wheel in the candidate environment.")
        self.members = {row[0] for row in csv.reader(io.StringIO(record)) if row}

    def skill_root(self):
        resources = Path("continuous_assurance_resources")
        current = resources / "plugins/continuous-assurance-mcp/skills"
        if any(member.startswith(current.as_posix() + "/") for member in self.members):
            return self.root / current
        # Previously published wheels placed their MCP skills under distribution.
        return self.root / resources / "distribution/skills"

    def owned(self, path):
        path = Path(path).absolute()
        resolved = path.resolve()
        # Interpreters may import through directory aliases such as lib64 -> lib.
        # Keep the final filename unresolved so file-level ownership still applies.
        path = path.parent.resolve() / path.name
        if (not resolved.is_relative_to(self.root)
                or not path.is_relative_to(self.root)
                or path.relative_to(self.root).as_posix() not in self.members
                or resolved.relative_to(self.root).as_posix() not in self.members
                or not path.is_file()):
            raise ProbeError("smoke-file-ownership", f"Missing or unowned candidate file: {path}")
        # Opening the file establishes readability, independently of permission bits.
        with path.open("rb") as stream:
            stream.read(1)
        return str(resolved)


def identity(explorer):
    package = PackageFiles()
    modules = {name: package.owned(import_module(name).__file__) for name in namespaces(explorer)}
    from continuous_assurance.repository_files import software_release

    return {"version": package.distribution.version, "runtime_version": software_release(),
            "distribution_root": str(package.root), "modules": modules}


def resources(explorer, names):
    package = PackageFiles()
    from continuous_assurance.runtime_resources import runtime_root

    root = runtime_root().resolve()
    expected = package.root / "continuous_assurance_resources"
    if root != expected:
        raise ProbeError("smoke-resource-root", f"Expected {expected}; resolved {root}.")
    files = [package.owned(root / relative) for relative in RESOURCE_FILES]
    skill_root = package.skill_root()
    files.extend(package.owned(skill_root / name / "SKILL.md") for name in names)
    explorer_root = package.root / explorer
    files.extend(package.owned(explorer_root / relative) for relative in DESIGN_EXPLORER_FILES)
    return {"root": str(root), "files": files}


def skills(names):
    """Inventory candidate-owned skill bytes without using the installer to compare them."""
    package = PackageFiles()
    root = package.skill_root()
    inventories = {}
    for name in names:
        directory = root / name
        package.owned(directory / "SKILL.md")
        prefix = directory.relative_to(package.root).as_posix() + "/"
        for member in package.members:
            if member.startswith(prefix):
                package.owned(package.root / member)
        inventory = {}
        for path in sorted(directory.rglob("*")):
            if path.is_symlink():
                raise ProbeError("smoke-skill-source", f"Unexpected skill symlink: {path}")
            if path.is_file():
                package.owned(path)
                inventory[path.relative_to(directory).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        inventories[name] = inventory
    return {"root": str(root), "skills": inventories}


def workspace_metadata():
    import yaml

    package = PackageFiles()
    root = package.root / "continuous_assurance_resources/modelers/compact"
    modeler = yaml.safe_load(Path(package.owned(root / "modeler.yaml")).read_text(encoding="utf-8"))
    domain = yaml.safe_load(Path(package.owned(root / "semantic-areas/domain/manifest.yaml")).read_text(encoding="utf-8"))
    return {"modeler": {"id": modeler["id"], "revision": modeler["revision"]}, "domain_version": domain["version"]}


def opa_identity(target):
    package = PackageFiles()
    from continuous_assurance.contract_validation.policy_executable import opa_executable

    selected = Path(opa_executable()).absolute()
    owned = package.owned(selected)
    expected_directory = package.root / "continuous_assurance/_bin"
    if Path(owned).parent != expected_directory:
        raise ProbeError("smoke-opa-path", f"Selected {owned}; expected a file in {expected_directory}.")
    manifest_path = package.root / "continuous_assurance_resources/distribution/opa/release.json"
    package.owned(manifest_path)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        version, expected = manifest["version"], manifest["targets"][target]["sha256"]
        if (not isinstance(version, str) or not version
                or not isinstance(expected, str) or re.fullmatch(r"[0-9a-f]{64}", expected) is None):
            raise ValueError("Invalid version or SHA-256.")
    except (KeyError, TypeError, ValueError) as exc:
        raise ProbeError("smoke-opa-manifest", f"Cannot identify the native OPA in {manifest_path}: {exc}") from exc
    with selected.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": owned, "manifest": str(manifest_path), "target": target,
            "version": version, "sha256": checksum, "expected_sha256": expected}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("identity", "resources", "skills", "workspace-metadata", "opa-identity"))
    parser.add_argument("--target")
    parser.add_argument("--explorer-namespace", choices=(DESIGN_EXPLORER_NAMESPACE, WORKBENCH_NAMESPACE),
                        default=DESIGN_EXPLORER_NAMESPACE)
    parser.add_argument("--skill-names", nargs=4, choices=sorted(set(SKILLS + PREFIXED_SKILLS)), default=SKILLS)
    options = parser.parse_args(argv)
    try:
        operations = {"identity": lambda: identity(options.explorer_namespace),
                      "resources": lambda: resources(options.explorer_namespace, options.skill_names),
                      "skills": lambda: skills(options.skill_names), "workspace-metadata": workspace_metadata,
                      "opa-identity": lambda: opa_identity(options.target)}
        observed = operations[options.operation]()
        report = {"observed": observed}
    except (OSError, ValueError, ImportError, AttributeError, KeyError, TypeError, RuntimeError) as exc:
        report = {"error": {"code": getattr(exc, "code", "smoke-probe"), "message": str(exc)}}
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
