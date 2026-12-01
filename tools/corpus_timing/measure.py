"""Bound developer probes and report nested wall-clock measurements on POSIX."""

from contextlib import contextmanager
from itertools import count
from math import isfinite
import signal
from time import perf_counter
from unittest.mock import patch

from continuous_assurance.contract_validation import policy_runtime
from continuous_assurance.contract_validation.policy_process import PolicyResourceError
from continuous_assurance.integrity_engine import engine


class BudgetExpired(BaseException):
    """Escape production error aggregation when an analysis deadline expires."""


@contextmanager
def deadline(seconds):
    """Interrupt the main thread; production subprocess runners clean up children."""
    if not isfinite(seconds) or seconds <= 0:
        raise ValueError("The time budget must be positive.")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise RuntimeError("Run timing probes in a process without an existing alarm.")

    def expired(*_):
        raise BudgetExpired(f"Probe exceeded its {seconds:g}-second budget.")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


class Recorder:
    def __init__(self, emit):
        self.emit = emit
        self.stack = []
        self.ids = count(1)

    def call(self, name, function, **details):
        identity = next(self.ids)
        parent = self.stack[-1] if self.stack else None
        self.emit(dict(event="start", id=identity, parent=parent, name=name, **details))
        self.stack.append(identity)
        started = perf_counter()
        status, error = "complete", None
        try:
            return function()
        except BaseException as exc:
            status = "budget-exceeded" if isinstance(exc, BudgetExpired) else "error"
            error = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            elapsed = perf_counter() - started
            self.stack.pop()
            self.emit(dict(event="finish", id=identity, parent=parent, name=name,
                           seconds=elapsed, status=status, error=error, **details))

    @contextmanager
    def policies(self):
        """Observe real evaluator calls without changing the global subprocess module."""
        original = engine.evaluate_bundle
        original_process = policy_runtime.run_policy

        def bundle(repository, value, payload):
            return self.call("policy-bundle", lambda: original(repository, value, payload),
                             owner=value.owner, phase=value.phase)

        def process(command, **kwargs):
            details = {"operation": command[1]}
            if command[1] == "eval":
                details.update(entrypoint=command[-1], input_bytes=len(kwargs["input"].encode("utf-8")))

            def execute():
                try:
                    result = original_process(command, **kwargs)
                except PolicyResourceError as exc:
                    self.emit(dict(event="opa-error", **details,
                                   error_type=type(exc).__name__, message=str(exc)))
                    raise
                if result.returncode:
                    self.emit(dict(event="opa-error", **details,
                                   returncode=result.returncode, stderr=result.stderr,
                                   stdout=result.stdout))
                return result

            return self.call("opa-process", execute, **details)

        with patch.object(policy_runtime, "run_policy", process), patch.object(engine, "evaluate_bundle", bundle):
            yield
