# Fictional room calendar

The calendar assigns a room for a time interval. A recurring reservation uses
a rule to produce additional bookings. A notice displays a message independently
of any booking. [Calendar source](room_calendar.py)

The fixture retains six Domain concept definitions and four direct
dependencies. A register counts reservations. Following the register to a
room takes two steps because the reservation determines which space is booked.
The fixture qualifies how a reader follows each dependency to its source,
including the condition on recurrence. The all-threes revision identifies
the local fixture's line ranges. [Model context](model/corpus-context.yaml)
