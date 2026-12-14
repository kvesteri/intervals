from decimal import Decimal

import pytest

from intervals import DecimalInterval, FloatInterval, IntInterval


class TestStepWithIntegers:
    def test_integers_with_step(self) -> None:
        interval = IntInterval([1, 2], step=3)
        assert interval.lower == 0
        assert interval.upper == 3

    def test_step_rounding(self) -> None:
        interval = IntInterval([1, 5], step=3)
        assert interval.lower == 0
        assert interval.upper == 6


class TestStepWithFloats:
    def test_floats_with_step(self) -> None:
        interval = FloatInterval((0, 0.5), step=0.5)
        assert interval.lower == 0
        assert interval.upper == pytest.approx(0.5)
        assert not interval.lower_inc
        assert not interval.upper_inc
        assert interval.step

    def test_step_rounding(self) -> None:
        interval = FloatInterval((0.2, 0.8), step=0.5)
        assert interval.lower == 0
        assert interval.upper == 1


class TestStepWithDecimals:
    def test_decimals_with_step(self) -> None:
        interval = DecimalInterval(
            (Decimal('0'), Decimal('0.5')),
            step=Decimal('0.5'),
        )
        assert interval.lower == 0
        assert interval.upper == Decimal('0.5')
        assert not interval.lower_inc
        assert not interval.upper_inc
        assert interval.step == Decimal('0.5')

    def test_step_rounding(self) -> None:
        interval = DecimalInterval(
            (Decimal('0.2'), Decimal('0.8')),
            step=Decimal('0.5'),
        )
        assert interval.lower == 0
        assert interval.upper == 1
