"""Parse every comma-separated term before returning an integer sum."""

from . import JobError


def sum_integers(text):
    try:
        values = [int(part.strip()) for part in text.split(",")]
    except ValueError as error:
        raise JobError("invalid-number-list", "Every comma-separated term must be an integer.") from error
    return sum(values)
