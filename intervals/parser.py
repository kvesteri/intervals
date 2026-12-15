"""Parse interval bounds from strings, sequences and objects."""

import re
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
# A bound in bracket notation: either written in double quotes, with
# backslash escapes, or anything up to the comma.
_BOUND = r'\s*(?:"(?P<{0}_quoted>(?:[^"\\]|\\.)*)"|(?P<{0}>[^,]*?))\s*'
_BRACKETED = re.compile(
    r'(?P<opening>[\[(])' +
    _BOUND.format('lower') + ',' + _BOUND.format('upper') +
    r'(?P<closing>[\])])',
    re.DOTALL,
)
# Characters that make a bound need quotes in bracket notation.
_SPECIAL = frozenset(',"\\')


def quote_bound(text: str) -> str:
    r"""
    Write a bound for bracket notation, in quotes if it needs them.

    A bound needs quotes if it holds a comma, a double quote or a
    backslash, or starts or ends with whitespace, which parsing strips:

        >>> quote_bound('a, b')
        '"a, b"'
        >>> quote_bound('say "hi"')
        '"say \\"hi\\""'

    Returns:
        ``text`` as it is, or in double quotes with ``"`` and ``\``
        escaped by a backslash.

    """
    if text != text.strip() or not _SPECIAL.isdisjoint(text):
        escaped = text.replace('\\', '\\\\').replace('"', '\\"')
        return f'"{escaped}"'
    return text


def _unquote(match: re.Match[str], name: str) -> str:
    """Return the bound ``name`` matched, without quotes and escapes."""
    quoted = match.group(f'{name}_quoted')
    if quoted is None:
        return match.group(name)
    return re.sub(r'\\(.)', r'\1', quoted, flags=re.DOTALL)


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
        r"""
        Parse bracket notation such as ``'[1, 5)'``.

        A bound may be written in double quotes, with ``\"`` for a quote
        and ``\\`` for a backslash, to hold a comma or surrounding
        whitespace, as ``str()`` writes such bounds:

            >>> IntervalStringParser.parse_bounded_range('["a, b", c)')
            (['a, b', 'c'], True, False)

        Returns:
            The lower and upper bound as strings, and whether each is
            included.

        Raises:
            IntervalError: If ``value`` doesn't start with ``[`` or ``(``,
                end with ``]`` or ``)``, and hold exactly one comma outside
                quotes.

        """
        match = _BRACKETED.fullmatch(value.strip())
        if match is None:
            msg = f'Unknown interval format given: {value.strip()!r}.'
            raise IntervalError(msg)
        return (
            [_unquote(match, 'lower'), _unquote(match, 'upper')],
            match.group('opening') == '[',
            match.group('closing') == ']',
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
