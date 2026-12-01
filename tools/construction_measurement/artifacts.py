"""Capture candidate versions outside the conversation and inspect retained audits.

Snapshots observe file revisions between receipt boundaries. They neither count
filesystem syscalls nor guarantee that the triggering command was the writer.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time

from agent_tools.paths import physical_member, read_bytes
from continuous_assurance.file_boundary import entry_stat, open_directory, owned, regular_stream
from continuous_assurance.repository_files import bounded_file_read

from .completion import activity_at, purpose
from .evidence import fingerprint
from .records import MARKER, MeasurementError, read_events, validate


def sections(data: bytes) -> dict[str, str]:
    """Hash heading-local content; keep duplicate headings independently visible."""
    values, counts, parents = {}, Counter(), []
    key = "(preamble)"
    values[key] = []
    for line in data.decode("utf-8", errors="replace").splitlines(keepends=True):
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if heading:
            level, title = len(heading[1]), heading[2]
            parents = [(n, name) for n, name in parents if n < level]
            parents.append((level, title))
            name = " / ".join(title for _, title in parents)
            counts[name] += 1
            key = f"{name} [{counts[name]}]"
            values[key] = []
        values[key].append(line)
    return {key: fingerprint("".join(value)) for key, value in values.items()}


def changed_sections(before: dict | None, after: dict | None) -> list[dict]:
    old, new = (before or {}).get("sections", {}), (after or {}).get("sections", {})
    return [{"section": key, "change": "added" if key not in old else "removed" if key not in new else "modified",
             "before_sha256": old.get(key), "after_sha256": new.get(key)}
            for key in sorted(old.keys() | new.keys()) if old.get(key) != new.get(key)]


def candidate_files(root: Path):
    if root.is_symlink():
        raise OSError(f"Candidate directory is a symlink: {root}")
    try:
        root.stat()
    except FileNotFoundError:
        return  # An absent root is an empty snapshot, including after deletion.
    def failed(error):
        raise error
    for directory, children, files in os.walk(root, onerror=failed, followlinks=False):
        if any((Path(directory) / child).is_symlink() for child in children):
            raise OSError(f"Candidate traversal contains a directory symlink: {directory}")
        for name in files:
            yield Path(directory) / name


class ArtifactCollector:
    """Observe only the assigned candidate, retaining payloads in external evidence."""

    def __init__(self, candidate: Path, directory: Path, records: Path):
        self.candidate = candidate.resolve(strict=True)
        self.directory = directory.resolve(strict=True)
        # Records may be created after capture begins. Resolve the selected
        # root alias while retaining the no-link boundary for its members.
        self.records = physical_member(self.candidate, records.absolute(), canonicalize=False)
        self.path = self.directory / "artifact-observations.jsonl"
        self.versions: dict[str, dict] = {}
        self.findings: dict[str, dict] = {}
        self.known_paths: set[str] = set()
        self.observation = 0
        self.activity = None
        self.thread_id = None
        self.turn_id = None
        self.turn_identity = "unavailable"
        self.total_seconds = 0.0
        self.errors: list[dict] = []
        self.path.touch(exist_ok=False)
        (self.directory / "artifact-versions").mkdir()
        self.capture("initial")

    def _version(self, path: Path, *, expected=None) -> dict:
        if path.is_symlink() or not path.resolve().is_relative_to(self.candidate.resolve()):
            raise OSError(f"Refusing candidate symlink: {path}")
        with owned(open_directory(path.parent)) as parent, regular_stream(parent, path.name) as stream:
            before = os.fstat(stream.fileno())
            data = bounded_file_read(stream)
            after = entry_stat(parent, path.name)
        if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise OSError(f"File changed during snapshot: {path}")
        sha = fingerprint(data)
        if expected is not None and sha != expected:
            raise ValueError("Archived validation report contents changed")
        stored = self.directory / "artifact-versions" / sha
        if not stored.exists():
            with stored.open("xb") as stream:
                stream.write(data)
        return {"sha256": sha, "bytes": len(data), "payload": str(stored), "sections": sections(data)}

    def capture(self, boundary: str, *, cli_item_id=None, line=None, timestamp=None):
        started = time.monotonic()
        changes, gaps = [], []
        initial = boundary == "initial"
        try:
            model = self.candidate / "model"
            if model.is_symlink():
                raise OSError("Candidate model root is a symlink")
            paths = sorted(p for p in candidate_files(model) if p.suffix == ".md")
            context = model / "corpus-context.yaml"
            if context.exists():
                paths.append(context)
            current = set()
            for path in paths:
                relative = path.relative_to(self.candidate).as_posix()
                current.add(relative)
                try:
                    version = self._version(path)
                except (OSError, ValueError) as error:
                    gaps.append({"code": "artifact-snapshot-unavailable", "path": relative, "detail": str(error)})
                    continue
                previous = self.versions.get(relative)
                if previous and previous["sha256"] == version["sha256"]:
                    continue
                operation = ("baseline" if initial else "modified" if previous else
                             "recreated" if relative in self.known_paths else "created")
                classification = "initial-authoring" if operation == "created" else purpose(self.activity)
                if classification not in ("initial-authoring", "semantic-correction", "representation-repair") or operation != "created" and not (self.activity or {}).get("purpose"):
                    classification = "unknown"
                changes.append({"path": relative, "operation": operation, "before": previous, "after": version,
                                "changed_sections": changed_sections(previous, version), "classification": classification,
                                "classification_basis": "first observed creation" if operation == "created" else
                                    "self-reported activity purpose" if classification != "unknown" else "unavailable",
                                "logical_writes": None, "evidence": []})
                self.versions[relative] = version
                self.known_paths.add(relative)
            for relative in sorted(self.versions.keys() - current):
                # A missing directory is observable deletion; unreadable traversal is a gap.
                changes.append({"path": relative, "operation": "deleted", "before": self.versions.pop(relative),
                                "after": None, "changed_sections": [], "classification": "unknown",
                                "classification_basis": "unavailable", "logical_writes": None, "evidence": []})
            self.findings = {}
            for path in sorted(p for p in candidate_files(self.records) if "validation" in p.name and p.suffix == ".json"):
                reference_path = path.relative_to(self.candidate).as_posix()
                try:
                    value = json.loads(read_bytes(path))
                    immutable = isinstance(value, dict) and value.get("kind") == "validation-reference"
                    if immutable:
                        # Offline measurement may inspect archived evidence from a
                        # prior run; this is not a workspace admission protocol.
                        required = {"kind", "report", "sha256"}
                        bindings = {"input_token", "corpus_id"}
                        if set(value) not in (required, required | bindings) or not isinstance(value["report"], str):
                            raise ValueError("Invalid archived validation reference")
                        if bindings <= value.keys() and (
                                not isinstance(value["input_token"], str)
                                or re.fullmatch(r"[a-f0-9]{64}", value["input_token"]) is None
                                or not isinstance(value["corpus_id"], str) or not value["corpus_id"]):
                            raise ValueError("Invalid archived validation comparison binding")
                        path = physical_member(self.candidate, value["report"])
                    relative = path.relative_to(self.candidate).as_posix()
                    if relative in self.findings:
                        if immutable and self.findings[relative]["sha256"] != value["sha256"]:
                            raise ValueError("Archived validation reference disagrees with the retained report")
                        continue
                    version = self._version(path, expected=value["sha256"] if immutable else None)
                    value = json.loads(read_bytes(Path(version["payload"])))
                    diagnostics = value.get("diagnostics", []) if isinstance(value, dict) else []
                    if not isinstance(diagnostics, list):
                        gaps.append({"code": "validation-diagnostics-unavailable", "path": relative})
                        diagnostics = []
                    self.findings[relative] = {"path": relative, "sha256": version["sha256"], "payload": version["payload"],
                        "absolute_path": str(path), "immutable": immutable, "reference_path": reference_path,
                        "diagnostic_codes": dict(Counter(d["code"] for d in diagnostics
                            if isinstance(d, dict) and isinstance(d.get("code"), str))),
                        "association": "available at observation; not a proven cause of changes"}
                except (OSError, ValueError) as error:
                    gaps.append({"code": "validation-snapshot-unavailable", "path": str(path),
                                 "reference_path": reference_path, "detail": str(error)})
        except OSError as error:
            gaps.append({"code": "artifact-scan-unavailable", "detail": str(error)})
        elapsed = time.monotonic() - started
        record = {"observation_id": f"snapshot-{self.observation}", "origin": "collector", "boundary": boundary,
                  "thread_id": self.thread_id, "turn_id": self.turn_id, "turn_identity": self.turn_identity,
                  "cli_item_id": cli_item_id, "line": line,
                  "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
                  "activity": self.activity, "changes": changes, "findings": list(self.findings.values()),
                  "collection_seconds": elapsed, "gaps": gaps}
        self.observation += 1
        try:
            validate(record, "artifact_observation")
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record) + "\n")
        except (OSError, MeasurementError) as error:
            self.errors.append({"code": "artifact-observation-write-failed", "detail": str(error)})
        finally:
            self.total_seconds += time.monotonic() - started

    def receive(self, event, line, timestamp, thread_id, turn_id, turn_identity):
        if event.get("type") == "turn.started" and (thread_id, turn_id) != (self.thread_id, self.turn_id):
            self.activity = None
        self.thread_id, self.turn_id, self.turn_identity = thread_id, turn_id, turn_identity
        item = event.get("item", {})
        if event.get("type") != "item.completed" or not isinstance(item, dict):
            return
        if item.get("type") == "context_compaction":
            self.activity = None
        if item.get("type") == "agent_message":
            for text in str(item.get("text", "")).splitlines():
                if text.startswith(MARKER):
                    try:
                        marker = json.loads(text[len(MARKER):])
                        validate(marker, "activity")
                        self.activity = marker
                    except (ValueError, MeasurementError):
                        self.activity = None
        if item.get("type") in ("command_execution", "file_change"):
            self.capture("item-completed", cli_item_id=item.get("id"), line=line, timestamp=timestamp)


def artifact_history(path: Path | None, analysis: dict, gaps: list, all_rollout_turns: set[str]) -> dict:
    observations, seen = [], {}
    warnings = []
    for line, record in read_events(path, warnings):
        validate(record, "artifact_observation")
        # A collector's pre-launch baseline has no provider identity yet.
        # It is admitted only if the rest of the same capture identifies this session.
        observations.append((line, record))
    identified = {r["thread_id"] for _, r in observations if r["thread_id"] is not None}
    selected, excluded_validation = [], []
    for line, record in observations:
        if record["thread_id"] != analysis["thread_id"]:
            if not (record["origin"] == "collector" and record["boundary"] == "initial"
                    and record["thread_id"] is None and identified == {analysis["thread_id"]}):
                continue
        key = (record["thread_id"], record["turn_id"], record["origin"], record["observation_id"])
        if key in seen:
            if seen[key] != record:
                gaps.append({"code": "conflicting-artifact-observation", "line": line, "observation_id": record["observation_id"]})
            continue
        seen[key] = record
        excluded = record["turn_identity"] == "provider" and record["turn_id"] not in analysis["turn_ids"]
        if record["turn_identity"] == "cli-ordinal" and set(analysis["turn_ids"]) != all_rollout_turns:
            gaps.append({"code": "artifact-turn-selection-unavailable", "line": line})
            excluded = True
        if excluded:
            # Retain chronology for report reuse and persistent capture failures,
            # without importing another turn's changes or effort into this analysis.
            excluded_validation.append({"evidence_line": line, "findings": record["findings"], "gaps": record["gaps"]})
            continue
        selected.append({**record, "evidence_line": line})
    gaps.extend(warnings)
    if not selected:
        gaps.append({"code": "artifact-history-unavailable"})
    verified = set()
    for observation in selected:
        for change in observation["changes"]:
            for version in (change["before"], change["after"]):
                if version is None or (version["payload"], version["sha256"]) in verified:
                    continue
                verified.add((version["payload"], version["sha256"]))
                stored = Path(version["payload"])
                if not stored.is_absolute():
                    stored = path.parent / stored
                if not stored.resolve().is_relative_to(path.parent.resolve()):
                    gaps.append({"code": "artifact-version-outside-evidence", "path": version["payload"]})
                    continue
                try:
                    data = stored.read_bytes()
                    if fingerprint(data) != version["sha256"] or len(data) != version["bytes"]:
                        gaps.append({"code": "artifact-version-mismatch", "path": version["payload"]})
                except OSError:
                    gaps.append({"code": "artifact-version-unavailable", "path": version["payload"]})
    changes = []
    activities = analysis["construction"]["completion"]["activities"]
    for observation in selected:
        gaps.extend(observation["gaps"])
        marker = activity_at(activities, observation["turn_id"], observation["timestamp"]) if observation["turn_identity"] == "provider" else None
        observation["activity_id"] = marker["activity_id"] if marker else None
        for index, change in enumerate(observation["changes"]):
            changes.append({**change, "change_id": f"{observation['thread_id']}:{observation['turn_id']}:{observation['origin']}:{observation['observation_id']}:{index}",
                "observation_id": observation["observation_id"], "origin": observation["origin"],
                "timestamp": observation["timestamp"], "thread_id": observation["thread_id"], "turn_id": observation["turn_id"],
                "turn_identity": observation["turn_identity"], "cli_item_id": observation["cli_item_id"],
                "activity_id": marker["activity_id"] if marker else None,
                "batch": (observation["activity"] or {}).get("batch"),
                "findings": observation["findings"]})
    audited = [c for c in changes if c["origin"] == "retained-audit" and c["operation"] != "baseline"]
    snapshots = [c for c in changes if c["origin"] == "collector" and c["operation"] != "baseline"]
    if any(c["before"] is None and c["operation"] in ("modified", "deleted") or
           c["after"] is None and c["operation"] != "deleted" for c in changes):
        gaps.append({"code": "artifact-versions-unavailable"})
    return {"observations": selected, "excluded_validation": excluded_validation, "changes": changes, "summary": {
                "observed_revisions": len(snapshots) if selected and any(o["origin"] == "collector" for o in selected) else None,
                "audited_logical_writes": sum(c["logical_writes"] for c in audited)
                    if audited and all(c["logical_writes"] is not None for c in audited) else None,
                "artifact_count": len({c["path"] for c in changes}),
                "changes_by_classification": dict(Counter(c["classification"] for c in changes if c["operation"] != "baseline")),
                "collection_seconds": sum(o["collection_seconds"] for o in selected)
                    if selected and all(o["collection_seconds"] is not None for o in selected) else None},
            "evidence": str(path) if path else None,
            "interpretation": "Collector counts revisions observed between snapshots, not syscalls or all intermediate writes. Concurrent commands and collection lag prevent attribution to the triggering item alone. Retained audits count logical writes under their declared boundary; absent versions are not reconstructed from final files. Findings were available at a boundary, not necessarily the cause of a change. CLI ordinal turns are not provider identities."}
