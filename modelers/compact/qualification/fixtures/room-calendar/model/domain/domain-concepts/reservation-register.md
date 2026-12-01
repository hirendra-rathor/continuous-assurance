# Reservation register

## concept-definition

### definition

A reservation register is a collection of room reservations. Its count tells how many reservations it contains. A recurring reservation counts once.

### evidence

- [ReservationRegister.count](corpus:calendar:register)

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| counted-reservation | [Register](corpus:/domain/domain-concepts/reservation-register.md#concept-definition) | domain:builds-upon | [Room reservation](corpus:/domain/domain-concepts/room-reservation.md#concept-definition) | A room reservation is the unit the register counts. | None. | [ReservationRegister.count](corpus:calendar:register) |
