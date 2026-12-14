from collections.abc import Sequence
from typing import Any

from infinity import inf
from pytest import mark, raises

from intervals import IntInterval


@mark.parametrize(('interval', 'string'), (
    ((1, 3), '(1, 3)'),
    ([1, 1], '[1, 1]'),
    ([1, inf], '[1,]'),
))
def test_str_representation(interval: Sequence[Any], string: str) -> None:
    assert str(IntInterval(interval)) == string


@mark.parametrize(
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


@mark.parametrize(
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


@mark.parametrize(
    ('number_range'),
    (
        '[2, 2)',
        '(2, 2]',
    ),
)
def test_int_with_empty_interval(number_range: str) -> None:
    with raises(TypeError):
        int(IntInterval.from_string(number_range))


@mark.parametrize(
    ('number_range'),
    (
        [2, 4],
        [2, 5],
    ),
)
def test_int_with_interval_containing_multiple_points(
    number_range: list[int],
) -> None:
    with raises(TypeError):
        int(IntInterval(number_range))
