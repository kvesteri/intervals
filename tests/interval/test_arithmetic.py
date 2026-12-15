
import operator
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any, cast

import pytest

from intervals import DateInterval, DecimalInterval, FloatInterval, IntInterval


class TestArithmeticOperators:
    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 3]), IntInterval([1, 2]), [2, 5]),
        (IntInterval([1, 3]), 1, [2, 4]),
    ))
    def test_add_operator(
        self,
        first: IntInterval,
        second: IntInterval | int,
        result: list[int],
    ) -> None:
        assert first + second == IntInterval(result)

    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (1, IntInterval([1, 3]), [2, 4]),
        ([1, 2], IntInterval([1, 2]), [2, 4]),
    ))
    def test_radd_operator(
        self,
        first: int | list[int],
        second: IntInterval,
        result: list[int],
    ) -> None:
        assert first + second == IntInterval(result)

    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 3]), IntInterval([1, 2]), [-1, 2]),
        (IntInterval([1, 3]), 1, [0, 2]),
        (1, IntInterval([1, 3]), [-2, 0]),
    ))
    def test_sub_operator(
        self,
        first: IntInterval | int,
        second: IntInterval | int,
        result: list[int],
    ) -> None:
        assert first - second == IntInterval(result)

    def test_isub_operator(self) -> None:
        range_ = IntInterval([1, 3])
        range_ -= IntInterval([1, 2])
        assert range_ == IntInterval([-1, 2])

    def test_iadd_operator(self) -> None:
        range_ = IntInterval([1, 2])
        range_ += IntInterval([1, 2])
        assert range_ == IntInterval([2, 4])


class TestArithmeticFunctions:
    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 3]), IntInterval([1, 2]), [1, 2]),
        (IntInterval([-2, 2]), 1, [-2, 1]),
    ))
    def test_glb(
        self,
        first: IntInterval,
        second: IntInterval | int,
        result: list[int],
    ) -> None:
        assert first.glb(second) == IntInterval(result)

    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 3]), IntInterval([1, 2]), [1, 3]),
        (IntInterval([-2, 2]), 1, [1, 2]),
    ))
    def test_lub(
        self,
        first: IntInterval,
        second: IntInterval | int,
        result: list[int],
    ) -> None:
        assert first.lub(second) == IntInterval(result)

    @pytest.mark.parametrize(('first', 'second', 'glb', 'lub'), (
        # Each bound keeps the inclusiveness of the interval it came from.
        ('[2, 10]', '(1, 9)', '(1, 9)', '[2, 10]'),
        ('(2, 10)', '[1, 9]', '[1, 9]', '(2, 10)'),
        ('[1, 10)', '(2, 9]', '[1, 9]', '(2, 10)'),
        # At equal values, a closed lower bound is lower than an open one,
        # and a closed upper bound is higher than an open one.
        ('[1, 5]', '(1, 5)', '[1, 5)', '(1, 5]'),
        ('(1, 5)', '[1, 5]', '[1, 5)', '(1, 5]'),
        ('[1, 5)', '[1, 5)', '[1, 5)', '[1, 5)'),
    ))
    def test_glb_and_lub_inclusiveness(
        self,
        first: str,
        second: str,
        glb: str,
        lub: str,
    ) -> None:
        # Regression test for #35: the inclusiveness of each bound came from
        # the wrong interval.
        a = FloatInterval.from_string(first)
        b = FloatInterval.from_string(second)
        assert a.glb(b) == FloatInterval.from_string(glb)
        assert b.glb(a) == FloatInterval.from_string(glb)
        assert a.lub(b) == FloatInterval.from_string(lub)
        assert b.lub(a) == FloatInterval.from_string(lub)

    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 3]), IntInterval([1, 2]), [1, 2]),
        (IntInterval([-2, 2]), 1, [1, 1]),
    ))
    def test_inf(
        self,
        first: IntInterval,
        second: IntInterval | int,
        result: list[int],
    ) -> None:
        assert first.inf(second) == IntInterval(result)

    @pytest.mark.parametrize(('first', 'second', 'result'), (
        (IntInterval([1, 3]), IntInterval([1, 2]), [1, 3]),
        (IntInterval([-2, 2]), 1, [-2, 2]),
    ))
    def test_sup(
        self,
        first: IntInterval,
        second: IntInterval | int,
        result: list[int],
    ) -> None:
        assert first.sup(second) == IntInterval(result)


class TestUnboundedArithmetic:
    # infinity 1.5 gave `3 - inf == inf`, so subtracting with an unbounded
    # interval raised RangeBoundsError or TypeError; 2.0 fixes the sign.
    @pytest.mark.parametrize(('expression', 'result'), (
        (lambda: 1 - IntInterval.at_least(1), '(, 0]'),
        (lambda: 1 - IntInterval.at_most(5), '[-4,)'),
        (lambda: IntInterval([1, 5]) - IntInterval.at_least(3), '(, 2]'),
        (lambda: IntInterval([1, 5]) - IntInterval.all(), '(,)'),
        (lambda: 2.5 - FloatInterval.greater_than(1.0), '(, 1.5)'),
    ))
    def test_subtract_unbounded(
        self,
        expression: Callable[[], IntInterval | FloatInterval],
        result: str,
    ) -> None:
        assert str(expression()) == result

    def test_arithmetic_with_string_raises_type_error(self) -> None:
        with pytest.raises(TypeError):
            IntInterval.all() - 'a'


def floats(value: str) -> FloatInterval:
    return FloatInterval.from_string(value)


def ints(value: str) -> IntInterval:
    return IntInterval.from_string(value)


class TestArithmeticInclusiveness:
    # Bounds of a sum or difference used to be closed, or took the flag of
    # whichever interval was "less".
    @pytest.mark.parametrize(('expression', 'result'), (
        (lambda: floats('(1, 3]') + floats('[0, 1]'), '(1.0, 4.0]'),
        (lambda: floats('[1, 3)') + floats('[0, 1]'), '[1.0, 4.0)'),
        (lambda: floats('(1, 5)') + 1, '(2.0, 6.0)'),
        (lambda: 1 + floats('(1, 5)'), '(2.0, 6.0)'),
        (lambda: floats('(1, 5)') - 1, '(0.0, 4.0)'),
        (lambda: floats('[1, 5)') - floats('[0, 1]'), '[0.0, 5.0)'),
        (lambda: 1 - floats('(1, 5]'), '[-4.0, 0.0)'),
        (lambda: floats('[1, 5)') - floats('(0, 1]'), '[0.0, 5.0)'),
    ))
    def test_continuous(
        self,
        expression: Callable[[], FloatInterval],
        result: str,
    ) -> None:
        assert str(expression()) == result

    @pytest.mark.parametrize(('expression', 'values'), (
        # [1, 3) holds 1 and 2, so the sum holds 2, 3 and 4.
        (lambda: ints('[1, 3)') + ints('[1, 3)'), {2, 3, 4}),
        (lambda: ints('(1, 3]') + ints('[0, 1]'), {2, 3, 4}),
        (lambda: ints('(1, 5)') - 1, {1, 2, 3}),
        (lambda: 10 - ints('(1, 5)'), {6, 7, 8}),
    ))
    def test_discrete(
        self,
        expression: Callable[[], IntInterval],
        values: set[int],
    ) -> None:
        result = expression()
        assert {value for value in range(-20, 20) if value in result} == (
            values
        )

    def test_empty_operand_gives_empty_result(self) -> None:
        empty = ints('[5, 5)')
        assert (empty + IntInterval([1, 2])).empty
        assert (IntInterval([1, 2]) - empty).empty
        assert (3 - empty).empty


class TestScaling:
    @pytest.mark.parametrize(('expression', 'result'), (
        (lambda: -IntInterval([1, 5]), '[-5, -1]'),
        (lambda: -ints('[1, 5)'), '(-5, -1]'),
        (lambda: -IntInterval.at_least(3), '(, -3]'),
        (lambda: -floats('(1.5, 2]'), '[-2.0, -1.5)'),
        (lambda: IntInterval([1, 3]) * 2, '[2, 6]'),
        (lambda: 2 * IntInterval([1, 3]), '[2, 6]'),
        (lambda: IntInterval([1, 3]) * -2, '[-6, -2]'),
        (lambda: ints('[1, 3)') * -2, '(-6, -2]'),
        (lambda: IntInterval([1, 3]) * 0, '[0, 0]'),
        (lambda: IntInterval.at_least(1) * 3, '[3,)'),
        (lambda: IntInterval([1, 3]) * 2.0, '[2, 6]'),
        (lambda: floats('[1, 2)') * 0.1, '[0.1, 0.2)'),
        (lambda: FloatInterval([0.1, 0.5], step=0.1) * 3, '[0.3, 1.5]'),
        (lambda: DecimalInterval([1, 2]) * Decimal('0.1'), '[0.1, 0.2]'),
        (lambda: floats('(1, 3]') / 2, '(0.5, 1.5]'),
        (lambda: floats('(1, 3]') / -2, '[-1.5, -0.5)'),
    ))
    def test_result(
        self,
        expression: Callable[[], IntInterval | FloatInterval],
        result: str,
    ) -> None:
        assert str(expression()) == result

    @pytest.mark.parametrize(('interval', 'factor'), (
        (IntInterval([1, 3]), 2),
        (IntInterval([1, 3]), -2),
        (IntInterval([0, 9], step=3), 2),
        (ints('(1, 6]'), -3),
    ))
    def test_discrete_result_holds_exactly_the_products(
        self,
        interval: IntInterval,
        factor: int,
    ) -> None:
        # The step is scaled too: [1, 3] * 2 holds 2, 4 and 6, not 3 or 5.
        values = {v for v in range(-30, 31) if v in interval}
        result = interval * factor
        assert {v for v in range(-30, 31) if v in result} == {
            v * factor for v in values
        }

    def test_empty_stays_empty(self) -> None:
        assert (-ints('[5, 5)')).empty
        assert (ints('[5, 5)') * 3).empty
        assert (floats('[5, 5)') / 2).empty

    @pytest.mark.parametrize('operation', (
        lambda: IntInterval([1, 3]) * 2.5,
        lambda: IntInterval([1, 3]) / 2,
        lambda: IntInterval([1, 3]) * IntInterval([1, 3]),
        lambda: FloatInterval([1, 2]) * float('inf'),
        lambda: FloatInterval([1, 2]) * float('nan'),
        lambda: FloatInterval([1, 2]) * 'a',
        # Cast, because mypy already knows dates can't be negated.
        lambda: operator.neg(
            cast('Any', DateInterval([date(2000, 1, 1), date(2000, 1, 2)])),
        ),
    ))
    def test_unsupported_raise_type_error(
        self,
        operation: Callable[[], object],
    ) -> None:
        with pytest.raises(TypeError):
            operation()

    def test_division_by_zero(self) -> None:
        with pytest.raises(ZeroDivisionError):
            _ = FloatInterval([1, 3]) / 0
