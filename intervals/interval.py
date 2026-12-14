"""
Interval types for ranges of comparable values.

Background reading:

- http://grouper.ieee.org/groups/1788/PositionPapers/ARITHYY.pdf
- http://grouper.ieee.org/groups/1788/PositionPapers/overlapping.pdf
- https://en.wikipedia.org/wiki/Interval_(mathematics)
"""

from __future__ import annotations

import contextlib
import operator
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from math import ceil, floor
from typing import Any, cast, ClassVar, TYPE_CHECKING, TypeVar

from infinity import inf, is_infinite

from .exc import IllegalArgument, IntervalException, RangeBoundsException
from .parser import IntervalParser, IntervalStringParser

IntervalT = TypeVar('IntervalT', bound='AbstractInterval')
F = TypeVar('F', bound=Callable[..., Any])

if TYPE_CHECKING:
    # typing.Self needs Python 3.11 and typing.override 3.12.
    from typing_extensions import override, Self
else:
    # typing.override needs Python 3.12; this only marks methods for mypy.
    def override(func: F) -> F:
        """Return ``func`` unchanged; mypy reads the real decorator."""
        return func


def is_number(number: Any) -> bool:
    """Return whether ``number`` is a float, int or Decimal."""
    return isinstance(number, (float, int, Decimal))


def py2round(value: Any) -> float:
    """
    Round values as in Python 2, for Python 3 compatibility.

    All x.5 values are rounded away from zero.

    In Python 3, this has changed to avoid bias: when x is even,
    rounding is towards zero, when x is odd, rounding is away
    from zero. Thus, in Python 3, round(2.5) results in 2,
    round(3.5) is 4.

    Python 3 also returns an int; Python 2 returns a float.

    Returns:
        ``value`` rounded to the nearest integer, as a float.

    """
    if value > 0:
        return float(floor(float(value) + 0.5))
    return float(ceil(float(value) - 0.5))


def canonicalize_lower(
    interval: AbstractInterval,
    *,
    inc: bool = True,
) -> tuple[Any, bool]:
    """Return the lower bound and flag, made inclusive if ``inc``."""
    if not interval.lower_inc and inc:
        return interval.lower + interval.step, True
    if not inc and interval.lower_inc:
        return interval.lower - interval.step, False
    return interval.lower, interval.lower_inc


def canonicalize_upper(
    interval: AbstractInterval,
    *,
    inc: bool = False,
) -> tuple[Any, bool]:
    """Return the upper bound and flag, made inclusive if ``inc``."""
    if not interval.upper_inc and inc:
        return interval.upper - interval.step, True
    if not inc and interval.upper_inc:
        return interval.upper + interval.step, False
    return interval.upper, interval.upper_inc


def canonicalize(
    interval: IntervalT,
    # Public API: callers may pass lower_inc/upper_inc positionally.
    # ruff: ignore[boolean-annotated-positional-parameter]
    # ruff: ignore[boolean-positional-parameter-default]
    lower_inc: bool = True,
    # ruff: ignore[boolean-annotated-positional-parameter]
    # ruff: ignore[boolean-positional-parameter-default]
    upper_inc: bool = False,
) -> IntervalT:
    """
    Convert a discrete interval to an equivalent one with the given bounds.

    For example, ``[1, 4]`` becomes ``[1, 5)`` with the default arguments.

    Returns:
        An interval of the same class with ``lower_inc`` and ``upper_inc``
        as requested, or ``interval`` itself if it is empty.

    Raises:
        TypeError: If ``interval`` is not discrete.

    """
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
    )


def coerce_interval(func: F) -> F:
    """Make an operator method accept anything an interval can hold."""
    def wrapper(self: Any, arg: Any) -> Any:
        # `arg in (inf, -inf)` would call inf.__eq__ first, which behaves
        # differently, so arg stays on the left of ==.
        if (
            # ruff: ignore[repeated-equality-comparison]
            isinstance(arg, (list, tuple, self.type, type(self))) or
            arg == inf or arg == -inf
        ):
            try:
                if arg is not None:
                    arg = type(self)(arg)
                return func(self, arg)
            except IntervalException:
                return NotImplemented
        with contextlib.suppress(ValueError, TypeError, OverflowError):
            arg = type(self)(self.type(arg))
        return func(self, arg)
    return cast('F', wrapper)


# ruff: ignore[too-many-public-methods]: the interval API is public.
class AbstractInterval:
    """
    An interval between two comparable bounds.

    Subclasses set ``type``, the type of the bounds, and ``step`` for
    discrete intervals.
    """

    step: Any = None
    type: Any = None
    parser = IntervalParser()

    def __init__(
        self,
        bounds: Any,
        # Public API: callers may pass lower_inc/upper_inc positionally.
        # ruff: ignore[boolean-annotated-positional-parameter]
        lower_inc: bool | None = None,
        # ruff: ignore[boolean-annotated-positional-parameter]
        upper_inc: bool | None = None,
        step: Any = None,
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
            RangeBoundsException: If the lower bound is above the upper.
            IllegalArgument: If the bounds are equal and both are open.

        """
        if isinstance(bounds, str):
            msg = (
                'First argument should be a list or tuple. If you wish to '
                'initialize an interval from string, use from_string factory '
                'method.'
            )
            raise TypeError(msg)

        if step is not None:
            self.step = step
        lower, upper, parsed_lower_inc, parsed_upper_inc = self.parser(
            bounds, lower_inc=lower_inc, upper_inc=upper_inc,
        )
        self.lower = lower
        self.upper = upper
        self.lower_inc: bool = parsed_lower_inc
        self.upper_inc: bool = parsed_upper_inc

        if self.lower > self.upper:
            raise RangeBoundsException(
                self.lower,
                self.upper,
            )
        if (
            self.lower == self.upper and
            not self.lower_inc and
            not self.upper_inc
        ):
            msg = (
                'The bounds may be equal only if at least one of the bounds '
                'is closed.'
            )
            raise IllegalArgument(msg)

    @classmethod
    def open(
        cls,
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval that excludes both bounds."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def closed(
        cls,
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval that includes both bounds."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=True,
            upper_inc=True,
            **kwargs,
        )

    @classmethod
    def open_closed(
        cls,
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval that excludes the lower bound only."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=False,
            upper_inc=True,
            **kwargs,
        )

    @classmethod
    def closed_open(
        cls,
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval that excludes the upper bound only."""
        return cls(
            [lower_bound, upper_bound],
            lower_inc=True,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def greater_than(
        cls,
        lower_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval of the values above ``lower_bound``."""
        return cls(
            [lower_bound, inf],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def at_least(
        cls,
        lower_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval of the values from ``lower_bound`` up."""
        return cls(
            [lower_bound, inf],
            lower_inc=True,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def less_than(
        cls,
        upper_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval of the values below ``upper_bound``."""
        return cls(
            [-inf, upper_bound],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def at_most(
        cls,
        upper_bound: Any,
        **kwargs: Any,
    ) -> Self:
        """Create an interval of the values up to ``upper_bound``."""
        return cls(
            [-inf, upper_bound],
            lower_inc=False,
            upper_inc=True,
            **kwargs,
        )

    @classmethod
    def all(cls, **kwargs: Any) -> Self:
        """Create an interval that contains every value."""
        return cls(
            [-inf, inf],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def from_string(
        cls,
        bounds_string: str,
        **kwargs: Any,
    ) -> Self:
        """Create an interval from a string, such as ``'[1, 5)'``."""
        return cls(
            *IntervalStringParser().parse_string(bounds_string),
            **kwargs,
        )

    def copy_args(self, interval: AbstractInterval) -> None:
        """Copy the bounds, inclusiveness and type of ``interval``."""
        self.lower_inc = interval.lower_inc
        self.upper_inc = interval.upper_inc
        self.lower = interval.lower
        self.upper = interval.upper
        self.type = interval.type

    def coerce_value(self, value: Any) -> Any:
        """Convert a bound to ``type``; ``None`` and ``''`` mean unbounded."""
        # `not value` would also catch 0.
        # ruff: ignore[compare-to-empty-string]
        if value is None or value == '':
            return None
        if is_infinite(value) or isinstance(value, self.type):
            return value
        if isinstance(value, str):
            return self.coerce_string(value)
        return self.coerce_obj(value)

    def coerce_string(self, value: str) -> Any:
        """Convert a string bound to ``type``."""
        return self.type(value)

    def coerce_obj(self, obj: Any) -> Any:
        """Convert a bound that isn't a string to ``type``."""
        return self.type(obj)

    @property
    def lower(self) -> Any:
        """The lower bound, or ``-inf`` if there is none."""
        return self._lower

    @lower.setter
    def lower(self, value: Any) -> None:
        value = self.coerce_value(value)
        if value is None:
            self._lower = -inf
        else:
            self._lower = self.round_value_by_step(value)

    @property
    def upper(self) -> Any:
        """The upper bound, or ``inf`` if there is none."""
        return self._upper

    @upper.setter
    def upper(self, value: Any) -> None:
        value = self.coerce_value(value)
        if value is None:
            self._upper = inf
        else:
            self._upper = self.round_value_by_step(value)

    def round_value_by_step(  # ruff: ignore[unused-self]: subclass hook.
        self, value: Any,
    ) -> Any:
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

    def equals(self, other: AbstractInterval) -> bool:
        """Return whether ``other`` has exactly the same bounds and type."""
        return (
            self.lower == other.lower and
            self.upper == other.upper and
            self.lower_inc == other.lower_inc and
            self.upper_inc == other.upper_inc and
            self.type == other.type
        )

    @override
    @coerce_interval
    def __eq__(self, other: object) -> bool:
        """Return whether ``other`` denotes the same interval."""
        # coerce_interval has turned other into an interval if it could;
        # anything else fails on the attribute access below.
        interval = cast('AbstractInterval', other)
        try:
            if self.discrete:
                return canonicalize(self).equals(canonicalize(interval))
            return self.equals(interval)
        except AttributeError:
            return NotImplemented

    @override
    def __hash__(self) -> int:
        """Hash the bounds, their inclusiveness and the type."""
        return (
            self.upper,
            self.lower,
            self.upper_inc,
            self.lower_inc,
            self.type,
        ).__hash__()

    @override
    def __ne__(self, other: object) -> bool:
        """Return the negation of ``==``."""
        return not (self == other)

    @coerce_interval
    def __gt__(self, other: Any) -> bool:
        """Return whether both bounds are above ``other``'s."""
        return bool(self.lower > other.lower and self.upper > other.upper)

    @coerce_interval
    def __lt__(self, other: Any) -> bool:
        """Return whether both bounds are below ``other``'s."""
        return bool(self.lower < other.lower and self.upper < other.upper)

    @coerce_interval
    def __ge__(self, other: Any) -> bool:
        """Return whether the intervals are equal or this one is greater."""
        return bool(self == other or self > other)

    @coerce_interval
    def __le__(self, other: Any) -> bool:
        """Return whether the intervals are equal or this one is less."""
        return bool(self == other or self < other)

    @coerce_interval
    def __contains__(self, other: Any) -> bool:
        """Return whether ``other`` lies within this interval."""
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
        )

    @property
    def discrete(self) -> bool:
        """Whether the interval has a ``step``, so it holds discrete values."""
        return self.step is not None

    @property
    def length(self) -> Any:
        """The distance between the bounds, measured between closed bounds."""
        if self.discrete:
            if not self:
                return 0
            if not self.lower_inc or not self.upper_inc:
                return canonicalize(
                    self, lower_inc=True, upper_inc=True,
                ).length
        return abs(self.upper - self.lower)

    @property
    def radius(self) -> Any:
        """Half the length."""
        if self.length == inf:
            return inf
        return float(self.length) / 2

    @property
    def degenerate(self) -> bool:
        """Whether the bounds are equal, so it holds one value or none."""
        return bool(self.upper == self.lower)

    @property
    def empty(self) -> bool:
        """Whether the interval contains no values."""
        if self.discrete and not self.degenerate:
            return (
                self.upper - self.lower == self.step
                and not (self.upper_inc or self.lower_inc)
            )
        return (
            self.upper == self.lower
            and not (self.lower_inc and self.upper_inc)
        )

    def __bool__(self) -> bool:
        """Return whether the interval contains any values."""
        return not self.empty

    @property
    def centre(self) -> float:
        """The midpoint between the bounds."""
        return float(self.lower + self.upper) / 2

    @override
    def __repr__(self) -> str:
        """Return a representation such as ``IntInterval('[1, 5)')``."""
        return f'{self.__class__.__name__}({str(self)!r})'

    @property
    def hyphenized(self) -> str:
        """
        The interval in hyphen notation, such as ``'1 - 5'``.

        Raises:
            TypeError: If the interval is not discrete.

        """
        if not self.discrete:
            msg = 'Only discrete intervals have hyphenized format.'
            raise TypeError(msg)
        c = canonicalize(self, lower_inc=True, upper_inc=True)

        if c.lower != c.upper:
            lower = '' if is_infinite(c.lower) else str(c.lower)
            upper = '' if is_infinite(c.upper) else f' {c.upper}'
            return f'{lower} -{upper}'
        return str(c.lower)

    @coerce_interval
    def __add__(self, other: Any) -> Self:
        """
        Add intervals: [a, b] + [c, d] = [a + c, b + d].

        Returns:
            The sum, as an interval of the same class.

        """
        return self.__class__(
            [
                self.lower + other.lower,
                self.upper + other.upper,
            ],
            lower_inc=self.lower_inc if self < other else other.lower_inc,
            upper_inc=self.upper_inc if self > other else other.upper_inc,
        )

    __radd__ = __add__

    @coerce_interval
    def __sub__(self, other: Any) -> Self:
        """
        Subtract intervals: [a, b] - [c, d] = [a - d, b - c].

        Returns:
            The difference, as an interval of the same class.

        """
        return self.__class__([
            self.lower - other.upper,
            self.upper - other.lower,
        ])

    @coerce_interval
    def glb(self, other: Any) -> Self:
        """
        Return the greatest lower bound of the intervals.

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The greatest lower bound, as an interval of the same class.

        """
        return self.__class__(
            [
                min(self.lower, other.lower),
                min(self.upper, other.upper),
            ],
            lower_inc=self.lower_inc if self < other else other.lower_inc,
            upper_inc=self.upper_inc if self > other else other.upper_inc,
        )

    @coerce_interval
    def lub(self, other: Any) -> Self:
        """
        Return the least upper bound of the intervals.

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The least upper bound, as an interval of the same class.

        """
        return self.__class__(
            [
                max(self.lower, other.lower),
                max(self.upper, other.upper),
            ],
            lower_inc=self.lower_inc if self < other else other.lower_inc,
            upper_inc=self.upper_inc if self > other else other.upper_inc,
        )

    @coerce_interval
    def inf(self, other: Any) -> Self:
        """
        Return the infimum of the intervals, which is their intersection.

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The intersection, as an interval of the same class.

        """
        result: Self = self & other
        return result

    @coerce_interval
    def sup(self, other: Any) -> Self:
        """
        Return the supremum of the intervals, which is their union.

        Args:
            other: An interval, or anything an interval can be built from.

        Returns:
            The union, as an interval of the same class.

        """
        result: Self = self | other
        return result

    @coerce_interval
    def __rsub__(self, other: Any) -> Self:
        """Subtract this interval from ``other``."""
        return self.__class__([
            other.lower - self.upper,
            other.upper - self.lower,
        ])

    def __and__(
        self,
        other: AbstractInterval,
    ) -> Self:
        """
        Intersect two connected intervals.

        Returns:
            The values in both intervals, as an interval of the same class.

        Raises:
            IllegalArgument: If the intervals are not connected.

        """
        if not self.is_connected(other):
            msg = 'Intersection is only supported for connected intervals.'
            raise IllegalArgument(msg)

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

        return self.__class__(
            [lower, upper],
            lower_inc=lower_inc,
            upper_inc=upper_inc,
        )

    def __or__(
        self,
        other: AbstractInterval,
    ) -> Self:
        """
        Unite two connected intervals.

        Returns:
            The values in either interval, as an interval of the same class.

        Raises:
            IllegalArgument: If the intervals are not connected.

        """
        if not self.is_connected(other):
            msg = 'Union is not continuous.'
            raise IllegalArgument(msg)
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
        )

    def is_connected(self, other: AbstractInterval) -> bool:
        """
        Return whether some, possibly empty, range is in both intervals.

        For example:

        * [1, 3] and [5, 7] are not connected
        * [5, 7] and [1, 3] are not connected
        * [2, 4) and [3, 5) are connected, because both enclose [3, 4)
        * [1, 3) and [3, 5) are connected, because both enclose the empty range
          [3, 3)
        * [1, 3) and (3, 5) are not connected

        Returns:
            ``True`` if the intervals are connected.

        """
        return (self.upper > other.lower and other.upper > self.lower) or (
            self.upper == other.lower and (self.upper_inc or other.lower_inc)
        ) or (
            self.lower == other.upper and (self.lower_inc or other.upper_inc)
        )


class NumberInterval(AbstractInterval):
    """An interval of numbers, rounded to ``step`` when one is set."""

    rounding_type: Any = Decimal

    @override
    def round_value_by_step(self, value: Any) -> Any:
        """Return ``value`` rounded to a multiple of ``step``."""
        if self.step and not is_infinite(value):
            return self.type(
                self.rounding_type(self.step) *
                self.rounding_type(
                    py2round(
                        self.rounding_type('1.0') /
                        self.rounding_type(self.step) *
                        self.rounding_type(value),
                    ),
                ),
            )
        return value


class IntInterval(NumberInterval):
    """An interval of integers."""

    step = 1
    type = int

    @override
    def coerce_obj(  # ruff: ignore[unused-self]: overrides the base hook.
        self, obj: Any,
    ) -> Any:
        """
        Convert ``obj`` to int, if that loses no decimal places.

        Returns:
            ``obj`` as an int, or unchanged if it isn't a float or Decimal.

        Raises:
            IntervalException: If ``obj`` has decimal places.

        """
        if isinstance(obj, (float, Decimal)):
            if str(int(obj)) != str(obj):
                msg = (
                    f'Could not coerce {obj} to int. Decimal places would '
                    'be lost.'
                )
                raise IntervalException(msg)
            return int(obj)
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
        return int(self.lower)


class DateInterval(AbstractInterval):
    """An interval of dates, with a step of one day."""

    step = timedelta(days=1)
    type = date


class DateTimeInterval(AbstractInterval):
    """An interval of datetimes."""

    type = datetime


class FloatInterval(NumberInterval):
    """An interval of floats."""

    type = float
    rounding_type = float


class DecimalInterval(NumberInterval):
    """An interval of decimals."""

    type = Decimal

    @override
    def round_value_by_step(self, value: Any) -> Any:
        """Return ``value`` rounded to a multiple of ``step``."""
        if self.step and not is_infinite(value):
            return self.type(str(
                float(self.step) *
                py2round(1.0 / float(self.step) * float(value)),
            ))
        return value


class CharacterInterval(AbstractInterval):
    """An interval of strings."""

    type = str

    @override
    def coerce_obj(  # ruff: ignore[unused-self]: overrides the base hook.
        self, obj: Any,
    ) -> Any:
        """
        Accept ``obj`` only if it is a string.

        Returns:
            ``obj``, unchanged.

        Raises:
            IntervalException: If ``obj`` is not a string.

        """
        if not isinstance(obj, str):
            msg = f'Type {obj.__class__.__name__} is not a string.'
            raise IntervalException(msg)
        return obj


class IntervalFactory:
    """Create an interval of the first type that accepts the bounds."""

    interval_classes: ClassVar[list[type[AbstractInterval]]] = [
        CharacterInterval,
        IntInterval,
        FloatInterval,
        DecimalInterval,
        DateTimeInterval,
        DateInterval,
    ]

    def __call__(
        self,
        bounds: Any,
        # Public API: callers may pass lower_inc/upper_inc positionally.
        # ruff: ignore[boolean-annotated-positional-parameter]
        lower_inc: bool | None = None,
        # ruff: ignore[boolean-annotated-positional-parameter]
        upper_inc: bool | None = None,
        step: Any = None,
    ) -> AbstractInterval:
        """
        Create an interval from bounds, guessing its type.

        Returns:
            An interval of the first class in ``interval_classes`` that
            accepts the bounds.

        Raises:
            IntervalException: If no interval class accepts them.

        """
        for interval_class in self.interval_classes:
            try:
                return interval_class(
                    bounds,
                    lower_inc=lower_inc,
                    upper_inc=upper_inc,
                    step=step,
                )
            # ruff: ignore[try-except-in-loop]: try each class in turn.
            except (IntervalException, TypeError):
                pass
        msg = 'Could not initialize interval.'
        raise IntervalException(msg)

    @classmethod
    def from_string(cls, value: str) -> AbstractInterval:
        """
        Create an interval from a string, guessing its type.

        Returns:
            An interval of the first class in ``interval_classes`` that
            accepts the string.

        Raises:
            IntervalException: If no interval class accepts it.

        """
        for interval_class in cls.interval_classes:
            try:
                return interval_class.from_string(value)
            # ruff: ignore[try-except-in-loop]: try each class in turn.
            except (IntervalException, TypeError):
                pass
        msg = 'Could not initialize interval.'
        raise IntervalException(msg)


Interval = IntervalFactory()
