# Room reservation

## concept-definition

### definition

A room reservation books a named room for a time interval. A recurring reservation also prescribes when the same room is booked again.

### evidence

- [RoomReservation and its first booking](corpus:calendar:booking)
- [Repeated bookings](corpus:calendar:repeat)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| room | [Reservation](corpus:/domain/domain-concepts/room-reservation.md#concept-definition) | domain:builds-upon | [Room](corpus:/domain/domain-concepts/room.md#concept-definition) | The room identifies the space booked for each occurrence. | None. | [First booking](corpus:calendar:booking) [Repeated bookings](corpus:calendar:repeat) |
| time-interval | [Reservation](corpus:/domain/domain-concepts/room-reservation.md#concept-definition) | domain:builds-upon | [Time interval](corpus:/domain/domain-concepts/time-interval.md#concept-definition) | The time interval sets the start and end of the first booking. | None. | [RoomReservation and its first booking](corpus:calendar:booking) |
| recurrence-rule | [Reservation](corpus:/domain/domain-concepts/room-reservation.md#concept-definition) | domain:builds-upon | [Recurrence rule](corpus:/domain/domain-concepts/recurrence-rule.md#concept-definition) | For a recurring reservation, the rule determines the spacing and number of additional bookings. | None. | [Repeated bookings](corpus:calendar:repeat) |
