"""Exceptions raised by intervals."""


class IntervalError(Exception):
    """Base class for interval errors."""


class RangeBoundsError(IntervalError):
    """The lower bound is greater than the upper bound."""

    def __init__(self, min_value: object, max_value: object) -> None:
        """Build the message from the two bounds."""
        super().__init__(
            f'Min value {min_value} is bigger than max value {max_value}.',
        )


class InvalidBoundError(IntervalError):
    """A bound can't be converted to the interval's type, or is NaN."""


class IllegalArgumentError(IntervalError):
    """An argument isn't valid for the operation."""

    def __init__(self, message: str) -> None:
        """Store ``message``."""
        super(IntervalError, self).__init__(message)


# The old names, kept for backwards compatibility.
IntervalException = IntervalError
RangeBoundsException = RangeBoundsError
IllegalArgument = IllegalArgumentError
