from collections.abc import Sequence
from datetime import date
from decimal import Decimal

import pytest
from infinity import inf

from intervals import (
    CharacterInterval,
    DecimalInterval,
    FloatInterval,
    IllegalArgumentError,
    Interval,
    IntervalError,
    IntInterval,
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

    def test_supports_character_intervals(self) -> None:
        interval = CharacterInterval(('a', 'z'))
        assert interval.lower == 'a'
        assert interval.upper == 'z'
        assert not interval.lower_inc
        assert not interval.upper_inc

    def test_supports_characters_from_strings(self) -> None:
        interval = CharacterInterval.from_string('A-Z')
        assert interval.lower == 'A'
        assert interval.upper == 'Z'
        assert interval.lower_inc
        assert interval.upper_inc

    def test_supports_characters_with_spaces(self) -> None:
        interval = CharacterInterval.from_string('A - Z')
        assert interval.lower == 'A'
        assert interval.upper == 'Z'
        assert interval.lower_inc
        assert interval.upper_inc

    def test_empty_string_as_upper_character_bound(self) -> None:
        interval = CharacterInterval.from_string('[a,)')
        assert interval.lower == 'a'
        assert interval.upper == inf
        assert interval.lower_inc
        assert not interval.upper_inc

    def test_empty_string_as_lower_bound_for_char_interval(self) -> None:
        interval = CharacterInterval.from_string('[,a)')
        assert interval.lower == -inf
        assert interval.upper == 'a'
        assert interval.lower_inc
        assert not interval.upper_inc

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
            (CharacterInterval, ('c', 'b')),
            (CharacterInterval, ('d', 'b')),
            (CharacterInterval, (inf, 'b')),
        ),
    )
    def test_raises_exception_for_badly_constructed_range(
        self,
        constructor: type[IntInterval] | type[CharacterInterval],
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
            (('a', 'e'), str),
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
            ('[a, c]', "CharacterInterval('[a, c]')"),
            ('[1, b]', "CharacterInterval('[1, b]')"),
        ),
    )
    def test_guesses_types_from_strings(
        self,
        value: str,
        expected: str,
    ) -> None:
        # Every string used to give a CharacterInterval.
        assert repr(Interval.from_string(value)) == expected

    def test_string_no_type_accepts(self) -> None:
        with pytest.raises(IntervalError, match='Could not initialize'):
            Interval.from_string('[b, a]')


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
