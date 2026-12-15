"""
Interval types for ranges of comparable values.

Background reading:

- http://grouper.ieee.org/groups/1788/PositionPapers/ARITHYY.pdf
- http://grouper.ieee.org/groups/1788/PositionPapers/overlapping.pdf
- https://en.wikipedia.org/wiki/Interval_(mathematics)
"""

from __future__ import annotations

import math
import numbers
import operator
import warnings
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import (
    Any,
    cast,
    ClassVar,
    Final,
    override,
    Protocol,
    Self,
    SupportsFloat,
    TYPE_CHECKING,
)

from infinity import inf, Infinity, is_infinite

from .exc import (
    IllegalArgumentError,
    IntervalError,
    InvalidBoundError,
    RangeBoundsError,
)
from .parser import IntervalParser, IntervalStringParser

if TYPE_CHECKING:
    import builtins
    from collections.abc import Callable, Iterator


#: Marks an argument of ``replace()`` that wasn't given.
_KEEP: Final = object()


class Comparable(Protocol):
    """A value that can be ordered against values of its own type."""

    def __lt__(self, other: Self, /) -> bool:
        """Return whether this value is less than ``other``."""
        ...

    def __le__(self, other: Self, /) -> bool:
        """Return whether this value is at most ``other``."""
        ...

    def __gt__(self, other: Self, /) -> bool:
        """Return whether this value is greater than ``other``."""
        ...

    def __ge__(self, other: Self, /) -> bool:
        """Return whether this value is at least ``other``."""
        ...


def is_number(number: object) -> bool:
    """Return whether ``number`` is a float, int or Decimal."""
    return isinstance(number, (float, int, Decimal))


def _is_nan(value: object) -> bool:
    """Return whether ``value`` is a float or Decimal NaN."""
    if isinstance(value, float):
        return math.isnan(value)
    return isinstance(value, Decimal) and value.is_nan()


def _to_decimal(number: object) -> Decimal:
    """
    Convert a number to Decimal for step rounding.

    Returns:
        ``number`` as a Decimal. A float such as 0.3 becomes Decimal('0.3'),
        not its exact binary value 0.299999999999999988897769753748...

    Raises:
        TypeError: If ``number`` isn't an int, float or Decimal, so that
            ``Interval()`` moves on to the next interval type.

    """
    if isinstance(number, float):
        return Decimal(str(number))
    if isinstance(number, (int, Decimal)):
        return Decimal(number)
    msg = f'Cannot round {number!r} to a step.'
    raise TypeError(msg)


def canonicalize_lower[T: Comparable, D](
    interval: AbstractInterval[T, D],
    *,
    inc: bool = True,
) -> tuple[object, bool]:
    """Return the lower bound and flag, made inclusive if ``inc``."""
    if is_infinite(interval.lower):
        # -inf - step is still -inf, so only the flag would change, and
        # with it whether the interval holds -inf (#37).
        return interval.lower, interval.lower_inc
    if not interval.lower_inc and inc:
        return operator.add(interval.lower, interval.step), True
    if not inc and interval.lower_inc:
        return operator.sub(interval.lower, interval.step), False
    return interval.lower, interval.lower_inc


def canonicalize_upper[T: Comparable, D](
    interval: AbstractInterval[T, D],
    *,
    inc: bool = False,
) -> tuple[object, bool]:
    """Return the upper bound and flag, made inclusive if ``inc``."""
    if is_infinite(interval.upper):
        # inf + step is still inf, so only the flag would change, and with
        # it whether the interval holds inf (#37).
        return interval.upper, interval.upper_inc
    if not interval.upper_inc and inc:
        return operator.sub(interval.upper, interval.step), True
    if not inc and interval.upper_inc:
        return operator.add(interval.upper, interval.step), False
    return interval.upper, interval.upper_inc


def canonicalize[IntervalT: AbstractInterval[Any, Any]](
    interval: IntervalT,
    *args: bool,
    lower_inc: bool | None = None,
    upper_inc: bool | None = None,
) -> IntervalT:
    """
    Convert a discrete interval to an equivalent one with the given bounds.

    For example, ``[1, 4]`` becomes ``[1, 5)`` with the default arguments.
    Infinite bounds keep their inclusiveness, so the result holds the same
    values, infinity included or not:

        >>> canonicalize(IntInterval((None, None)), upper_inc=True)
        IntInterval('(,)')

    ``lower_inc`` defaults to ``True`` and ``upper_inc`` to ``False``.
    Passing them positionally, as ``canonicalize(interval, True, True)``,
    still works but is deprecated; released versions of SQLAlchemy-Utils
    call it that way.

    Returns:
        An interval of the same class with ``lower_inc`` and ``upper_inc``
        as requested, or ``interval`` itself if it is empty.

    Raises:
        TypeError: If ``interval`` is not discrete, or the flags are given
            more than once.

    """
    lower_inc, upper_inc = _canonicalize_flags(
        args, lower_inc=lower_inc, upper_inc=upper_inc,
    )
    if not interval.discrete:
        msg = 'Only discrete ranges can be canonicalized'
        raise TypeError(msg)

    if interval.empty:
        return interval

    lower, lower_inc = canonicalize_lower(interval, inc=lower_inc)
    upper, upper_inc = canonicalize_upper(interval, inc=upper_inc)

    return interval.__class__(
        [lower, upper],
        lower_inc=lower_inc,
        upper_inc=upper_inc,
        step=interval.step,
    )


#: canonicalize()'s flags, in the order they may be passed positionally.
_CANONICALIZE_FLAGS = ('lower_inc', 'upper_inc')


def _canonicalize_flags(
    args: tuple[bool, ...],
    *,
    lower_inc: bool | None,
    upper_inc: bool | None,
) -> tuple[bool, bool]:
    """
    Return canonicalize()'s flags, taking deprecated positional ones too.

    Returns:
        ``lower_inc`` and ``upper_inc``, with their defaults filled in.

    Raises:
        TypeError: If there are more than two positional flags, or a flag
            is given both positionally and by keyword.

    """
    flags = {'lower_inc': lower_inc, 'upper_inc': upper_inc}
    if args:
        if len(args) > len(_CANONICALIZE_FLAGS):
            msg = (
                'canonicalize() takes at most 2 inclusiveness flags, '
                f'{len(args)} were given'
            )
            raise TypeError(msg)
        for name, value in zip(_CANONICALIZE_FLAGS, args, strict=False):
            if flags[name] is not None:
                msg = f'canonicalize() got multiple values for {name!r}'
                raise TypeError(msg)
            flags[name] = value
        warnings.warn(
            'Passing lower_inc and upper_inc to canonicalize() positionally '
            'is deprecated; pass them as keyword arguments, for example '
            'canonicalize(interval, lower_inc=True, upper_inc=True).',
            DeprecationWarning,
            stacklevel=3,
        )
    lower, upper = flags['lower_inc'], flags['upper_inc']
    return (
        True if lower is None else lower,
        False if upper is None else upper,
    )


def _pick_bound[B](
    first: tuple[B, bool],
    second: tuple[B, bool],
    *,
    first_wins: Callable[[B, B], bool],
    inc_on_tie: bool,
) -> tuple[B, bool]:
    """
    Choose one of two bounds, with its inclusiveness.

    Returns:
        ``first`` if ``first_wins`` holds for the two values, ``second`` if
        it holds the other way round, and for equal values that value with
        ``inc_on_tie``.

    """
    if first[0] == second[0]:
        return first[0], inc_on_tie
    return first if first_wins(first[0], second[0]) else second


def _bounds_connected(
    first: AbstractInterval[Any, Any],
    second: AbstractInterval[Any, Any],
) -> bool:
    """Return whether the bounds of two intervals overlap or meet."""
    return (first.upper > second.lower and second.upper > first.lower) or (
        first.upper == second.lower and (first.upper_inc or second.lower_inc)
    ) or (
        first.lower == second.upper and (first.lower_inc or second.upper_inc)
    )


def _closed_operands[IntervalT: AbstractInterval[Any, Any]](
    first: IntervalT,
    second: IntervalT,
) -> tuple[IntervalT, IntervalT]:
    """
    Return the operands of interval arithmetic, closed if discrete.

    [1, 3) holds only 1 and 2, so [1, 3) + [1, 3) is [2, 4], not [2, 6).
    Closed discrete bounds are values of the interval, and so are the
    sums and differences of them.

    Returns:
        The operands, as closed intervals if both are discrete.

    """
    # An operand that couldn't be made an interval, such as 'a', is passed
    # on to fail in the arithmetic.
    if getattr(first, 'discrete', False) and getattr(
        second, 'discrete', False,
    ):
        return (
            canonicalize(first, lower_inc=True, upper_inc=True),
            canonicalize(second, lower_inc=True, upper_inc=True),
        )
    return first, second


def _subtract[IntervalT: AbstractInterval[Any, Any]](
    minuend: IntervalT,
    subtrahend: IntervalT,
) -> IntervalT:
    """
    Return ``minuend - subtrahend``: [a, b] - [c, d] = [a - d, b - c].

    Returns:
        The difference, as an interval of the class of ``minuend``. Each
        bound is included only if both bounds it comes from are.

    """
    first, second = _closed_operands(minuend, subtrahend)
    # The arithmetic comes first, so that operands that aren't intervals
    # fail in it with TypeError.
    bounds = [
        operator.sub(first.lower, second.upper),
        operator.sub(first.upper, second.lower),
    ]
    if minuend.empty or subtrahend.empty:
        return subtrahend if subtrahend.empty else minuend
    return minuend.__class__(
        bounds,
        lower_inc=first.lower_inc and second.upper_inc,
        upper_inc=first.upper_inc and second.lower_inc,
        # The step both share, as in AbstractInterval._shared_step().
        step=minuend.step if minuend.step == subtrahend.step else None,
    )


def _as_operand[S: AbstractInterval[Any, Any]](
    interval: S,
    arg: object,
    method: str,
) -> S:
    """
    Return ``arg`` as an operand of ``interval``'s ``method``.

    A list, tuple or value with bounds the class can't hold, such as
    ``[5, 1]``, raises the class's ``IntervalError``.

    Returns:
        ``arg`` as an interval of the same class, or as it is if it is an
        interval of another class.

    Raises:
        _OperandError: If ``arg`` can't be made an interval at all.

    """
    cls = type(interval)
    # Intervals are immutable, so one of this class is used as it is rather
    # than copied.
    if isinstance(arg, cls):
        return arg
    if isinstance(arg, (list, tuple, interval.type)) or is_infinite(arg):
        return cls(arg)
    try:
        return cls(interval.construct(arg))
    except (IntervalError, ValueError, TypeError, OverflowError):
        if isinstance(arg, AbstractInterval):
            return cast('S', arg)
    msg = (
        f'{method}() takes an interval or a value an interval can be built '
        f'from, not {type(arg).__name__!r}.'
    )
    raise _OperandError(msg)


def coerce_interval[S: AbstractInterval[Any, Any], R](
    func: Callable[[S, S], R],
) -> Callable[[S, object], R]:
    """Make an operator accept anything an interval can be built from."""
    # For anything else the operator returns NotImplemented, so Python
    # raises TypeError, or == gives False.
    def wrapper(self: S, arg: object) -> R:
        try:
            other = _as_operand(self, arg, func.__name__)
        except (IntervalError, _OperandError):
            return cast('R', NotImplemented)
        return func(self, other)
    return wrapper


def coerce_argument[S: AbstractInterval[Any, Any], R](
    func: Callable[[S, S], R],
) -> Callable[[S, object], R]:
    """Make a method accept anything an interval can be built from."""
    # For anything else the method raises: the bounds error for bounds such
    # as [5, 1], and TypeError for values such as None.
    def wrapper(self: S, arg: object) -> R:
        return func(self, _as_operand(self, arg, func.__name__))
    return wrapper


class _OperandError(TypeError):
    """Raised by coerce_interval for an operand that isn't an interval."""


class AbstractInterval[T: Comparable, D]:
    """
    An interval between two comparable bounds.

    ``T`` is the type of the bounds, which subclasses set as ``type``.
    ``D`` is the type of the difference between two bounds; discrete
    intervals set a ``step`` of that type.
    """

    step: D | None = None
    type: builtins.type[T]
    parser: ClassVar[IntervalParser] = IntervalParser()
    _lower: T | Infinity
    _upper: T | Infinity
    #: Whether the lower bound is included.
    lower_inc: bool
    #: Whether the upper bound is included.
    upper_inc: bool

    def __init__(
        self,
        bounds: object,
        *,
        lower_inc: bool | None = None,
        upper_inc: bool | None = None,
        step: D | None = None,
    ) -> None:
        """
        Create an interval from its bounds.

        1. Comma separated string argument::

            >>> range = IntInterval.from_string('[23, 45]')
            >>> range.lower
            23
            >>> range.upper
            45

            >>> range = IntInterval.from_string('(23, 45]')
            >>> range.lower_inc
            False

            >>> range = IntInterval.from_string('(23, 45)')
            >>> range.lower_inc
            False
            >>> range.upper_inc
            False

        2. Lists and tuples as an argument::

            >>> range = IntInterval([23, 45])
            >>> range.lower
            23
            >>> range.upper
            45
            >>> range.is_closed
            True

            >>> range = IntInterval((23, 45))
            >>> range.lower
            23
            >>> range.is_closed
            False

        3. Integer argument::

            >>> range = IntInterval(34)
            >>> range.lower == range.upper == 34
            True

        4. Object argument::

            >>> range = IntInterval(IntInterval((20, 30)))
            >>> range.lower
            20
            >>> range.upper
            30

        Raises:
            TypeError: If ``bounds`` is a string; use ``from_string``.
            RangeBoundsError: If the lower bound is above the upper.
            IllegalArgumentError: If the bounds are equal and both are open.

        """
        if isinstance(bounds, str):
            msg = (
                'First argument should be a list or tuple. If you wish to '
                'initialize an interval from string, use from_string factory '
                'method.'
            )
            raise TypeError(msg)

        # Intervals are immutable, so __setattr__ refuses assignments; the
        # attributes are set here, once, with object.__setattr__.
        if step is None and isinstance(bounds, type(self)):
            # IntInterval(other) holds the same values as other.
            step = bounds.step
        if step is not None:
            object.__setattr__(self, 'step', step)
        lower, upper, parsed_lower_inc, parsed_upper_inc = self.parser(
            bounds, lower_inc=lower_inc, upper_inc=upper_inc,
        )
        lower = self._coerce_bound(lower, -inf)
        upper = self._coerce_bound(upper, inf)
        if lower > upper:
            raise RangeBoundsError(lower, upper)
        if lower == upper and not parsed_lower_inc and not parsed_upper_inc:
            msg = (
                'The bounds may be equal only if at least one of the bounds '
                'is closed.'
            )
            raise IllegalArgumentError(msg)

        # Round the bounds to the step inward, so that the interval holds
        # exactly the steps between the given bounds.
        rounded_lower = self._round_inward(lower, up=True)
        rounded_upper = self._round_inward(upper, up=False)
        if rounded_lower != lower:
            # (1, ... with step 2 holds 2, so it becomes [2, ...
            parsed_lower_inc = True
        if rounded_upper != upper:
            parsed_upper_inc = True
        if rounded_lower > rounded_upper:
            # No step lies between the bounds, as in [3, 3] with step 2.
            rounded_upper, parsed_upper_inc = rounded_lower, False
        object.__setattr__(self, '_lower', rounded_lower)
        object.__setattr__(self, '_upper', rounded_upper)
        object.__setattr__(self, 'lower_inc', parsed_lower_inc)
        object.__setattr__(self, 'upper_inc', parsed_upper_inc)

    @classmethod
    def open(
        cls,
        lower_bound: object,
        upper_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval that excludes both bounds."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=False,
            upper_inc=False,
            step=step,
        )

    @classmethod
    def closed(
        cls,
        lower_bound: object,
        upper_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval that includes both bounds."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=True,
            upper_inc=True,
            step=step,
        )

    @classmethod
    def open_closed(
        cls,
        lower_bound: object,
        upper_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval that excludes the lower bound only."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=False,
            upper_inc=True,
            step=step,
        )

    @classmethod
    def closed_open(
        cls,
        lower_bound: object,
        upper_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval that excludes the upper bound only."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=True,
            upper_inc=False,
            step=step,
        )

    @classmethod
    def greater_than(
        cls,
        lower_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval of the values above ``lower_bound``."""
        return cls(
            [lower_bound, inf],
            lower_inc=False,
            upper_inc=False,
            step=step,
        )

    @classmethod
    def at_least(
        cls,
        lower_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval of the values from ``lower_bound`` up."""
        return cls(
            [lower_bound, inf],
            lower_inc=True,
            upper_inc=False,
            step=step,
        )

    @classmethod
    def less_than(
        cls,
        upper_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval of the values below ``upper_bound``."""
        return cls(
            [-inf, upper_bound],
            lower_inc=False,
            upper_inc=False,
            step=step,
        )

    @classmethod
    def at_most(
        cls,
        upper_bound: object,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval of the values up to ``upper_bound``."""
        return cls(
            [-inf, upper_bound],
            lower_inc=False,
            upper_inc=True,
            step=step,
        )

    @classmethod
    def all(cls, *, step: D | None = None) -> Self:
        """Create an interval that contains every value."""
        return cls(
            [-inf, inf],
            lower_inc=False,
            upper_inc=False,
            step=step,
        )

    @classmethod
    def from_string(
        cls,
        bounds_string: str,
        *,
        step: D | None = None,
    ) -> Self:
        """Create an interval from a string, such as ``'[1, 5)'``."""
        bounds, lower_inc, upper_inc = IntervalStringParser().parse_string(
            bounds_string,
        )
        return cls(
            bounds, lower_inc=lower_inc, upper_inc=upper_inc, step=step,
        )

    def coerce_value(self, value: object) -> object:
        """Convert a bound to ``type``; ``None`` and ``''`` mean unbounded."""
        # A plain `not value` would also catch 0.
        if value is None or (isinstance(value, str) and not value):
            return None
        if is_infinite(value) or isinstance(value, self.type):
            return value
        if isinstance(value, str):
            return self.coerce_string(value)
        return self.coerce_obj(value)

    def coerce_string(self, value: str) -> object:
        """Convert a string bound to ``type``."""
        return self.construct(value)

    def coerce_obj(self, obj: object) -> object:
        """Convert a bound that isn't a string to ``type``."""
        return self.construct(obj)

    def construct(self, value: object) -> T:
        """Return ``type(value)``."""
        # mypy can't call type[T] when T is only known to be comparable.
        construct = cast('Callable[[object], T]', self.type)
        return construct(value)

    @property
    def lower(self) -> T | Infinity:
        """The lower bound, or ``-inf`` if there is none."""
        return self._lower

    @property
    def upper(self) -> T | Infinity:
        """The upper bound, or ``inf`` if there is none."""
        return self._upper

    def _coerce_bound(
        self, value: object, unbounded: Infinity,
    ) -> T | Infinity:
        """
        Return ``value`` as a bound, or ``unbounded`` for no bound.

        Returns:
            ``value`` converted to ``type``, an infinite ``value`` as it is,
            or ``unbounded`` if ``value`` is ``None`` or ``''``.

        Raises:
            InvalidBoundError: If ``value`` can't be converted to ``type``,
                or is NaN.

        """
        try:
            coerced = self.coerce_value(value)
        except InvalidBoundError:
            raise
        except (
            IntervalError, ValueError, TypeError, ArithmeticError,
        ) as error:
            # ArithmeticError covers decimal.InvalidOperation and
            # OverflowError.
            raise self._invalid_bound(value, str(error)) from error
        if coerced is None:
            return unbounded
        if isinstance(coerced, self.type):
            if isinstance(coerced, (float, Decimal)) and _is_nan(coerced):
                raise self._invalid_bound(value, 'NaN is not ordered')
            return coerced
        if is_infinite(coerced):
            return cast('Infinity', coerced)
        # The coerce_* hooks may leave values they can't convert as they
        # are, such as object() for IntInterval.
        raise self._invalid_bound(value)

    def _invalid_bound(
        self, value: object, reason: str = '',
    ) -> InvalidBoundError:
        """Return the error for a bound that ``type`` can't hold."""
        msg = (
            f'{value!r} is not a valid bound for {type(self).__name__}'
            f'{f": {reason}" if reason else ""}.'
        )
        return InvalidBoundError(msg)

    def _round_inward(self, value: T | Infinity, *, up: bool) -> T | Infinity:
        """
        Round a bound to the step, up for a lower bound, down for an upper.

        Returns:
            The step nearest ``value`` on the inner side, or ``value`` if
            the interval has no step or rounding leaves it as it is.

        """
        rounded = self.round_value_by_step(value)
        if self.step and (rounded < value if up else rounded > value):
            # round_value_by_step() rounds to the nearest step, which was on
            # the outer side; the next step inward is the one wanted. It is
            # rounded again so that float arithmetic leaves no error in it.
            moved = (operator.add if up else operator.sub)(rounded, self.step)
            rounded = self.round_value_by_step(moved)
        return rounded

    @override
    def __setattr__(self, name: str, value: object) -> None:
        """
        Refuse to change the interval; use ``replace()`` instead.

        Raises:
            AttributeError: Always. Changing an interval in a set or used as
                a dict key would change its hash.

        """
        msg = (
            f'{type(self).__name__} is immutable; use replace() to make a '
            'changed copy.'
        )
        raise AttributeError(msg)

    @override
    def __delattr__(self, name: str) -> None:
        """
        Refuse to delete attributes of the interval.

        Raises:
            AttributeError: Always.

        """
        msg = f'{type(self).__name__} is immutable.'
        raise AttributeError(msg)

    def replace(
        self,
        *,
        lower: object = _KEEP,
        upper: object = _KEEP,
        lower_inc: bool | None = None,
        upper_inc: bool | None = None,
        step: D | None = None,
    ) -> Self:
        """
        Return a copy of the interval with the given parts changed.

        Pass ``None`` as ``lower`` or ``upper`` for an unbounded end.

            >>> interval = IntInterval.from_string('[1, 5)')
            >>> interval.replace(upper=10)
            IntInterval('[1, 10)')
            >>> interval.replace(lower=None, upper_inc=True)
            IntInterval('[, 5]')

        Returns:
            A new interval of the same class.

        """
        return type(self)(
            [
                self.lower if lower is _KEEP else lower,
                self.upper if upper is _KEEP else upper,
            ],
            lower_inc=self.lower_inc if lower_inc is None else lower_inc,
            upper_inc=self.upper_inc if upper_inc is None else upper_inc,
            step=self.step if step is None else step,
        )

    def round_value_by_step(  # ruff: ignore[unused-self]: subclass hook.
        self, value: T | Infinity,
    ) -> T | Infinity:
        """Return ``value`` rounded to ``step``; subclasses do the rounding."""
        return value

    @property
    def is_open(self) -> bool:
        """
        Whether the interval excludes both of its bounds.

        Examples::

            >>> range = Interval.from_string('(23, 45)')
            >>> range.is_open
            True

            >>> range = Interval.from_string('[23, 45]')
            >>> range.is_open
            False

        """
        return not self.lower_inc and not self.upper_inc

    @property
    def is_closed(self) -> bool:
        """
        Whether the interval includes both of its bounds.

        Examples::

            >>> range = Interval.from_string('(23, 45)')
            >>> range.is_closed
            False

            >>> range = Interval.from_string('[23, 45]')
            >>> range.is_closed
            True

        """
        return bool(self.lower_inc and self.upper_inc)

    @override
    def __str__(self) -> str:
        """Return the interval in bracket notation, such as ``'[1, 5)'``."""
        opening = '[' if self.lower_inc else '('
        closing = ']' if self.upper_inc else ')'
        lower = '' if is_infinite(self.lower) else str(self.lower)
        upper = '' if is_infinite(self.upper) else f' {self.upper}'
        return f'{opening}{lower},{upper}{closing}'

    def equals(self, other: AbstractInterval[T, D]) -> bool:
        """Return whether ``other`` has the same bounds, type and step."""
        return (
            self.lower == other.lower and
            self.upper == other.upper and
            self.lower_inc == other.lower_inc and
            self.upper_inc == other.upper_inc and
            self.type == other.type and
            self.step == other.step
        )

    @override
    def __eq__(self, other: object) -> bool:
        """
        Return whether ``other`` is an interval holding the same values.

        All empty intervals of a type are equal, whatever their bounds:

            >>> IntInterval.from_string('[5, 5)') == IntInterval((2, 3))
            True

        Only intervals are compared. A value, list or tuple is never equal
        to an interval, even one built from it; use ``in`` for a value:

            >>> IntInterval([3, 3]) == 3, 3 in IntInterval([3, 3])
            (False, True)

        Returns:
            ``True`` if the intervals hold the same values, and
            ``NotImplemented`` if ``other`` isn't an interval.

        """
        # Equal objects must hash equally. IntInterval([2, 2]) equalled both
        # 2 and the tuple (1, 3), and no hash can match both of theirs.
        if not isinstance(other, AbstractInterval):
            return NotImplemented
        if self.empty or other.empty:
            return self.empty and other.empty and self.type == other.type
        # Only discrete intervals can be canonicalized. A discrete and a
        # continuous interval differ in type, so equals() rejects them.
        if self.discrete and other.discrete:
            return canonicalize(self).equals(canonicalize(other))
        return self.equals(other)

    @override
    def __hash__(self) -> int:
        """Hash the interval consistently with ``==``."""
        if self.empty:
            return hash((self.type, 'empty'))
        # Equal discrete intervals, such as [1, 4] and [1, 5), have the same
        # canonical form.
        interval = canonicalize(self) if self.discrete else self
        return hash((
            interval.upper,
            interval.lower,
            interval.upper_inc,
            interval.lower_inc,
            interval.type,
            interval.step,
        ))

    @override
    def __ne__(self, other: object) -> bool:
        """Return the negation of ``==``."""
        return not (self == other)

    @coerce_interval
    def __gt__(self, other: Self) -> bool:
        """Return whether both bounds are above ``other``'s."""
        return bool(self.lower > other.lower and self.upper > other.upper)

    @coerce_interval
    def __lt__(self, other: Self) -> bool:
        """Return whether both bounds are below ``other``'s."""
        return bool(self.lower < other.lower and self.upper < other.upper)

    @coerce_interval
    def __ge__(self, other: Self) -> bool:
        """Return whether the intervals are equal or this one is greater."""
        return bool(self == other or self > other)

    @coerce_interval
    def __le__(self, other: Self) -> bool:
        """Return whether the intervals are equal or this one is less."""
        return bool(self == other or self < other)

    def __contains__(self, other: object) -> bool:
        """
        Return whether ``other`` lies within this interval.

        ``other`` can be a value, an interval, or anything an interval can be
        built from:

            >>> 3 in IntInterval([1, 5])
            True
            >>> IntInterval([2, 3]) in IntInterval([1, 5])
            True

        Returns:
            ``True`` if every value of ``other`` is in this interval.

        """
        # A value of the bound type is compared with the bounds directly.
        # Building an interval from it, as for other values, is about ten
        # times slower and gives the same result (#32).
        if isinstance(other, self.type) and not isinstance(
            other, AbstractInterval,
        ):
            return self._contains_value(other)
        # Building an interval from another value would round it to the
        # step, so 5.0 would be in [0, 10] with step 2. Such values are
        # converted and compared directly instead.
        if self.step:
            value = self._as_bound_value(other)
            if value is not None:
                return self._contains_value(value)
        try:
            return self._contains_interval(other)
        except _OperandError:
            # Like range(), an interval holds nothing that isn't one of
            # its values: None in IntInterval([1, 5]) is False.
            return False

    def _as_bound_value(self, other: object) -> T | None:
        """
        Convert a value that isn't an interval to the bound type.

        Returns:
            ``other`` as the bound type, or ``None`` if it is an interval,
            a list or tuple, infinite, or can't be converted.

        """
        if isinstance(other, (AbstractInterval, list, tuple)) or (
            is_infinite(other)
        ):
            return None
        # A float converts as it is written, as in step rounding, so 0.3 is
        # Decimal('0.3') rather than 0.29999999999999998889...
        source = _to_decimal(other) if isinstance(other, float) else other
        try:
            return self.construct(source)
        except (ValueError, TypeError, OverflowError, ArithmeticError):
            return None

    def _shared_step(self, other: AbstractInterval[T, D]) -> D | None:
        """
        Return the step for an interval made from this one and ``other``.

        Returns:
            The step both intervals have, or ``None`` for the class default
            if they differ: the sum of [0, 10] with step 2 and [1, 5] with
            step 1 holds odd numbers too.

        """
        return self.step if self.step == other.step else None

    def _on_step(self, value: T | Infinity) -> bool:
        """
        Return whether ``value`` is one of the steps of the interval.

        Number intervals round their bounds to multiples of the step, so a
        value is one of their steps if rounding leaves it as it is. Other
        intervals don't round, and hold every value between their bounds.

        Returns:
            ``True`` if rounding ``value`` to the step doesn't change it.

        """
        return bool(self.round_value_by_step(value) == value)

    def _steps_fit(self, other: AbstractInterval[T, D]) -> bool:
        """Return whether all values of ``other`` are this one's steps."""
        if not self.step or self.step == other.step or other.empty:
            # Bounds are rounded to multiples of the step, so an interval
            # with the same step holds only multiples of it.
            return True
        if other.discrete:
            closed = canonicalize(other, lower_inc=True, upper_inc=True)
            if closed.degenerate:
                return self._on_step(closed.lower)
            # Bounds are multiples of the step, so other's values are
            # multiples of other.step, and of this step if other.step is.
            other_step = cast('T', other.step)
            return self._on_step(other_step) and all(
                self._on_step(bound)
                for bound in (closed.lower, closed.upper)
                if not is_infinite(bound)
            )
        # A continuous interval holds values between the steps, unless it
        # holds a single value.
        return other.degenerate and self._on_step(other.lower)

    def _contains_value(self, value: T) -> bool:
        """Return whether ``value`` is one of the interval's values."""
        if not self._on_step(value):
            return False
        above_lower = (
            self.lower <= value if self.lower_inc else self.lower < value
        )
        return above_lower and (
            value <= self.upper if self.upper_inc else value < self.upper
        )

    @coerce_argument
    def _contains_interval(self, other: Self) -> bool:
        """Return whether the interval ``other`` lies within this one."""
        lower_op = (
            operator.le
            if self.lower_inc or not other.lower_inc
            else operator.lt
        )

        upper_op = (
            operator.ge
            if self.upper_inc or not other.upper_inc
            else operator.gt
        )
        return bool(
            lower_op(self.lower, other.lower) and
            upper_op(self.upper, other.upper),
        ) and (
            # Values that aren't intervals were compared as they are.
            not isinstance(other, AbstractInterval) or self._steps_fit(other)
        )

    @property
    def discrete(self) -> bool:
        """Whether the interval has a ``step``, so it holds discrete values."""
        return self.step is not None

    @property
    def length(self) -> D | Infinity | int:
        """The distance between the bounds, measured between closed bounds."""
        if self.discrete:
            if not self:
                return 0
            # canonicalize() closes finite bounds only; infinite ones keep
            # their flag, and the distance to them is infinite anyway.
            open_lower = not self.lower_inc and not is_infinite(self.lower)
            open_upper = not self.upper_inc and not is_infinite(self.upper)
            if open_lower or open_upper:
                return canonicalize(
                    self, lower_inc=True, upper_inc=True,
                ).length
        # Bounds subtract to D, which mypy can't express for a generic T.
        distance = operator.sub(self.upper, self.lower)
        return cast('D | Infinity', abs(distance))

    @property
    def radius(self) -> float | Infinity:
        """Half the length."""
        if self.length == inf:
            return inf
        # Only numeric intervals have a radius.
        return float(cast('SupportsFloat', self.length)) / 2

    @property
    def degenerate(self) -> bool:
        """Whether the bounds are equal, so it holds one value or none."""
        return bool(self.upper == self.lower)

    @property
    def empty(self) -> bool:
        """Whether the interval contains no values."""
        if self.discrete and not self.degenerate:
            return bool(
                operator.sub(self.upper, self.lower) == self.step
                and not (self.upper_inc or self.lower_inc),
            )
        return (
            self.upper == self.lower
            and not (self.lower_inc and self.upper_inc)
        )

    def __bool__(self) -> bool:
        """Return whether the interval contains any values."""
        return not self.empty

    def __len__(self) -> int:
        """
        Return how many values a discrete, bounded interval holds.

            >>> len(IntInterval.from_string('(1, 5]'))
            4
            >>> len(IntInterval([0, 10], step=5))
            3

        ``length`` is the distance between the bounds instead. An interval
        without a step, or without a bound, raises ``TypeError``.

        Returns:
            The number of steps from the lowest value to the highest, plus
            one, or 0 if the interval is empty.

        """
        self._check_countable()
        if self.empty:
            return 0
        closed = canonicalize(self, lower_inc=True, upper_inc=True)
        steps = operator.truediv(
            operator.sub(closed.upper, closed.lower), self.step,
        )
        # Float steps leave a remainder, such as 10.000000000000002 steps
        # of 0.1 from 0 to 1; values are on the step, so round it.
        return round(cast('float', steps)) + 1

    def __iter__(self) -> Iterator[T]:
        """
        Iterate over the values of a discrete, bounded interval, in order.

            >>> list(IntInterval.from_string('(1, 5]'))
            [2, 3, 4, 5]
            >>> list(FloatInterval([0, 0.3], step=0.1))
            [0.0, 0.1, 0.2, 0.3]

        An interval without a step, or without a bound, raises ``TypeError``.

        Returns:
            An iterator over the values.

        """
        # Checked here rather than in a generator, so that iter() raises
        # rather than the first next().
        count = len(self)
        if not count:
            return iter(())
        lower = canonicalize(self, lower_inc=True, upper_inc=True).lower
        # Each value is computed from the lower bound, and rounded to the
        # step, so float steps don't add up errors.
        return (
            cast('T', self.round_value_by_step(
                operator.add(lower, operator.mul(self.step, index)),
            ))
            for index in range(count)
        )

    def _check_countable(self) -> None:
        """
        Check that the interval holds a finite number of values.

        Raises:
            TypeError: If it isn't discrete or is unbounded.

        """
        if not self.discrete:
            msg = (
                f"{type(self).__name__} has no step, so its values can't "
                'be counted or iterated.'
            )
            raise TypeError(msg)
        if not self.empty and (
            is_infinite(self.lower) or is_infinite(self.upper)
        ):
            msg = 'An unbounded interval holds infinitely many values.'
            raise TypeError(msg)

    @property
    def centre(self) -> float:
        """The midpoint between the bounds."""
        # Only numeric intervals have a centre.
        total = operator.add(self.lower, self.upper)
        return float(cast('SupportsFloat', total)) / 2

    @override
    def __repr__(self) -> str:
        """Return a representation such as ``IntInterval('[1, 5)')``."""
        return f'{self.__class__.__name__}({str(self)!r})'

    @property
    def hyphenized(self) -> str:
        """
        The interval in hyphen notation, such as ``'1 - 5'``.

        ``from_string()`` reads it back. An interval without an upper bound
        is written with a trailing hyphen; like all hyphen ranges, it reads
        back with both ends closed, so whether infinity itself is in the
        interval isn't kept:

            >>> IntInterval.at_least(-3).hyphenized
            '-3 -'
            >>> IntInterval.from_string('-3 -')
            IntInterval('[-3,]')

        Raises:
            TypeError: If the interval is not discrete, is empty, or has
                no lower bound: ``' - 3'`` would read back as ``-3``.

        """
        if not self.discrete:
            msg = 'Only discrete intervals have hyphenized format.'
            raise TypeError(msg)
        if self.empty:
            msg = 'Empty intervals have no hyphenized format.'
            raise TypeError(msg)
        if is_infinite(self.lower):
            msg = 'Intervals without a lower bound have no hyphenized format.'
            raise TypeError(msg)
        c = canonicalize(self, lower_inc=True, upper_inc=True)

        if c.lower != c.upper:
            lower = '' if is_infinite(c.lower) else str(c.lower)
            upper = '' if is_infinite(c.upper) else f' {c.upper}'
            return f'{lower} -{upper}'
        return str(c.lower)

    @coerce_interval
    def __add__(self, other: Self) -> Self:
        """
        Add intervals: [a, b] + [c, d] = [a + c, b + d].

        A bound of the sum is included only if both bounds it is the sum of
        are, and adding an empty interval gives an empty one:

            >>> FloatInterval.from_string('(1, 3]') + FloatInterval([0, 1])
            FloatInterval('(1.0, 4.0]')

        Returns:
            The sum, as an interval of the same class.

        """
        first, second = _closed_operands(self, other)
        bounds = [
            operator.add(first.lower, second.lower),
            operator.add(first.upper, second.upper),
        ]
        if self.empty or other.empty:
            return self if self.empty else other
        return self.__class__(
            bounds,
            lower_inc=first.lower_inc and second.lower_inc,
            upper_inc=first.upper_inc and second.upper_inc,
            step=self._shared_step(other),
        )

    __radd__ = __add__

    @coerce_interval
    def __sub__(self, other: Self) -> Self:
        """
        Subtract intervals: [a, b] - [c, d] = [a - d, b - c].

        A bound of the difference is included only if both bounds it comes
        from are:

            >>> FloatInterval.from_string('(1, 5)') - 1
            FloatInterval('(0.0, 4.0)')

        Returns:
            The difference, as an interval of the same class.

        """
        return _subtract(self, other)

    @coerce_argument
    def glb(self, other: Self) -> Self:
        """
        Return the greatest lower bound of the intervals.

        This is the bound in the order where an interval is less than another
        if both of its bounds are lower, not the greatest of the lower bounds:
        ``glb([a1, a2], [b1, b2])`` is ``[min(a1, b1), min(a2, b2)]``.
        Each bound keeps the inclusiveness of the interval it came from.

            >>> IntInterval([1, 9]).glb(IntInterval([2, 10]))
            IntInterval('[1, 9]')
            >>> FloatInterval([2, 10]).glb(FloatInterval((1, 9)))
            FloatInterval('(1.0, 9.0)')

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The greatest lower bound, as an interval of the same class.

        """
        # At equal values, [1 starts before (1, and 1) ends before 1].
        lower, lower_inc = _pick_bound(
            (self.lower, self.lower_inc),
            (other.lower, other.lower_inc),
            first_wins=operator.lt,
            inc_on_tie=self.lower_inc or other.lower_inc,
        )
        upper, upper_inc = _pick_bound(
            (self.upper, self.upper_inc),
            (other.upper, other.upper_inc),
            first_wins=operator.lt,
            inc_on_tie=self.upper_inc and other.upper_inc,
        )
        return self.__class__(
            [lower, upper],
            lower_inc=lower_inc,
            upper_inc=upper_inc,
            step=self._shared_step(other),
        )

    @coerce_argument
    def lub(self, other: Self) -> Self:
        """
        Return the least upper bound of the intervals.

        This is the bound in the order where an interval is less than another
        if both of its bounds are lower, not the least of the upper bounds:
        ``lub([a1, a2], [b1, b2])`` is ``[max(a1, b1), max(a2, b2)]``.
        Each bound keeps the inclusiveness of the interval it came from.

            >>> IntInterval([1, 9]).lub(IntInterval([2, 10]))
            IntInterval('[2, 10]')
            >>> FloatInterval([2, 10]).lub(FloatInterval((1, 9)))
            FloatInterval('[2.0, 10.0]')

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The least upper bound, as an interval of the same class.

        """
        # At equal values, (1 starts after [1, and 1] ends after 1).
        lower, lower_inc = _pick_bound(
            (self.lower, self.lower_inc),
            (other.lower, other.lower_inc),
            first_wins=operator.gt,
            inc_on_tie=self.lower_inc and other.lower_inc,
        )
        upper, upper_inc = _pick_bound(
            (self.upper, self.upper_inc),
            (other.upper, other.upper_inc),
            first_wins=operator.gt,
            inc_on_tie=self.upper_inc or other.upper_inc,
        )
        return self.__class__(
            [lower, upper],
            lower_inc=lower_inc,
            upper_inc=upper_inc,
            step=self._shared_step(other),
        )

    @coerce_argument
    def inf(self, other: Self) -> Self:
        """
        Return the infimum of the intervals, which is their intersection.

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The intersection, as an interval of the same class.

        """
        return self & other

    @coerce_argument
    def sup(self, other: Self) -> Self:
        """
        Return the supremum of the intervals, which is their union.

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The union, as an interval of the same class.

        """
        return self | other

    @coerce_interval
    def __rsub__(self, other: Self) -> Self:
        """
        Subtract this interval from ``other``.

        Returns:
            The difference, as an interval of the same class.

        """
        return _subtract(other, self)

    @coerce_interval
    def __and__(self, other: Self) -> Self:
        """
        Intersect two intervals.

        Like the other operators, it takes anything an interval can be
        built from, on either side:

            >>> IntInterval([1, 5]) & [2, 9]
            IntInterval('[2, 5]')

        Intervals with no values in common, whether they only touch or
        lie apart, intersect in an empty interval. Check for one with
        ``.empty`` or ``if interval:``.

            >>> result = FloatInterval([0, 5]) & FloatInterval((5, 15))
            >>> result.empty, bool(result)
            (True, False)
            >>> IntInterval([1, 3]) & IntInterval([7, 9])
            IntInterval('[3, 3)')

        Returns:
            The values in both intervals, as an interval of the same class.
            It may be empty.

        """
        if not isinstance(other, AbstractInterval):
            return NotImplemented
        # The intersection with an empty interval is empty, wherever its
        # bounds happen to be.
        if self.empty:
            return self
        if other.empty:
            return self.__class__(other)
        if not self.is_connected(other):
            # Empty, at the end of the lower interval, which is finite
            # since there is a gap after it. All empty intervals are
            # equal, so where it is matters only to str() and the bounds.
            end = min(self.upper, other.upper)
            return self.__class__(
                [end, end],
                lower_inc=True,
                upper_inc=False,
                step=self._shared_step(other),
            )

        lower = max(self.lower, other.lower)
        upper = min(self.upper, other.upper)

        if self.lower < other.lower:
            lower_inc = other.lower_inc
        elif self.lower > other.lower:
            lower_inc = self.lower_inc
        else:
            lower_inc = self.lower_inc and other.lower_inc

        if self.upper > other.upper:
            upper_inc = other.upper_inc
        elif self.upper < other.upper:
            upper_inc = self.upper_inc
        else:
            upper_inc = self.upper_inc and other.upper_inc

        if lower > upper:
            # Discrete intervals with nothing between them, such as [1, 2]
            # and [3, 5], are connected but their bounds cross. In canonical
            # form, [1, 3) and [3, 6), they meet in the empty range [3, 3).
            return canonicalize(self) & canonicalize(other)

        return self.__class__(
            [lower, upper],
            lower_inc=lower_inc,
            upper_inc=upper_inc,
            step=self._shared_step(other),
        )

    __rand__ = __and__

    @coerce_interval
    def __or__(self, other: Self) -> Self:
        """
        Unite two connected intervals.

        Like ``&``, it takes anything an interval can be built from, on
        either side.

        An empty interval adds no values, so it can be united with any
        interval, wherever its bounds are:

            >>> IntInterval([1, 2]) | IntInterval.from_string('[5, 5)')
            IntInterval('[1, 2]')

        Returns:
            The values in either interval, as an interval of the same class.

        Raises:
            IllegalArgumentError: If the intervals are not connected.

        """
        if not isinstance(other, AbstractInterval):
            return NotImplemented
        if other.empty:
            return self
        if self.empty:
            return self.__class__(other)
        if not self.is_connected(other):
            msg = 'Union is not continuous.'
            raise IllegalArgumentError(msg)
        lower = min(self.lower, other.lower)
        upper = max(self.upper, other.upper)

        if self.lower < other.lower:
            lower_inc = self.lower_inc
        elif self.lower > other.lower:
            lower_inc = other.lower_inc
        else:
            lower_inc = self.lower_inc or other.lower_inc

        if self.upper > other.upper:
            upper_inc = self.upper_inc
        elif self.upper < other.upper:
            upper_inc = other.upper_inc
        else:
            upper_inc = self.upper_inc or other.upper_inc

        return self.__class__(
            [lower, upper],
            lower_inc=lower_inc,
            upper_inc=upper_inc,
            step=self._shared_step(other),
        )

    __ror__ = __or__

    @coerce_argument
    def overlaps(self, other: Self) -> bool:
        """
        Return whether the intervals have a value in common.

        Unlike ``is_connected()``, intervals that only touch don't overlap:

            >>> IntInterval([1, 5]).overlaps([5, 9])
            True
            >>> FloatInterval.from_string('[1, 5)').overlaps([5, 9])
            False

        Returns:
            ``True`` if some value is in both intervals.

        """
        return not (self & other).empty

    @coerce_argument
    def difference(self, other: Self) -> tuple[Self, ...]:
        """
        Return the values of this interval that aren't in ``other``.

        The result is a tuple of no, one or two intervals, because taking
        an interval out of the middle leaves two:

            >>> IntInterval([1, 10]).difference([4, 5])
            (IntInterval('[1, 4)'), IntInterval('(5, 10]'))
            >>> IntInterval([1, 10]).difference([5, 20])
            (IntInterval('[1, 5)'),)
            >>> IntInterval([1, 10]).difference(IntInterval.all())
            ()

        ``-`` subtracts values instead: ``[1, 10] - [4, 5]`` is
        ``[-4, 6]``.

        Returns:
            The non-empty intervals of the same class, in order, that
            together hold exactly the values of this interval not in
            ``other``.

        Raises:
            IllegalArgumentError: If the intervals have different steps;
                the values left over wouldn't make up intervals.

        """
        if self.step != other.step:
            msg = 'Only intervals with the same step have a difference.'
            raise IllegalArgumentError(msg)
        if self.empty or not self.overlaps(other):
            return () if self.empty else (self,)
        parts = []
        if self.lower < other.lower or (
            self.lower == other.lower and
            self.lower_inc and not other.lower_inc
        ):
            parts.append(self.__class__(
                [self.lower, other.lower],
                lower_inc=self.lower_inc,
                upper_inc=not other.lower_inc,
                step=self.step,
            ))
        if self.upper > other.upper or (
            self.upper == other.upper and
            self.upper_inc and not other.upper_inc
        ):
            parts.append(self.__class__(
                [other.upper, self.upper],
                lower_inc=not other.upper_inc,
                upper_inc=self.upper_inc,
                step=self.step,
            ))
        return tuple(part for part in parts if not part.empty)

    def is_connected(self, other: AbstractInterval[T, D]) -> bool:
        """
        Return whether some, possibly empty, range is in both intervals.

        For example:

        * [1, 3] and [5, 7] are not connected
        * [5, 7] and [1, 3] are not connected
        * [2, 4) and [3, 5) are connected, because both enclose [3, 4)
        * [1, 3) and [3, 5) are connected, because both enclose the empty range
          [3, 3)
        * [1, 3) and (3, 5) are not connected

        Discrete intervals are compared in canonical form, so integer
        intervals with no integer between them are connected:

            >>> IntInterval.from_string('(1, 2]').is_connected(
            ...     IntInterval([3, 5]),
            ... )
            True

        Returns:
            ``True`` if the intervals are connected.

        """
        if self.discrete and other.discrete:
            # (1, 2] and [3, 5] become [2, 3) and [3, 6), which share the
            # empty range [3, 3).
            return _bounds_connected(canonicalize(self), canonicalize(other))
        return _bounds_connected(self, other)


class NumberInterval[T: Comparable, D](AbstractInterval[T, D]):
    """An interval of numbers, rounded to ``step`` when one is set."""

    @override
    def round_value_by_step(self, value: T | Infinity) -> T | Infinity:
        """
        Return ``value`` rounded to the nearest multiple of ``step``.

        The arithmetic is in Decimal, so values already on the step grid
        stay exactly as they are. Halves round away from zero.

            >>> DecimalInterval(
            ...     [Decimal('0.3'), Decimal('0.9')], step=Decimal('0.3'),
            ... ).upper
            Decimal('0.9')

        Returns:
            The rounded value, or ``value`` itself if it is infinite or
            there is no step.

        """
        if not self.step or is_infinite(value):
            return value
        step = _to_decimal(self.step)
        steps = (_to_decimal(value) / step).to_integral_value(
            rounding=ROUND_HALF_UP,
        )
        rounded = steps * step
        # -0.3 rounds to Decimal('-0'); return zero without the sign.
        return self.construct(rounded or abs(rounded))

    @override
    def _on_step(self, value: T | Infinity) -> bool:
        """
        Return whether ``value`` is a multiple of the step.

        Returns:
            ``True`` if rounding ``value`` to the step doesn't change it.

        """
        # Integers need no Decimal arithmetic; `in` checks every value.
        if isinstance(value, int) and isinstance(self.step, int):
            return not value % self.step
        return super()._on_step(value)


class IntInterval(NumberInterval[int, int]):
    """An interval of integers."""

    step: int | None = 1
    type = int

    @override
    def coerce_obj(
        self, obj: object,
    ) -> object:
        """
        Convert ``obj`` to int, if it is a whole number.

            >>> IntInterval([3.0, Decimal('5.00')])
            IntInterval('[3, 5]')

        Returns:
            ``obj`` as an int, or unchanged if it isn't a float or Decimal.

        Raises:
            InvalidBoundError: If ``obj`` has a fractional part, such as 3.5.

        """
        if isinstance(obj, numbers.Integral):
            # bool, and integer types such as NumPy's.
            return int(obj)
        if isinstance(obj, (numbers.Real, Decimal)):
            # math.trunc() raises ValueError for NaN and OverflowError for
            # infinity, which _coerce_bound() turns into InvalidBoundError.
            whole = math.trunc(obj)
            if obj != whole:
                msg = (
                    f'Could not coerce {obj} to int. Decimal places would '
                    'be lost.'
                )
                raise InvalidBoundError(msg)
            return whole
        return obj

    def __int__(self) -> int:
        """
        Return the single value of a degenerate interval.

        Returns:
            The value both bounds share.

        Raises:
            TypeError: If the interval is empty or holds more than one value.

        """
        if self.empty:
            msg = 'Empty intervals cannot be coerced to integers'
            raise TypeError(msg)
        if self.lower != self.upper:
            msg = (
                'Only intervals containing single point can be coerced to'
                ' integers'
            )
            raise TypeError(msg)
        lower = self.lower
        if isinstance(lower, Infinity):
            msg = 'Infinite intervals cannot be coerced to integers'
            raise TypeError(msg)
        return lower


class DateInterval(AbstractInterval[date, timedelta]):
    """An interval of dates, with a step of one day."""

    step: timedelta | None = timedelta(days=1)
    type = date

    @override
    def coerce_string(self, value: str) -> date:
        """
        Parse an ISO 8601 date such as ``'2000-01-31'``.

            >>> DateInterval.from_string('[2000-01-01, 2000-02-01)')
            DateInterval('[2000-01-01, 2000-02-01)')

        Returns:
            The date.

        """
        return date.fromisoformat(value)

    @override
    def coerce_value(self, value: object) -> object:
        """
        Convert a bound to a date; a datetime becomes its date.

            >>> DateInterval([datetime(2000, 1, 1, 12), datetime(2000, 1, 3)])
            DateInterval('[2000-01-01, 2000-01-03]')

        Returns:
            The date, or ``None`` for no bound.

        """
        # datetime is a subclass of date, so it would be kept as it is,
        # and dates and datetimes can't be compared.
        if isinstance(value, datetime):
            return value.date()
        return super().coerce_value(value)


class DateTimeInterval(AbstractInterval[datetime, timedelta]):
    """An interval of datetimes."""

    type = datetime

    @override
    def coerce_string(self, value: str) -> datetime:
        """
        Parse an ISO 8601 datetime such as ``'2000-01-31 12:30:00'``.

            >>> DateTimeInterval.from_string('[2000-01-01 08:00, 2000-01-02)')
            DateTimeInterval('[2000-01-01 08:00:00, 2000-01-02 00:00:00)')

        Returns:
            The datetime.

        """
        return datetime.fromisoformat(value)


class FloatInterval(NumberInterval[float, float]):
    """An interval of floats."""

    type = float


class DecimalInterval(NumberInterval[Decimal, Decimal]):
    """An interval of decimals."""

    type = Decimal


def _written_as_floats(bounds: object) -> bool:
    """
    Return whether the bounds are written with decimal places.

    ``IntInterval`` accepts whole floats and Decimals such as ``3.0``, but
    ``Interval([1.0, 2.0])`` should still guess a float interval.

    Returns:
        ``True`` if a finite bound is a float, or a Decimal that ``str()``
        writes differently from the int it equals, such as ``2.0``.

    """
    try:
        lower, upper, _, _ = AbstractInterval.parser(bounds)
    except (AttributeError, TypeError, ValueError):
        # Bounds the interval classes reject anyway. A plain string has
        # lower() and upper() methods, so the parser takes it for an
        # interval and fails on lower_inc.
        return False
    for value in (lower, upper):
        if is_infinite(value):
            continue
        if isinstance(value, float):
            return True
        if isinstance(value, Decimal) and (
            not value.is_finite() or str(int(value)) != str(value)
        ):
            return True
    return False


class IntervalFactory:
    """Create an interval of the first type that accepts the bounds."""

    interval_classes: ClassVar[list[type[AbstractInterval[Any, Any]]]] = [
        IntInterval,
        FloatInterval,
        DecimalInterval,
        DateTimeInterval,
        DateInterval,
    ]
    #: The classes from_string() tries, in order. Dates come before
    #: datetimes, which also parse plain dates.
    string_interval_classes: ClassVar[
        list[type[AbstractInterval[Any, Any]]]
    ] = [
        IntInterval,
        FloatInterval,
        DateInterval,
        DateTimeInterval,
    ]

    def __call__(
        self,
        bounds: object,
        *,
        lower_inc: bool | None = None,
        upper_inc: bool | None = None,
        step: object = None,
    ) -> AbstractInterval[Any, Any]:
        """
        Create an interval from bounds, guessing its type.

        Returns:
            An interval of the first class in ``interval_classes`` that
            accepts the bounds.

        Raises:
            IntervalError: If no interval class accepts them.

        """
        written_as_floats = _written_as_floats(bounds)
        for interval_class in self.interval_classes:
            if written_as_floats and issubclass(interval_class, IntInterval):
                continue
            try:
                return interval_class(
                    bounds,
                    lower_inc=lower_inc,
                    upper_inc=upper_inc,
                    step=step,
                )
            except (IntervalError, TypeError):
                pass
        msg = 'Could not initialize interval.'
        raise IntervalError(msg)

    @classmethod
    def from_string(cls, value: str) -> AbstractInterval[Any, Any]:
        """
        Create an interval from a string, guessing its type.

            >>> Interval.from_string('[1, 5)')
            IntInterval('[1, 5)')
            >>> Interval.from_string('[1.5, 2]')
            FloatInterval('[1.5, 2.0]')
            >>> Interval.from_string('[2000-01-01, 2000-02-01)')
            DateInterval('[2000-01-01, 2000-02-01)')

        Returns:
            An interval of the first class in ``string_interval_classes``
            that accepts the string.

        Raises:
            IntervalError: If no interval class accepts it.

        """
        for interval_class in cls.string_interval_classes:
            try:
                return interval_class.from_string(value)
            except (IntervalError, TypeError, ValueError):
                # int('1.5'), float('a') and date.fromisoformat('1') raise
                # ValueError; the next class may accept the string.
                pass
        msg = 'Could not initialize interval.'
        raise IntervalError(msg)


Interval = IntervalFactory()
