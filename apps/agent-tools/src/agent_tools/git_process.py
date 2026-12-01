"""Bounded, read-only Git processes for committed change observations.

This adapter reads local objects without checkout guards or content transforms.
Output and wall time are bounded before parsing; no source state is written.
"""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, field, fields
import os
from pathlib import Path
import re
import subprocess
import time

from continuous_assurance.process_execution import OutputLimitError
from continuous_assurance.private_workspace import private_directory
from continuous_assurance.repository_git import OBJECT_CONFIG, OfflineGitError, git_environment, git_error, run_checkout_git

from .errors import ToolError


COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


@dataclass(frozen=True)
class Limits:
    max_records: int = field(default=10000, metadata={"maximum": 100000})
    max_history: int = field(default=200, metadata={"maximum": 2000})
    max_blob_bytes: int = field(default=1048576, metadata={"maximum": 16777216})
    git_bytes: int = field(default=16777216, metadata={"maximum": 67108864})
    seconds: int = field(default=30, metadata={"maximum": 120})
    rename_candidates: int = field(default=1000, metadata={"maximum": 2000})

    def __post_init__(self):
        for definition in fields(self):
            name = definition.name
            value, ceiling = getattr(self, name), definition.metadata["maximum"]
            if type(value) is not int or not 1 <= value <= ceiling:
                raise ToolError("invalid-git-limit", f"{name} must be between 1 and {ceiling}")


class GitReader:
    def __init__(self, root: Path, limits: Limits):
        self.root, self.limits = root, limits
        self.deadline = time.monotonic() + limits.seconds
        self.remaining = limits.git_bytes
        self.warnings: list[str] = []
        self.attribute_source: tuple[Path, str] | None = None
        self.last_error = "No error output."

    def run(self, *args: str, data: bytes = b"", allowed=(0,)) -> tuple[bytes, int]:
        """Drain both pipes while writing stdin; kill on a shared budget failure."""
        if len(data) > self.limits.git_bytes:
            raise ToolError("git-work-limit", "Git request exceeds the byte budget; narrow the request")
        command = ["--no-replace-objects", "--no-optional-locks", "--literal-pathspecs",
                   *(part for setting in OBJECT_CONFIG for part in ("-c", setting)), "-c", "gc.auto=0",
                   "-c", "maintenance.auto=false", "-c", f"core.attributesFile={os.devnull}",
                   "-c", "diff.default.binary=auto"]
        command.extend(args)
        try:
            remaining_time = self.deadline - time.monotonic()
            if remaining_time <= 0:
                raise subprocess.TimeoutExpired(command, self.limits.seconds)
            environment = git_environment(isolate_configuration=True)
            workspace = private_directory(prefix="ca-git-attributes-") if self.attribute_source is not None else nullcontext()
            with workspace as directory:
                if directory is not None:
                    # Older Git reads attributes from the index in bare mode.
                    # Newer Git can default to HEAD, so also select the empty tree.
                    git_directory, empty_tree = self.attribute_source
                    environment.update(GIT_INDEX_FILE=str(directory / "index"), GIT_ATTR_SOURCE=empty_tree)
                    command = [f"--git-dir={git_directory}", "--bare", "-c", "core.bare=true", *command]
                result = run_checkout_git(self.root, command, input=data,
                                          env=environment, timeout=remaining_time,
                                          stdout_limit=self.remaining, stderr_limit=self.remaining, total_limit=self.remaining)
        except OutputLimitError as exc:
            self.remaining = 0
            raise ToolError("git-work-limit", "Git output exceeded its byte budget; narrow the request") from exc
        except subprocess.TimeoutExpired as exc:
            raise ToolError("git-work-limit", "Git analysis exceeded its time budget; narrow the request") from exc
        except (OSError, OfflineGitError) as exc:
            raise ToolError("git-unavailable", f"Cannot run Git with local read-only controls: {exc}") from exc
        self.remaining -= len(result.stdout) + len(result.stderr)
        self.last_error = git_error(result.stderr)
        if result.returncode not in allowed:
            raise ToolError("git-read-failed", f"Git {args[0]} failed: {self.last_error}")
        if result.stderr:
            self.warnings.append(result.stderr[:4000].decode("utf-8", errors="replace")[:1000])
        return result.stdout, result.returncode

    def read(self, *args: str, data: bytes = b"") -> bytes:
        return self.run(*args, data=data)[0]

    def metadata_path(self, name: str) -> Path:
        try:
            value = self.read("rev-parse", "--git-path", name).decode("utf-8").rstrip("\n")
        except UnicodeError as exc:
            raise ToolError("unsupported-git-path", "Git metadata directory is not UTF-8") from exc
        path = Path(value)
        return path if path.is_absolute() else self.root / path
