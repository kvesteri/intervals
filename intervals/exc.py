"""Exceptions raised by intervals."""

from typing import Any


# Renaming to an `Error` suffix would break the public API.
# ruff: ignore[exception-class-without-error-suffix]
class IntervalException(Exception):
    """Base class for interval errors."""


class RangeBoundsException(IntervalException):
    """The lower bound is greater than the upper bound."""

    def __init__(self, min_value: Any, max_value: Any) -> None:
        """Build the message from the two bounds."""
        super().__init__(
            f'Min value {min_value} is bigger than max value {max_value}.',
        )


class IllegalArgument(IntervalException):
    """An argument isn't valid for the operation."""

    def __init__(self, message: str) -> None:
        """Store ``message``."""
        super(IntervalException, self).__init__(message)
