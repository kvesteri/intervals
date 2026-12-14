from collections.abc import Sequence
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from infinity import inf

from intervals import (
    DateInterval,
    DateTimeInterval,
    DecimalInterval,
    FloatInterval,
    IntInterval,
)


class TestIntervalProperties:
    @pytest.mark.parametrize(
        ('interval', 'length'),
        (
            (IntInterval([1, 4]), 3),
            (IntInterval([-1, 1]), 2),
            (IntInterval([-inf, inf]), inf),
            (IntInterval([1, inf]), inf),
            (IntInterval.from_string('(0, 3)'), 1),
            (IntInterval.from_string('[0, 3)'), 2),
            (IntInterval.from_string('(0, 2)'), 0),
            (IntInterval.from_string('(0, 1)'), 0),
        ),
    )
    def test_length(self, interval: IntInterval, length: object) -> None:
        assert interval.length == length

    @pytest.mark.parametrize(
        ('number_range', 'radius'),
        (
            ([1, 4], 1.5),
            ([-1, 1], 1.0),
            ([-4, -1], 1.5),
            ((-inf, inf), inf),
            ((1, inf), inf),
        ),
    )
    def test_radius(
        self,
        number_range: Sequence[object],
        radius: object,
    ) -> None:
        assert IntInterval(number_range).radius == radius

    @pytest.mark.parametrize(
        ('number_range', 'centre'),
        (
            ([1, 4], 2.5),
            ([-1, 1], 0),
            ([-4, -1], -2.5),
            ((1, inf), inf),
        ),
    )
    def test_centre(
        self,
        number_range: Sequence[object],
        centre: object,
    ) -> None:
        assert IntInterval(number_range).centre == centre

    @pytest.mark.parametrize(
        ('interval', 'is_open'),
        (
            (IntInterval((2, 3)), True),
            (IntInterval.from_string('(2, 5)'), True),
            (IntInterval.from_string('[3, 4)'), False),
            (IntInterval.from_string('(4, 5]'), False),
            (IntInterval.from_string('3 - 4'), False),
            (IntInterval([4, 5]), False),
            (IntInterval.from_string('[4, 5]'), False),
        ),
    )
    def test_is_open(self, interval: IntInterval, is_open: bool) -> None:
        assert interval.is_open == is_open

    @pytest.mark.parametrize(
        ('interval', 'is_closed'),
        (
            (IntInterval((2, 3)), False),
            (IntInterval.from_string('(2, 5)'), False),
            (IntInterval.from_string('[3, 4)'), False),
            (IntInterval.from_string('(4, 5]'), False),
            (IntInterval.from_string('3 - 4'), True),
            (IntInterval([4, 5]), True),
            (IntInterval.from_string('[4, 5]'), True),
        ),
    )
    def test_closed(self, interval: IntInterval, is_closed: bool) -> None:
        assert interval.is_closed == is_closed

    @pytest.mark.parametrize(
        ('interval', 'empty'),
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
    def test_empty(self, interval: IntInterval, empty: bool) -> None:
        assert interval.empty == empty

    @pytest.mark.parametrize(
        ('interval', 'degenerate'),
        (
            (IntInterval((2, 4)), False),
            (IntInterval.from_string('[2, 2]'), True),
            (IntInterval.from_string('[0, 0)'), True),
        ),
    )
    def test_degenerate(
        self,
        interval: IntInterval,
        degenerate: bool,
    ) -> None:
        assert interval.degenerate == degenerate

    @pytest.mark.parametrize(
        ('interval', 'discrete'),
        (
            (IntInterval((2, 3)), True),
            (IntInterval(5), True),
            (FloatInterval(3.5), False),
            (DecimalInterval(Decimal('2.4')), False),
            (
                DateTimeInterval(datetime(2002, 1, 1, tzinfo=timezone.utc)),
                False,
            ),
            (DateInterval(date(2002, 1, 1)), True),
        ),
    )
    def test_discrete(
        self,
        interval: (
            IntInterval | FloatInterval | DecimalInterval | DateTimeInterval
            | DateInterval
        ),
        discrete: bool,
    ) -> None:
        assert interval.discrete == discrete
