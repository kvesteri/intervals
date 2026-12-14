from typing import Any


# Renaming to an `Error` suffix would break the public API.
# ruff: ignore[exception-class-without-error-suffix]
class IntervalException(Exception):
    pass


class RangeBoundsException(IntervalException):
    def __init__(self, min_value: Any, max_value: Any) -> None:
        super().__init__(
            f'Min value {min_value} is bigger than max value {max_value}.',
        )


class IllegalArgument(IntervalException):
    def __init__(self, message: str) -> None:
        super(IntervalException, self).__init__(message)
