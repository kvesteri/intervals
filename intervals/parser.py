"""Parse interval bounds from strings, sequences and objects."""

from collections.abc import Sequence
from typing import cast, Protocol

from .exc import IntervalError

ParsedBounds = tuple[object, object, bool, bool]


class IntervalLike(Protocol):
    """An object with interval bounds, such as another interval."""

    @property
    def lower(self) -> object:
        """The lower bound."""

    @property
    def upper(self) -> object:
        """The upper bound."""

    @property
    def lower_inc(self) -> bool:
        """Whether the lower bound is included."""

    @property
    def upper_inc(self) -> bool:
        """Whether the upper bound is included."""


# '-3 - -1' splits on '-' into four parts: ['', '3', '', '1'].
_MAX_HYPHEN_PARTS = 4
# An interval has two bounds; '[,]' is the shortest bracketed interval.
_BOUNDS = 2
_MIN_BRACKETED_LENGTH = 3


def strip(a: str) -> str:
    """Return ``a`` without surrounding whitespace."""
    return a.strip()


class IntervalStringParser:
    """Parse intervals written as strings."""

    def parse_string(self, value: str) -> tuple[list[str], bool, bool]:
        """
        Parse ``'[1, 5)'`` or ``'1 - 5'`` into bounds and flags.

        Surrounding whitespace is ignored.

        Returns:
            The lower and upper bound as strings, and whether each is
            included.

        Raises:
            IntervalError: If ``value`` is empty, or not in either format.

        """
        value = value.strip()
        if not value:
            msg = 'Unknown interval format given.'
            raise IntervalError(msg)
        if ',' not in value:
            return self.parse_hyphen_range(value)
        return self.parse_bounded_range(value)

    @staticmethod
    def parse_bounded_range(value: str) -> tuple[list[str], bool, bool]:
        """
        Parse bracket notation such as ``'[1, 5)'``.

        Returns:
            The lower and upper bound as strings, and whether each is
            included.

        Raises:
            IntervalError: If ``value`` doesn't start with ``[`` or ``(``,
                end with ``]`` or ``)``, and hold exactly one comma.

        """
        value = value.strip()
        values = value[1:-1].split(',')
        if (
            len(value) < _MIN_BRACKETED_LENGTH or
            value[0] not in '[(' or
            value[-1] not in '])' or
            len(values) != _BOUNDS
        ):
            msg = f'Unknown interval format given: {value!r}.'
            raise IntervalError(msg)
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
            IntervalError: If the string has too many hyphens.

        """
        value = value.strip()
        if len(value) > 1 and value.endswith('-'):
            # '3 -' and '-3 -' have no upper bound, as hyphenized writes
            # intervals without one.
            return [value[:-1].strip(), ''], True, True
        parts = [strip(part) for part in value.split('-')]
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
                raise IntervalError(msg)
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
    def parse_object(obj: IntervalLike) -> ParsedBounds:
        """Read the bounds and flags of an interval-like object."""
        return obj.lower, obj.upper, obj.lower_inc, obj.upper_inc

    @staticmethod
    def parse_sequence(seq: Sequence[object]) -> ParsedBounds:
        """Read bounds from a list (closed) or a tuple (open)."""
        lower, upper = seq
        if isinstance(seq, tuple):
            return lower, upper, False, False
        return lower, upper, True, True

    @staticmethod
    def parse_single_value(value: object) -> ParsedBounds:
        """Make a closed interval of the single value ``value``."""
        return value, value, True, True

    def __call__(
        self,
        bounds: object,
        *,
        lower_inc: bool | None = None,
        upper_inc: bool | None = None,
    ) -> ParsedBounds:
        """Return ``(lower, upper, lower_inc, upper_inc)`` for ``bounds``."""
        if isinstance(bounds, (list, tuple)):
            values = self.parse_sequence(bounds)
        elif hasattr(bounds, 'lower') and hasattr(bounds, 'upper'):
            # The other attributes are read too; objects without them fail
            # with AttributeError, as before.
            values = self.parse_object(cast('IntervalLike', bounds))
        else:
            values = self.parse_single_value(bounds)
        lower, upper, parsed_lower_inc, parsed_upper_inc = values
        return (
            lower,
            upper,
            parsed_lower_inc if lower_inc is None else lower_inc,
            parsed_upper_inc if upper_inc is None else upper_inc,
        )
