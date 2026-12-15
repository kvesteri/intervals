from collections.abc import Sequence
from datetime import date, datetime, UTC
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest
from infinity import inf

from intervals import (
    AbstractInterval,
    DateInterval,
    DateTimeInterval,
    DecimalInterval,
    FloatInterval,
    IllegalArgumentError,
    Interval,
    IntervalError,
    IntInterval,
    InvalidBoundError,
    RangeBoundsError,
)


class TestIntervalInit:
    def test_string_as_constructor_param(self) -> None:
        with pytest.raises(TypeError) as e:
            FloatInterval('(0.2, 0.5)')
        # e.value is the exception; str(e) is pytest's wrapper (#47).
        assert str(e.value) == (
            'First argument should be a list or tuple. If you wish to '
            'initialize an interval from string, use from_string factory '
            'method.'
        )

    def test_invalid_argument(self) -> None:
        with pytest.raises(IllegalArgumentError) as e:
            FloatInterval((0, 0))
        assert str(e.value) == (
            'The bounds may be equal only if at least one of the bounds is '
            'closed.'
        )

    def test_floats(self) -> None:
        interval = FloatInterval((0.2, 0.5))
        assert interval.lower == pytest.approx(0.2)
        assert interval.upper == pytest.approx(0.5)
        assert not interval.lower_inc
        assert not interval.upper_inc

    def test_decimals(self) -> None:
        interval = DecimalInterval((Decimal('0.2'), Decimal('0.5')))
        assert interval.lower == Decimal('0.2')
        assert interval.upper == Decimal('0.5')
        assert not interval.lower_inc
        assert not interval.upper_inc

    def test_support_range_object(self) -> None:
        interval = IntInterval(IntInterval((1, 3)))
        assert interval.lower == 1
        assert interval.upper == 3
        assert not interval.lower_inc
        assert not interval.upper_inc

    def test_supports_strings(self) -> None:
        interval = IntInterval.from_string('1-3')
        assert interval.lower == 1
        assert interval.upper == 3
        assert interval.lower_inc
        assert interval.upper_inc

    def test_supports_infinity(self) -> None:
        interval = IntInterval((-inf, inf))
        assert interval.lower == -inf
        assert interval.upper == inf
        assert not interval.lower_inc
        assert not interval.upper_inc

    def test_supports_strings_with_spaces(self) -> None:
        interval = IntInterval.from_string('1 - 3')
        assert interval.lower == 1
        assert interval.upper == 3
        assert interval.lower_inc
        assert interval.upper_inc

    def test_supports_strings_with_bounds(self) -> None:
        interval = IntInterval.from_string('[1, 3]')
        assert interval.lower == 1
        assert interval.upper == 3
        assert interval.lower_inc
        assert interval.upper_inc

    def test_step_argument_for_from_string(self) -> None:
        interval = IntInterval.from_string('[2,)', step=2)
        assert interval.lower == 2
        assert interval.upper == inf
        assert interval.step == 2

    def test_empty_string_as_upper_bound(self) -> None:
        interval = IntInterval.from_string('[1,)')
        assert interval.lower == 1
        assert interval.upper == inf
        assert interval.lower_inc
        assert not interval.upper_inc

    def test_empty_string_as_lower_bound(self) -> None:
        interval = IntInterval.from_string('[,1)')
        assert interval.lower == -inf
        assert interval.upper == 1
        assert interval.lower_inc
        assert not interval.upper_inc

    def test_supports_exact_ranges_as_strings(self) -> None:
        interval = IntInterval.from_string('3')
        assert interval.lower == 3
        assert interval.upper == 3
        assert interval.lower_inc
        assert interval.upper_inc

    def test_supports_integers(self) -> None:
        interval = IntInterval(3)
        assert interval.lower.__class__ is int
        assert interval.lower == 3
        assert interval.upper == 3
        assert interval.lower_inc
        assert interval.upper_inc

    @pytest.mark.parametrize(
        ('number_range', 'lower', 'upper'),
        (
            ('-2-2', -2, 2),
            ('-3--2', -3, -2),
            ('2-3', 2, 3),
            ('2-', 2, inf),
            ('-5', -5, -5),
        ),
    )
    def test_hyphen_format(
        self,
        number_range: str,
        lower: object,
        upper: object,
    ) -> None:
        interval = IntInterval.from_string(number_range)
        assert interval.lower == lower
        assert interval.upper == upper

    @pytest.mark.parametrize(
        ('constructor', 'number_range'),
        (
            (IntInterval, (3, 2)),
            (IntInterval, [4, 2]),
            (IntInterval, (float('inf'), 2)),
            (FloatInterval, (3.5, 2)),
            (FloatInterval, (inf, 2.5)),
        ),
    )
    def test_raises_exception_for_badly_constructed_range(
        self,
        constructor: type[IntInterval] | type[FloatInterval],
        number_range: Sequence[object],
    ) -> None:
        with pytest.raises(RangeBoundsError):
            constructor(number_range)


class TestTypeGuessing:
    @pytest.mark.parametrize(
        ('number_range', 'expected_type'),
        (
            ((2, 3), int),
            ([-6, 8], int),
            (8.5, float),
            ([Decimal(2), 9], int),
            ([Decimal('0.5'), 9], float),
            # IntInterval accepts these, but they are written as floats.
            ([1.0, 2.0], float),
            ([Decimal('2.0'), 9], float),
            ([date(2000, 1, 1), inf], date),
        ),
    )
    def test_guesses_types(
        self,
        number_range: object,
        expected_type: type[object],
    ) -> None:
        assert Interval(number_range).type == expected_type

    @pytest.mark.parametrize(
        ('value', 'expected'),
        (
            ('[1, 5)', "IntInterval('[1, 5)')"),
            ('[, 5]', "IntInterval('[, 5]')"),
            ('-3 - -1', "IntInterval('[-3, -1]')"),
            ('[1.5, 2]', "FloatInterval('[1.5, 2.0]')"),
            ('[1, 2.5)', "FloatInterval('[1.0, 2.5)')"),
            (
                '[2000-01-01, 2000-02-01)',
                "DateInterval('[2000-01-01, 2000-02-01)')",
            ),
            (
                '[2000-01-01 08:00, 2000-01-02)',
                (
                    "DateTimeInterval('[2000-01-01 08:00:00, "
                    "2000-01-02 00:00:00)')"
                ),
            ),
        ),
    )
    def test_guesses_types_from_strings(
        self,
        value: str,
        expected: str,
    ) -> None:
        # Every string used to give a CharacterInterval.
        assert repr(Interval.from_string(value)) == expected

    @pytest.mark.parametrize('value', ('[b, a]', '[a, c]', '[1, b]', 'A-Z'))
    def test_string_no_type_accepts(self, value: str) -> None:
        # Strings that weren't numbers or dates gave a CharacterInterval,
        # which has been removed.
        with pytest.raises(IntervalError, match='Could not initialize'):
            Interval.from_string(value)

    def test_strings_no_type_accepts(self) -> None:
        with pytest.raises(IntervalError, match='Could not initialize'):
            Interval(['a', 'c'])


class TestStringFormat:
    @pytest.mark.parametrize('value', (
        ' [1, 5]',
        '[1, 5] ',
        '\t[1, 5]\n',
        '[ 1 , 5 ]',
    ))
    def test_surrounding_whitespace_is_ignored(self, value: str) -> None:
        # Leading whitespace used to make the lower bound open, and
        # trailing whitespace the upper one.
        assert IntInterval.from_string(value) == IntInterval([1, 5])

    @pytest.mark.parametrize('value', (
        '',
        '   ',
        ',',
        '1, 5',
        '[1, 5',
        '1, 5]',
        '{1, 5}',
        '<1, 5>',
        '[1, 2, 3]',
    ))
    def test_malformed_strings_raise(self, value: str) -> None:
        with pytest.raises(IntervalError, match='Unknown interval format'):
            IntInterval.from_string(value)


class TestInvalidBounds:
    # Bad bounds raised ValueError, TypeError, IntervalError or
    # decimal.InvalidOperation, depending on the class and the bound.
    @pytest.mark.parametrize(('interval_class', 'bounds'), (
        (IntInterval, [1, 'x']),
        (IntInterval, [1.5, 2]),
        (IntInterval, [float('nan'), 2]),
        (IntInterval, [date(2000, 1, 1), 2]),
        (IntInterval, [object(), 2]),
        (IntInterval, [b'1', 2]),
        (IntInterval, [Fraction(3, 2), 2]),
        (FloatInterval, [1, 'x']),
        (FloatInterval, [date(2000, 1, 1), 2]),
        (DecimalInterval, [1, 'x']),
        (DecimalInterval, [object(), 2]),
        (DateInterval, [1, 2]),
        (DateInterval, ['2000-13-01', '2000-01-01']),
        (DateTimeInterval, [1, 2]),
    ))
    def test_raise_invalid_bound_error(
        self,
        interval_class: type[AbstractInterval[Any, Any]],
        bounds: list[object],
    ) -> None:
        with pytest.raises(InvalidBoundError):
            interval_class(bounds)

    @pytest.mark.parametrize(('interval_class', 'bounds'), (
        (FloatInterval, [float('nan'), 2]),
        (FloatInterval, [1, float('nan')]),
        (DecimalInterval, [Decimal('NaN'), 2]),
        (DecimalInterval, [1, Decimal('sNaN')]),
    ))
    def test_nan_is_rejected(
        self,
        interval_class: type[AbstractInterval[Any, Any]],
        bounds: list[object],
    ) -> None:
        # FloatInterval([nan, 2]) was accepted, and held nothing.
        with pytest.raises(InvalidBoundError, match='NaN'):
            interval_class(bounds)

    def test_nan_string_is_rejected(self) -> None:
        with pytest.raises(InvalidBoundError, match='NaN'):
            FloatInterval.from_string('[nan, 2]')

    def test_date_interval_converts_datetimes(self) -> None:
        # The datetimes were kept, and couldn't be compared with dates.
        interval = DateInterval([
            datetime(2000, 1, 1, 12, tzinfo=UTC),
            datetime(2000, 1, 3, 6, tzinfo=UTC),
        ])
        assert interval == DateInterval([date(2000, 1, 1), date(2000, 1, 3)])
        assert type(interval.lower) is date
        assert date(2000, 1, 2) in interval

    def test_whole_fraction_is_accepted(self) -> None:
        assert IntInterval([Fraction(3, 1), 5]) == IntInterval([3, 5])

    def test_guessing_skips_classes_that_reject_bounds(self) -> None:
        assert isinstance(Interval([1.5, 2]), FloatInterval)
        assert isinstance(Interval([date(2000, 1, 1), inf]), DateInterval)
        moment = datetime(2000, 1, 1, tzinfo=UTC)
        assert isinstance(Interval([moment, inf]), DateTimeInterval)


class TestMalformedListOperands:
    def test_in_raises_the_bounds_error(self) -> None:
        # [5, 1] in IntInterval([1, 5]) raised "NotImplemented should not
        # be used in a boolean context".
        with pytest.raises(RangeBoundsError):
            _ = [5, 1] in IntInterval([1, 5])

    @pytest.mark.parametrize('method', ('glb', 'lub', 'inf', 'sup'))
    def test_methods_raise_the_bounds_error(self, method: str) -> None:
        # They returned NotImplemented.
        with pytest.raises(RangeBoundsError):
            getattr(IntInterval([1, 5]), method)([5, 1])


class TestFactoryShortcuts:
    @pytest.mark.parametrize(('interval', 'expected'), (
        (Interval.open(1, 5), IntInterval.open(1, 5)),
        (Interval.closed(1, 5), IntInterval.closed(1, 5)),
        (Interval.open_closed(1, 5), IntInterval.open_closed(1, 5)),
        (Interval.closed_open(1.5, 2), FloatInterval.closed_open(1.5, 2)),
        (Interval.greater_than(3), IntInterval.greater_than(3)),
        (Interval.at_least(2.0), FloatInterval.at_least(2.0)),
        (
            Interval.at_least(date(2000, 1, 1)),
            DateInterval.at_least(date(2000, 1, 1)),
        ),
        (
            Interval.less_than(datetime(2000, 1, 1, tzinfo=UTC)),
            DateTimeInterval.less_than(datetime(2000, 1, 1, tzinfo=UTC)),
        ),
        (Interval.at_most(3), IntInterval.at_most(3)),
        (Interval.closed(1, 10, step=3), IntInterval.closed(1, 10, step=3)),
    ))
    def test_same_as_the_class_shortcut(
        self,
        interval: AbstractInterval[Any, Any],
        expected: AbstractInterval[Any, Any],
    ) -> None:
        assert type(interval) is type(expected)
        assert interval == expected
        assert str(interval) == str(expected)

    @pytest.mark.parametrize('bounds', (('a', 'b'), (5, 1)))
    def test_bounds_no_class_accepts_raise(
        self,
        bounds: tuple[object, object],
    ) -> None:
        with pytest.raises(IntervalError):
            Interval.open(*bounds)
