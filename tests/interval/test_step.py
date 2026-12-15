from decimal import Decimal

import pytest
from infinity import inf

from intervals import (
    canonicalize,
    DecimalInterval,
    FloatInterval,
    IntInterval,
)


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


EVENS = IntInterval([0, 10], step=2)


class TestStepIsKept:
    @pytest.mark.parametrize('result', (
        pytest.param(canonicalize(EVENS), id='canonicalize'),
        pytest.param(IntInterval(EVENS), id='copy'),
        pytest.param(EVENS.replace(upper=6), id='replace'),
        pytest.param(EVENS + IntInterval([2, 4], step=2), id='add'),
        pytest.param(EVENS - IntInterval([2, 4], step=2), id='sub'),
        pytest.param(EVENS & IntInterval([4, 20], step=2), id='and'),
        pytest.param(EVENS | IntInterval([4, 20], step=2), id='or'),
        pytest.param(EVENS.glb(IntInterval([4, 20], step=2)), id='glb'),
        pytest.param(EVENS.lub(IntInterval([4, 20], step=2)), id='lub'),
    ))
    def test_result_keeps_shared_step(self, result: IntInterval) -> None:
        assert result.step == 2

    def test_different_steps_give_default_step(self) -> None:
        # [0, 10] with step 2 plus [1, 5] holds odd numbers too.
        result = EVENS + IntInterval([1, 5])
        assert (str(result), result.step) == ('[1, 15]', 1)

    def test_canonical_form_holds_the_same_values(self) -> None:
        assert str(canonicalize(EVENS)) == '[0, 12)'
        assert canonicalize(EVENS) == EVENS


class TestStepEquality:
    def test_different_steps_are_not_equal(self) -> None:
        # {0, 2, ..., 10} and {0, 1, ..., 11} had the same canonical form.
        assert IntInterval([0, 11]) != EVENS
        assert EVENS != [0, 10]

    def test_equal_to_itself_and_copies(self) -> None:
        assert EVENS == EVENS  # ruff: ignore[comparison-with-itself]
        assert IntInterval([0, 10], step=2) == EVENS
        assert hash(EVENS) == hash(IntInterval(EVENS))
        same = {IntInterval.from_string('[0, 11)', step=2), EVENS}
        assert len(same) == 1

    def test_empty_intervals_are_equal_whatever_the_step(self) -> None:
        assert IntInterval((0, 2), step=2) == IntInterval((5, 6))


class TestStepMembership:
    @pytest.mark.parametrize(('value', 'expected'), (
        (4, True),
        (10, True),
        (5, False),
        (4.0, True),
        (5.0, False),
        (Decimal(5), False),
        ('5', False),
        (12, False),
    ))
    def test_value_in_interval(self, value: object, expected: bool) -> None:
        assert (value in EVENS) is expected

    @pytest.mark.parametrize(('value', 'expected'), (
        (IntInterval([2, 6], step=2), True),
        (IntInterval([4, 8], step=4), True),
        (IntInterval([4, 4]), True),
        (IntInterval.from_string('(1, 3)'), True),
        (IntInterval([2, 3]), False),
        (IntInterval([4, 12], step=4), False),
        # A list means every integer between its bounds.
        ([2, 4], False),
        (IntInterval.from_string('[5, 5)'), True),
    ))
    def test_interval_in_interval(
        self,
        value: object,
        expected: bool,
    ) -> None:
        assert (value in EVENS) is expected

    def test_float_steps(self) -> None:
        halves = FloatInterval([0, 10], step=0.5)
        assert 2.5 in halves
        assert 2.3 not in halves
        assert FloatInterval([1.0, 1.0]) in halves
        assert FloatInterval([1, 2]) not in halves

    def test_decimal_steps(self) -> None:
        tenths = DecimalInterval([0, 1], step=Decimal('0.1'))
        assert Decimal('0.3') in tenths
        assert 0.3 in tenths
        assert Decimal('0.35') not in tenths
        not_a_number = float('nan')
        assert not_a_number not in tenths
