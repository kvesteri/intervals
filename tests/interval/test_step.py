from decimal import Decimal

import pytest
from infinity import inf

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

    @pytest.mark.parametrize(('value', 'step', 'expected'), (
        (0.34, 0.1, 0.3),
        (-4.84, 0.1, -4.8),
        (2.82, 0.3, 2.7),
    ))
    def test_step_rounding_gives_the_nearest_float(
        self,
        value: float,
        step: float,
        expected: float,
    ) -> None:
        # Rounding in float arithmetic gave 0.30000000000000004 and the like.
        interval = FloatInterval([value, value], step=step)
        assert interval.lower == expected

    def test_rounding_to_zero_drops_the_sign(self) -> None:
        interval = FloatInterval([-0.3, 2], step=1.0)
        assert str(interval) == '[0.0, 2.0]'


class TestStepWithDecimals:
    def test_decimals_with_step(self) -> None:
        interval = DecimalInterval(
            (Decimal(0), Decimal('0.5')),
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

    @pytest.mark.parametrize(('bounds', 'step', 'expected'), (
        # On the step grid: unchanged. Regression test for #57, where 0.9
        # came back as 0.8999999999999999.
        (('0.3', '0.9'), '0.3', ('0.3', '0.9')),
        (('0.1', '0.7'), '0.1', ('0.1', '0.7')),
        (('-0.9', '0.3'), '0.3', ('-0.9', '0.3')),
        # Off the grid: the nearest multiple of step.
        (('0.31', '0.89'), '0.3', ('0.3', '0.9')),
        # Halves round away from zero.
        (('0.25', '1.25'), '0.5', ('0.5', '1.5')),
        (('-1.25', '-0.25'), '0.5', ('-1.5', '-0.5')),
    ))
    def test_step_rounding_is_exact(
        self,
        bounds: tuple[str, str],
        step: str,
        expected: tuple[str, str],
    ) -> None:
        interval = DecimalInterval(
            [Decimal(bounds[0]), Decimal(bounds[1])],
            step=Decimal(step),
        )
        assert interval.lower == Decimal(expected[0])
        assert interval.upper == Decimal(expected[1])

    def test_infinite_bound_is_not_rounded(self) -> None:
        interval = DecimalInterval([Decimal('0.3'), inf], step=Decimal('0.3'))
        assert interval.upper == inf
