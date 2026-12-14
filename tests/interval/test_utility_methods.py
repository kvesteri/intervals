from typing import Any

import pytest

from intervals import AbstractInterval, DecimalInterval, IntInterval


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
