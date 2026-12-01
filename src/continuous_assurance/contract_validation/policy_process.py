"""Share bounded subprocess work across one policy validation operation."""

from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
import os
from pathlib import Path
import subprocess
import sys
from threading import current_thread
import time

from ..private_workspace import private_directory
from ..process_execution import OutputLimitError, run_bounded
from .policy_executable import PolicyEvaluatorError


POLICY_PROCESS_SECONDS = 30
POLICY_TOTAL_SECONDS = 120
POLICY_MEMORY_BYTES = 2 * 1024 * 1024 * 1024
POLICY_STDOUT_BYTES = 32 * 1024 * 1024
POLICY_STDERR_BYTES = 1024 * 1024
POLICY_FILE_BYTES = 64 * 1024 * 1024
_budget = ContextVar("policy_execution_budget", default=None)


class PolicyResourceError(RuntimeError):
    """Policy execution is incomplete because its resource budget was exhausted."""


class PolicyBudget:
    def __init__(self):
        self.owner = current_thread()
        self.deadline = None
        self.seconds = POLICY_TOTAL_SECONDS

    @property
    def remaining(self):
        return self.seconds if self.deadline is None else max(0, self.deadline - time.monotonic())


@contextmanager
def policy_execution_scope():
    """Nested calls share one budget; independent operations and threads do not."""
    current = _budget.get()
    if current is not None and current.owner is current_thread():
        yield current
        return
    budget = PolicyBudget()
    token = _budget.set(budget)
    try:
        yield budget
    finally:
        _budget.reset(token)


@policy_execution_scope()
def run_policy(command, *, input=None):
    """Apply policy budgets to capability discovery, evaluation and compilation."""
    budget = _budget.get()
    if budget.deadline is None:
        budget.deadline = time.monotonic() + budget.seconds
    if budget.remaining <= 0:
        raise PolicyResourceError("OPA exhausted the aggregate policy execution time budget.")
    allowed = min(POLICY_PROCESS_SECONDS, budget.remaining)
    if os.name == "nt":
        launcher = command
        # Windows needs SystemRoot to load system assemblies in an isolated environment.
        system_root = os.environ.get("SystemRoot")
        if not system_root:
            raise PolicyEvaluatorError("Windows requires SystemRoot to run OPA.")
        env = {"SystemRoot": system_root}
    else:
        launcher = [sys.executable, "-I", str(Path(__file__).with_name("policy_child.py")),
                    str(POLICY_MEMORY_BYTES), str(POLICY_FILE_BYTES), *command]
        env = {}
    try:
        with private_directory(prefix="ca-opa-") if os.name == "nt" else nullcontext(None) as cwd:
            completed = run_bounded(launcher, input=input.encode("utf-8") if input is not None else None,
                                    env=env, cwd=cwd, timeout=allowed, stdout_limit=POLICY_STDOUT_BYTES,
                                    stderr_limit=POLICY_STDERR_BYTES, windows_job_memory=POLICY_MEMORY_BYTES)
    except OSError as exc:
        raise PolicyEvaluatorError(f"Cannot start or supervise OPA: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        if allowed < POLICY_PROCESS_SECONDS:
            raise PolicyResourceError("OPA exhausted the aggregate policy execution time budget.") from exc
        raise PolicyResourceError("OPA exceeded the per-process policy execution time limit.") from exc
    except OutputLimitError as exc:
        raise PolicyResourceError("OPA exceeded the policy output byte limit.") from exc
    if os.name != "nt" and completed.returncode == 125:
        raise PolicyEvaluatorError("Cannot establish the OPA process resource limits.")
    if os.name != "nt" and completed.returncode == 126:
        raise PolicyEvaluatorError(completed.stderr.decode("utf-8", errors="replace").strip()[:512])
    return subprocess.CompletedProcess(command, completed.returncode,
                                       completed.stdout.decode("utf-8"), completed.stderr.decode("utf-8"))
