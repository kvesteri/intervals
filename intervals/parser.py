"""Parse interval bounds from strings, sequences and objects."""

from collections.abc import Sequence
from typing import Any

from .exc import IntervalException

ParsedBounds = tuple[Any, Any, bool, bool]

# '-3 - -1' splits on '-' into four parts: ['', '3', '', '1'].
_MAX_HYPHEN_PARTS = 4


def strip(a: str) -> str:
    """Return ``a`` without surrounding whitespace."""
    return a.strip()


class IntervalStringParser:
    """Parse intervals written as strings."""

    def parse_string(self, value: str) -> tuple[list[str], bool, bool]:
        """Parse ``'[1, 5)'`` or ``'1 - 5'`` into bounds and flags."""
        if ',' not in value:
            return self.parse_hyphen_range(value)
        return self.parse_bounded_range(value)

    @staticmethod
    def parse_bounded_range(value: str) -> tuple[list[str], bool, bool]:
        """Parse bracket notation such as ``'[1, 5)'``."""
        values = value.strip()[1:-1].split(',')
        lower, upper = map(strip, values)
        return (
            [lower, upper],
            value[0] == '[',
            value[-1] == ']',
        )

    @staticmethod
    def parse_hyphen_range(value: str) -> tuple[list[str], bool, bool]:
        """
        Parse hyphen ranges such as ``2 - 5``, ``-2 - -1`` and ``-3 - 5``.

        Returns:
            The lower and upper bound as strings, and two ``True`` flags:
            hyphen ranges include both bounds.

        Raises:
            IntervalException: If the string has too many hyphens.

        """
        parts = [strip(part) for part in value.strip().split('-')]
        match parts:
            case [single]:
                lower = upper = single
            case ['', number]:
                # Parse range such as '-3'
                lower = upper = '-' + number
            case [lower, upper]:
                pass
            case _ if len(parts) > _MAX_HYPHEN_PARTS:
                msg = 'Unknown interval format given.'
                raise IntervalException(msg)
            case _:
                # Put back the minus signs that split() separated from
                # negative numbers, as in '-2 - -1'.
                numbers = [
                    part if parts[key - 1] else '-' + part
                    for key, part in enumerate(parts)
                    if part
                ]
                lower, upper = numbers

        return [lower, upper], True, True


class IntervalParser:
    """Turn the bounds given to an interval into bounds and flags."""

    @staticmethod
    def parse_object(obj: Any) -> ParsedBounds:
        """Read the bounds and flags of an interval-like object."""
        return obj.lower, obj.upper, obj.lower_inc, obj.upper_inc

    @staticmethod
    def parse_sequence(seq: Sequence[Any]) -> ParsedBounds:
        """Read bounds from a list (closed) or a tuple (open)."""
        lower, upper = seq
        if isinstance(seq, tuple):
            return lower, upper, False, False
        return lower, upper, True, True

    @staticmethod
    def parse_single_value(value: Any) -> ParsedBounds:
        """Make a closed interval of the single value ``value``."""
        return value, value, True, True

    def __call__(
        self,
        bounds: Any,
        *,
        lower_inc: bool | None = None,
        upper_inc: bool | None = None,
    ) -> list[Any]:
        """Return ``[lower, upper, lower_inc, upper_inc]`` for ``bounds``."""
        if isinstance(bounds, (list, tuple)):
            values = self.parse_sequence(bounds)
        elif hasattr(bounds, 'lower') and hasattr(bounds, 'upper'):
            values = self.parse_object(bounds)
        else:
            values = self.parse_single_value(bounds)
        result: list[Any] = list(values)
        if lower_inc is not None:
            result[2] = lower_inc
        if upper_inc is not None:
            result[3] = upper_inc
        return result
