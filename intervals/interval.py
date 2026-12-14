"""
http://grouper.ieee.org/groups/1788/PositionPapers/ARITHYY.pdf

http://grouper.ieee.org/groups/1788/PositionPapers/overlapping.pdf

https://en.wikipedia.org/wiki/Interval_(mathematics)
"""

import builtins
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
    from typing_extensions import override
else:
    # typing.override needs Python 3.12; this only marks methods for mypy.
    def override(func: F) -> F:
        return func


def is_number(number: Any) -> bool:
    return isinstance(number, (float, int, Decimal))


def py2round(value: Any) -> float:
    """Round values as in Python 2, for Python 3 compatibility.

    All x.5 values are rounded away from zero.

    In Python 3, this has changed to avoid bias: when x is even,
    rounding is towards zero, when x is odd, rounding is away
    from zero. Thus, in Python 3, round(2.5) results in 2,
    round(3.5) is 4.

    Python 3 also returns an int; Python 2 returns a float.
    """
    if value > 0:
        return float(floor(float(value) + 0.5))
    return float(ceil(float(value) - 0.5))


def canonicalize_lower(
    interval: 'AbstractInterval',
    *,
    inc: bool = True,
) -> tuple[Any, bool]:
    if not interval.lower_inc and inc:
        return interval.lower + interval.step, True
    if not inc and interval.lower_inc:
        return interval.lower - interval.step, False
    return interval.lower, interval.lower_inc


def canonicalize_upper(
    interval: 'AbstractInterval',
    *,
    inc: bool = False,
) -> tuple[Any, bool]:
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
    Convert equivalent discrete intervals to different representations.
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
    step: Any = None
    type: Any = None
    parser = IntervalParser()

    def __init__(
        self,
        bounds: Any,
        # ruff: ignore[boolean-annotated-positional-parameter]: public API: callers pass lower_inc/upper_inc positionally.
        lower_inc: bool | None = None,
        # ruff: ignore[boolean-annotated-positional-parameter]
        upper_inc: bool | None = None,
        step: Any = None,
    ) -> None:
        """
        Parse given args and assign lower and upper bound for this number
        range.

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
        cls: builtins.type[IntervalT],
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [lower_bound, upper_bound],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def closed(
        cls: builtins.type[IntervalT],
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [lower_bound, upper_bound],
            lower_inc=True,
            upper_inc=True,
            **kwargs,
        )

    @classmethod
    def open_closed(
        cls: builtins.type[IntervalT],
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [lower_bound, upper_bound],
            lower_inc=False,
            upper_inc=True,
            **kwargs,
        )

    @classmethod
    def closed_open(
        cls: builtins.type[IntervalT],
        lower_bound: Any,
        upper_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [lower_bound, upper_bound],
            lower_inc=True,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def greater_than(
        cls: builtins.type[IntervalT],
        lower_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [lower_bound, inf],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def at_least(
        cls: builtins.type[IntervalT],
        lower_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [lower_bound, inf],
            lower_inc=True,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def less_than(
        cls: builtins.type[IntervalT],
        upper_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [-inf, upper_bound],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def at_most(
        cls: builtins.type[IntervalT],
        upper_bound: Any,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            [-inf, upper_bound],
            lower_inc=False,
            upper_inc=True,
            **kwargs,
        )

    @classmethod
    def all(cls: builtins.type[IntervalT], **kwargs: Any) -> IntervalT:
        return cls(
            [-inf, inf],
            lower_inc=False,
            upper_inc=False,
            **kwargs,
        )

    @classmethod
    def from_string(
        cls: builtins.type[IntervalT],
        bounds_string: str,
        **kwargs: Any,
    ) -> IntervalT:
        return cls(
            *IntervalStringParser().parse_string(bounds_string),
            **kwargs,
        )

    def copy_args(self, interval: 'AbstractInterval') -> None:
        self.lower_inc = interval.lower_inc
        self.upper_inc = interval.upper_inc
        self.lower = interval.lower
        self.upper = interval.upper
        self.type = interval.type

    def coerce_value(self, value: Any) -> Any:
        # ruff: ignore[compare-to-empty-string]: `not value` would also catch 0.
        if value is None or value == '':
            return None
        if is_infinite(value) or isinstance(value, self.type):
            return value
        if isinstance(value, str):
            return self.coerce_string(value)
        return self.coerce_obj(value)

    def coerce_string(self, value: str) -> Any:
        return self.type(value)

    def coerce_obj(self, obj: Any) -> Any:
        return self.type(obj)

    @property
    def lower(self) -> Any:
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
        return value

    @property
    def is_open(self) -> bool:
        """
        Return whether or not this object is an open interval.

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
        Return whether or not this object is a closed interval.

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
        opening = '[' if self.lower_inc else '('
        closing = ']' if self.upper_inc else ')'
        lower = '' if is_infinite(self.lower) else str(self.lower)
        upper = '' if is_infinite(self.upper) else f' {self.upper}'
        return f'{opening}{lower},{upper}{closing}'

    def equals(self, other: 'AbstractInterval') -> bool:
        return (
            self.lower == other.lower and
            self.upper == other.upper and
            self.lower_inc == other.lower_inc and
            self.upper_inc == other.upper_inc and
            self.type == other.type
        )

    @override
    @coerce_interval
    def __eq__(self, other: Any) -> bool:
        try:
            if self.discrete:
                return canonicalize(self).equals(canonicalize(other))
            return self.equals(other)
        except AttributeError:
            return NotImplemented

    @override
    def __hash__(self) -> int:
        return (
            self.upper,
            self.lower,
            self.upper_inc,
            self.lower_inc,
            self.type,
        ).__hash__()

    @override
    def __ne__(self, other: Any) -> bool:
        return not (self == other)

    @coerce_interval
    def __gt__(self, other: Any) -> bool:
        return bool(self.lower > other.lower and self.upper > other.upper)

    @coerce_interval
    def __lt__(self, other: Any) -> bool:
        return bool(self.lower < other.lower and self.upper < other.upper)

    @coerce_interval
    def __ge__(self, other: Any) -> bool:
        return bool(self == other or self > other)

    @coerce_interval
    def __le__(self, other: Any) -> bool:
        return bool(self == other or self < other)

    @coerce_interval
    def __contains__(self, other: Any) -> bool:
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
        """
        Return whether or not this interval is discrete.
        """
        return self.step is not None

    @property
    def length(self) -> Any:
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
        if self.length == inf:
            return inf
        return float(self.length) / 2

    @property
    def degenerate(self) -> bool:
        """
        An interval is considered degenerate if it only contains one item or
        if it is empty.
        """
        return bool(self.upper == self.lower)

    @property
    def empty(self) -> bool:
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
        return not self.empty

    @property
    def centre(self) -> float:
        return float(self.lower + self.upper) / 2

    @override
    def __repr__(self) -> str:
        return f'{self.__class__.__name__}({str(self)!r})'

    @property
    def hyphenized(self) -> str:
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
    def __add__(self: IntervalT, other: Any) -> IntervalT:
        """
        [a, b] + [c, d] = [a + c, b + d]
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
    def __sub__(self: IntervalT, other: Any) -> IntervalT:
        """
        Define the substraction operator.

        [a, b] - [c, d] = [a - d, b - c]
        """
        return self.__class__([
            self.lower - other.upper,
            self.upper - other.lower,
        ])

    @coerce_interval
    def glb(self: IntervalT, other: Any) -> IntervalT:
        """
        Return the greatest lower bound for given intervals.

        :param other: AbstractInterval instance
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
    def lub(self: IntervalT, other: Any) -> IntervalT:
        """
        Return the least upper bound for given intervals.

        :param other: AbstractInterval instance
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
    def inf(self: IntervalT, other: Any) -> IntervalT:
        """
        Return the infimum of given intervals. This is the same as
        intersection.

        :param other: AbstractInterval instance
        """
        result: IntervalT = self & other
        return result

    @coerce_interval
    def sup(self: IntervalT, other: Any) -> IntervalT:
        """
        Return the supremum of given intervals. This is the same as union.

        :param other: AbstractInterval instance
        """
        result: IntervalT = self | other
        return result

    @coerce_interval
    def __rsub__(self: IntervalT, other: Any) -> IntervalT:
        return self.__class__([
            other.lower - self.upper,
            other.upper - self.lower,
        ])

    def __and__(
        self: IntervalT,
        other: 'AbstractInterval',
    ) -> IntervalT:
        """
        Define the intersection operator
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
        self: IntervalT,
        other: 'AbstractInterval',
    ) -> IntervalT:
        """
        Define the union operator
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

    def is_connected(self, other: 'AbstractInterval') -> bool:
        """
        Returns ``True`` if there exists a (possibly empty) range which is
        enclosed by both this range and other.

        Examples:

        * [1, 3] and [5, 7] are not connected
        * [5, 7] and [1, 3] are not connected
        * [2, 4) and [3, 5) are connected, because both enclose [3, 4)
        * [1, 3) and [3, 5) are connected, because both enclose the empty range
          [3, 3)
        * [1, 3) and (3, 5) are not connected
        """
        return (self.upper > other.lower and other.upper > self.lower) or (
            self.upper == other.lower and (self.upper_inc or other.lower_inc)
        ) or (
            self.lower == other.upper and (self.lower_inc or other.upper_inc)
        )


class NumberInterval(AbstractInterval):
    rounding_type: Any = Decimal

    @override
    def round_value_by_step(self, value: Any) -> Any:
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
    step = 1
    type = int

    @override
    def coerce_obj(  # ruff: ignore[unused-self]: overrides the base hook.
        self, obj: Any,
    ) -> Any:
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
    step = timedelta(days=1)
    type = date


class DateTimeInterval(AbstractInterval):
    type = datetime


class FloatInterval(NumberInterval):
    type = float
    rounding_type = float


class DecimalInterval(NumberInterval):
    type = Decimal

    @override
    def round_value_by_step(self, value: Any) -> Any:
        if self.step and not is_infinite(value):
            return self.type(str(
                float(self.step) *
                py2round(1.0 / float(self.step) * float(value)),
            ))
        return value


class CharacterInterval(AbstractInterval):
    type = str

    @override
    def coerce_obj(  # ruff: ignore[unused-self]: overrides the base hook.
        self, obj: Any,
    ) -> Any:
        if not isinstance(obj, str):
            msg = f'Type {obj.__class__.__name__} is not a string.'
            raise IntervalException(msg)
        return obj


class IntervalFactory:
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
        # ruff: ignore[boolean-annotated-positional-parameter]: public API: callers pass lower_inc/upper_inc positionally.
        lower_inc: bool | None = None,
        # ruff: ignore[boolean-annotated-positional-parameter]
        upper_inc: bool | None = None,
        step: Any = None,
    ) -> AbstractInterval:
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
        for interval_class in cls.interval_classes:
            try:
                return interval_class.from_string(value)
            # ruff: ignore[try-except-in-loop]: try each class in turn.
            except (IntervalException, TypeError):
                pass
        msg = 'Could not initialize interval.'
        raise IntervalException(msg)


Interval = IntervalFactory()
