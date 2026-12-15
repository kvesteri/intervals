from datetime import date
from typing import Any

import pytest

from intervals import (
    AbstractInterval,
    DateInterval,
    DecimalInterval,
    FloatInterval,
    IllegalArgumentError,
    IntInterval,
)


@pytest.mark.parametrize(
    ('interval1', 'interval2', 'result'),
    (
        (IntInterval([1, 3]), IntInterval([1, 3]), True),
        # No integer lies between these, so they are connected (#44).
        (
            IntInterval.from_string('(1, 2]'),
            IntInterval.from_string('[3, 5]'),
            True,
        ),
        (IntInterval([3, 5]), IntInterval([1, 2]), True),
        (IntInterval([1, 2]), IntInterval([4, 5]), False),
        # Decimals between 2 and 3 do exist.
        (
            DecimalInterval.from_string('[1, 2]'),
            DecimalInterval.from_string('[3, 5]'),
            False,
        ),
        (
            DecimalInterval.from_string('[1, 3)'),
            DecimalInterval.from_string('[3, 4]'),
            True,
        ),
        (
            DecimalInterval.from_string('[3, 4]'),
            DecimalInterval.from_string('[1, 3)'),
            True,
        ),
        (
            DecimalInterval.from_string('[1, 3]'),
            DecimalInterval.from_string('[4, 5]'),
            False,
        ),
        (
            DecimalInterval.from_string('[2, 4)'),
            DecimalInterval.from_string('[0, 1]'),
            False,
        ),
        (
            DecimalInterval.from_string('[1, 3)'),
            DecimalInterval.from_string('(3, 4]'),
            False,
        ),
    ),
)
def test_is_connected(
    # Mixes int and decimal intervals.
    interval1: AbstractInterval[Any, Any],
    interval2: AbstractInterval[Any, Any],
    result: bool,
) -> None:
    assert interval1.is_connected(interval2) is result


class TestIterationAndLength:
    @pytest.mark.parametrize(('interval', 'values'), (
        (IntInterval([1, 5]), [1, 2, 3, 4, 5]),
        (IntInterval((1, 5)), [2, 3, 4]),
        (IntInterval.from_string('(1, 5]'), [2, 3, 4, 5]),
        (IntInterval([-3, -1]), [-3, -2, -1]),
        (IntInterval([0, 10], step=3), [0, 3, 6, 9]),
        (IntInterval.from_string('[5, 5)'), []),
        (IntInterval([4, 4]), [4]),
        (
            DateInterval([date(2000, 1, 30), date(2000, 2, 2)]),
            [
                date(2000, 1, 30),
                date(2000, 1, 31),
                date(2000, 2, 1),
                date(2000, 2, 2),
            ],
        ),
    ))
    def test_values(
        self,
        interval: IntInterval | DateInterval,
        values: list[object],
    ) -> None:
        assert list(interval) == values
        assert len(interval) == len(values)

    def test_float_steps_add_up_no_error(self) -> None:
        values = list(FloatInterval([0, 1], step=0.1))
        assert values == [index / 10 for index in range(11)]
        assert len(FloatInterval([0, 1], step=0.1)) == len(values)

    def test_len_is_not_length(self) -> None:
        interval = IntInterval([1, 3])
        assert len(interval) == 3
        assert interval.length == 2

    def test_len_of_a_large_interval_needs_no_iteration(self) -> None:
        assert len(IntInterval([1, 10 ** 12])) == 10 ** 12

    @pytest.mark.parametrize('interval', (
        FloatInterval([0, 1]),
        IntInterval.at_least(3),
        IntInterval.at_most(3),
        IntInterval.all(),
    ))
    def test_continuous_or_unbounded_raise(
        self,
        interval: IntInterval | FloatInterval,
    ) -> None:
        with pytest.raises(TypeError):
            iter(interval)
        with pytest.raises(TypeError):
            len(interval)


class TestOverlaps:
    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 5]), IntInterval([5, 9]), True),
        (IntInterval([1, 5]), IntInterval([3, 4]), True),
        (IntInterval([1, 5]), IntInterval([6, 9]), False),
        # Connected, as no integer lies between them, but no shared value.
        (IntInterval.from_string('(1, 2]'), IntInterval([3, 5]), False),
        (FloatInterval.from_string('[1, 5)'), FloatInterval([5, 9]), False),
        (FloatInterval([1, 5]), FloatInterval([5, 9]), True),
        (IntInterval.from_string('[3, 3)'), IntInterval([1, 9]), False),
        (IntInterval.all(), IntInterval([1, 2]), True),
    ))
    def test_overlaps(
        self,
        first: IntInterval | FloatInterval,
        second: IntInterval | FloatInterval,
        result: bool,
    ) -> None:
        assert first.overlaps(second) is result
        assert second.overlaps(first) is result

    def test_takes_what_an_interval_can_be_built_from(self) -> None:
        assert IntInterval([1, 5]).overlaps([5, 9])
        assert IntInterval([1, 5]).overlaps(3)


class TestDifference:
    @pytest.mark.parametrize(('first', 'second', 'parts'), (
        (IntInterval([1, 10]), [4, 5], ['[1, 4)', '(5, 10]']),
        (IntInterval([1, 10]), [5, 20], ['[1, 5)']),
        (IntInterval([1, 10]), [-5, 5], ['(5, 10]']),
        (IntInterval([1, 10]), [20, 30], ['[1, 10]']),
        (IntInterval([1, 10]), [1, 10], []),
        (IntInterval([1, 10]), [None, None], []),
        (IntInterval([1, 10]), (1, 10), ['[1, 1]', '[10, 10]']),
        (IntInterval.all(), [1, 2], ['(, 1)', '(2,)']),
        (IntInterval.from_string('[3, 3)'), [1, 2], []),
        (FloatInterval([1, 5]), (2, 3), ['[1.0, 2.0]', '[3.0, 5.0]']),
        (FloatInterval([1, 5]), [1, 3], ['(3.0, 5.0]']),
    ))
    def test_difference(
        self,
        first: IntInterval | FloatInterval,
        second: object,
        parts: list[str],
    ) -> None:
        assert [str(part) for part in first.difference(second)] == parts

    def test_different_steps_raise(self) -> None:
        with pytest.raises(IllegalArgumentError, match='same step'):
            IntInterval([1, 10]).difference(IntInterval([2, 8], step=2))
