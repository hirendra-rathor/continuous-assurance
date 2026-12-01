"""Capture portable evidence and check references without opening candidate workspaces.

Recorded absolute paths describe historical runtime locations. Only explicit
relative paths inside an artifact are read. Independent faults are accumulated;
an unreadable or unsafe prerequisite stops only its dependent inspection.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

from .contracts import QualificationError


def relative(value):
    """Accept portable relative file names, never absolute or traversal paths."""
    if (not isinstance(value, str) or not value or "\\" in value or ":" in value
            or any(part in {"", ".", ".."} for part in value.split("/"))
            or PurePosixPath(value).is_absolute()):
        raise QualificationError("report-path", f"Unsafe evidence reference: {value!r}")
    return value


def component(value):
    value = relative(value)
    if "/" in value:
        raise QualificationError("report-path", f"Expected one evidence path component: {value!r}")
    return value


class Evidence:
    """One stable capture of regular files; inputs must remain fixed during capture."""

    def __init__(self, root):
        self.files = {}
        self.diagnostics = []
        root = Path(root)
        if not root.exists():
            self.issue("report-evidence-missing", "The evidence directory is unavailable.")
            return
        if root.is_symlink() or not root.is_dir():
            self.issue("report-path", "Evidence must be an ordinary directory.")
            return
        # Never enter retained environments. Symlinks and special files elsewhere
        # are invalid evidence, even when their targets happen to be contained.
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=self.walk_error):
            for name in list(dirs):
                path = Path(directory) / name
                if name == "workspace":
                    dirs.remove(name)
                elif path.is_symlink():
                    dirs.remove(name)
                    self.issue("report-path", f"Symlink directory: {path.relative_to(root)}")
            for name in sorted(files):
                path = Path(directory) / name
                key = path.relative_to(root).as_posix()
                try:
                    relative(key)
                    if not stat.S_ISREG(path.lstat().st_mode):
                        raise QualificationError("report-path", f"Not a regular evidence file: {key}")
                    self.files[key] = path.read_bytes()
                except (OSError, QualificationError) as exc:
                    self.issue(getattr(exc, "code", "report-evidence-unreadable"), str(exc))

    def walk_error(self, error):
        self.issue("report-evidence-unreadable", str(error))

    def issue(self, code, message):
        code = code if code.startswith("release-qualification.") else "release-qualification." + code
        self.diagnostics.append({"code": code, "message": message})

    def require(self, key):
        relative(key)
        if key not in self.files:
            raise QualificationError("report-file-missing", f"Required evidence is missing: {key}")
        return self.files[key]

    def document(self, key):
        content = self.require(key)
        try:
            return json.loads(content)
        except (ValueError, UnicodeError) as exc:
            raise QualificationError("report-document", f"Invalid JSON evidence: {key}") from exc

    def attempt(self, operation):
        try:
            return operation()
        except QualificationError as exc:
            self.issue(exc.code, str(exc))
            return None
        except (KeyError, TypeError, ValueError) as exc:
            self.issue("report-reference", f"Malformed evidence reference: {exc}")
            return None

    def equal(self, key, expected):
        if self.document(key) != expected:
            raise QualificationError("report-record-mismatch", f"Retained record differs from its receipt: {key}")

    def hash(self, key, expected):
        observed = hashlib.sha256(self.require(key)).hexdigest()
        if observed != expected:
            raise QualificationError("report-hash", f"{key}: expected SHA-256 {expected}; observed {observed}.")

    def commands(self, prefix, nodes):
        key = prefix + "/commands.json"
        commands = self.document(key)
        if not isinstance(commands, list):
            raise QualificationError("report-command", f"Command inventory must be an array: {key}")
        for command in commands:
            self.attempt(lambda command=command: self.command(prefix, command))
        for node in nodes:
            for index in node.get("commands", []):
                if type(index) is not int or index < 0 or index >= len(commands):
                    self.issue("report-command-reference", f"{key}: {node.get('id')} refers to absent command {index!r}.")
                elif node.get("outcome") == "passed" and (not isinstance(commands[index], dict)
                        or commands[index].get("returncode") != 0 or commands[index].get("timed_out") is not False
                        or commands[index].get("forced_termination", False)):
                    self.issue("report-command-result", f"{key}: passed {node.get('id')} cites an unsuccessful command.")

    def command(self, prefix, command):
        if (not isinstance(command, dict)
                or not isinstance(command.get("argv"), list) or not command["argv"]
                or any(not isinstance(s, str) for s in command["argv"])
                or not all(isinstance(command.get(k), str) for k in ("stage", "cwd", "started_at"))
                or type(command.get("timed_out")) is not bool
                or (command.get("returncode") is not None and type(command["returncode"]) is not int)):
            raise QualificationError("report-command", f"Malformed command record under {prefix}.")
        for stream in ("stdout", "stderr"):
            self.require(prefix + "/" + component(command.get(stream)))

    def inspect_result(self, receipt_key, result, plan):
        """Check the harness's retained layout after successful or failed execution."""
        artifact_dir = receipt_key.rsplit("/", 1)[0]
        prefix = artifact_dir + "/records/" + component(result["run_id"])
        self.attempt(lambda: self.equal(prefix + "/result.json", result))
        self.attempt(lambda: self.equal(prefix + "/plan.json", plan))
        if result["scope"] == "runtime-smoke":
            # A recorded environment proves commands ran even if acquisition
            # failed before the smoke checks could cite them.
            if ("environment" in result or result.get("artifact") or any(c["commands"] for c in result["checks"])
                    or prefix + "/commands.json" in self.files):
                self.attempt(lambda: self.commands(prefix, result["checks"]))
            if "artifact" in result:
                artifact = result["artifact"]
                self.attempt(lambda: self.hash(prefix + "/artifacts/" + component(artifact["filename"]), artifact["sha256"]))
            if "installed" in result:
                self.attempt(lambda: self.document(prefix + "/pip-install.json"))
            return prefix
        for route in result["routes"]:
            nodes = list(route["stages"])
            nodes.extend(check for stage in route["stages"] for check in stage.get("observed", {}).get("checks", []))
            if "evidence_directory" not in route:
                if route["outcome"] == "passed" or any(node["commands"] for node in nodes):
                    self.issue("report-route-evidence", f"{route['id']} claims execution without an evidence directory.")
                continue
            # The producer's absolute path is never opened. Its last component
            # locates the retained route directory on any reporting host.
            route_prefix = prefix + "/" + component(route["id"]) + "/" + component(
                route["evidence_directory"].replace("\\", "/").rsplit("/", 1)[-1])
            # Interpreter discovery can fail before the producer runs a command
            # or creates an inventory; that is valid failed execution evidence.
            if route["outcome"] == "passed" or any(node["commands"] for node in nodes) or route_prefix + "/commands.json" in self.files:
                self.attempt(lambda route_prefix=route_prefix, nodes=nodes: self.commands(route_prefix, nodes))
            for stage in route["stages"]:
                if stage["id"] != "acquire":
                    continue
                observed = stage.get("observed", {})
                for role in ("candidate", "previous"):
                    if role in observed:
                        artifact = observed[role]
                        self.attempt(lambda artifact=artifact, role=role, route_prefix=route_prefix: self.hash(
                            route_prefix + "/artifacts/" + role + "/" + component(artifact["filename"]), artifact["sha256"]))
                if "installer" in observed:
                    self.attempt(lambda route_prefix=route_prefix, observed=observed: self.hash(
                        route_prefix + "/installer.sh", observed["installer"]["sha256"]))
        return prefix
