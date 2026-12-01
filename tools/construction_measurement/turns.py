"""Track CLI turn identities consistently during supervision and offline analysis."""

from __future__ import annotations


class CliTurns:
    """Use provider identities when supplied, otherwise ordinals within one capture."""

    def __init__(self):
        self.current: str | int = 0
        self.start_events = 0
        self.started: set[str | int] = set()
        self.completed: set[str | int] = set()
        self.failed: set[str | int] = set()
        self.pending: set[str | int] = set()

    def receive(self, event: dict) -> tuple[str | int, int | None]:
        """Return the event's identity and any ordinal replaced by a provider ID."""
        kind = event.get("type")
        if kind not in ("turn.started", "turn.completed", "turn.failed"):
            return self.current, None
        supplied = event.get("turn_id")
        if supplied is not None and not isinstance(supplied, str):
            raise ValueError("CLI turn_id must be a string or null")
        if kind == "turn.started":
            self.start_events += 1
            self.current = supplied or self.start_events
            self.started.add(self.current)
            if self.current not in self.completed | self.failed:
                self.pending.add(self.current)
            return self.current, None
        identity = supplied or self.current
        renamed = None
        if (isinstance(identity, str) and type(self.current) is int and self.current in self.started
                and identity not in self.started | self.completed | self.failed):
            # A late duplicate for an earlier turn must not rename the current turn.
            renamed = self.current
            for identities in (self.started, self.completed, self.failed, self.pending):
                if renamed in identities:
                    identities.remove(renamed)
                    identities.add(identity)
            self.current = identity
        (self.completed if kind == "turn.completed" else self.failed).add(identity)
        self.pending.discard(identity)
        return identity, renamed
