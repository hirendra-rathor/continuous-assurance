"""Fictional room calendar for qualifying Compact Domain concept relationships."""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Room:
    name: str


@dataclass(frozen=True)
class TimeInterval:
    start: datetime
    end: datetime

    def shifted(self, days: int):
        delta = timedelta(days=days)
        return TimeInterval(self.start + delta, self.end + delta)


@dataclass(frozen=True)
class RecurrenceRule:
    every_days: int
    additional_bookings: int


@dataclass(frozen=True)
class RoomReservation:
    room: Room
    interval: TimeInterval
    recurrence: RecurrenceRule | None = None

    def bookings(self):
        yield self.room, self.interval
        if self.recurrence:
            for n in range(1, self.recurrence.additional_bookings + 1):
                yield self.room, self.interval.shifted(n * self.recurrence.every_days)


@dataclass(frozen=True)
class CalendarNotice:
    message: str

    def display(self):
        return self.message


@dataclass(frozen=True)
class ReservationRegister:
    reservations: tuple[RoomReservation, ...]

    def count(self):
        return len(self.reservations)
