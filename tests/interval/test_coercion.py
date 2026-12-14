from collections.abc import Sequence
from decimal import Decimal

import pytest
from infinity import inf

from intervals import IntervalError, IntInterval


@pytest.mark.parametrize(('interval', 'string'), (
    ((1, 3), '(1, 3)'),
    ([1, 1], '[1, 1]'),
    ([1, inf], '[1,]'),
))
def test_str_representation(interval: Sequence[object], string: str) -> None:
    assert str(IntInterval(interval)) == string


@pytest.mark.parametrize(
    ('number_range', 'empty'),
    (
        (IntInterval((2, 3)), True),
        (IntInterval([2, 3]), False),
        (IntInterval([2, 2]), False),
        (IntInterval.from_string('[2, 2)'), True),
        (IntInterval.from_string('(2, 2]'), True),
        (IntInterval.from_string('[2, 3)'), False),
        (IntInterval((2, 10)), False),
    ),
)
def test_bool(number_range: IntInterval, empty: bool) -> None:
    assert bool(IntInterval(number_range)) != empty


@pytest.mark.parametrize(
    ('number_range', 'coerced_value'),
    (
        ([5, 5], 5),
        ([2, 2], 2),
    ),
)
def test_int_with_single_point_interval(
    number_range: list[int],
    coerced_value: int,
) -> None:
    assert int(IntInterval(number_range)) == coerced_value


@pytest.mark.parametrize(
    ('number_range'),
    (
        '[2, 2)',
        '(2, 2]',
    ),
)
def test_int_with_empty_interval(number_range: str) -> None:
    with pytest.raises(TypeError):
        int(IntInterval.from_string(number_range))


@pytest.mark.parametrize(
    ('number_range'),
    (
        [2, 4],
        [2, 5],
    ),
)
def test_int_with_interval_containing_multiple_points(
    number_range: list[int],
) -> None:
    with pytest.raises(TypeError):
        int(IntInterval(number_range))


@pytest.mark.parametrize(('value', 'expected'), (
    # Whole floats and Decimals are integers (#56).
    (3.0, 3),
    (-2.0, -2),
    (Decimal('3.0'), 3),
    (Decimal('3.00'), 3),
    (Decimal('1E+2'), 100),
))
def test_int_interval_accepts_whole_numbers(
    value: float | Decimal,
    expected: int,
) -> None:
    interval = IntInterval([value, value])
    assert interval.lower == expected
    assert type(interval.lower) is int


@pytest.mark.parametrize('value', (3.5, Decimal('3.5'), Decimal('0.1')))
def test_int_interval_rejects_fractions(value: float | Decimal) -> None:
    with pytest.raises(IntervalError, match=f'Could not coerce {value} '):
        IntInterval([value, value])
