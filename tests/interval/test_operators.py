import operator
from collections.abc import Callable
from datetime import date

import pytest
from infinity import inf

from intervals import (
    DateInterval,
    DateTimeInterval,
    FloatInterval,
    IllegalArgumentError,
    IntInterval,
)


class TestComparisonOperators:
    @pytest.mark.parametrize(('comparison', 'result'), (
        (IntInterval([1, 3]) == IntInterval([1, 3]), True),
        (IntInterval([1, 3]) == IntInterval([1, 4]), False),
        # Only intervals are compared (#12 of the review): a value never
        # equals an interval.
        (IntInterval([inf, inf]) == inf, False),
        (IntInterval([3, 3]) == 3, False),
        (IntInterval([3, 3]) == IntInterval(3), True),
        (IntInterval([3, 3]) == 5, False),
        (IntInterval([3, 3]) == 'something', False),
        (
            IntInterval([3, 3]) ==
            DateInterval([date(2011, 1, 1), date(2011, 1, 1)]),
            False,
        ),
        # operator.eq, because `== None` reads as a mistake.
        (operator.eq(IntInterval.from_string('(,)'), None), False),
        (
            DateInterval([date(2000, 1, 1), date(2001, 1, 1)]) ==
            -12312321312312312312123123,
            False,
        ),
    ))
    def test_eq_operator(self, comparison: bool, result: bool) -> None:
        assert comparison is result

    @pytest.mark.parametrize(('comparison', 'result'), (
        (IntInterval([1, 3]) != IntInterval([1, 3]), False),
        (IntInterval([1, 3]) != IntInterval([1, 4]), True),
        (IntInterval([inf, inf]) != inf, True),
        (IntInterval([3, 3]) != 3, True),
        (IntInterval([3, 3]) != IntInterval(3), False),
        (IntInterval([3, 3]) != 5, True),
        (IntInterval([3, 3]) != 'something', True),
        (operator.ne(IntInterval.from_string('(,)'), None), True),
    ))
    def test_ne_operator(self, comparison: bool, result: bool) -> None:
        assert comparison is result

    @pytest.mark.parametrize(('interval1', 'interval2'), (
        (IntInterval([None, None]), DateInterval([None, None])),
        (IntInterval([1, 2]), FloatInterval([1, 2])),
        (
            DateInterval([date(2000, 1, 1), date(2000, 1, 2)]),
            IntInterval([1, 2]),
        ),
    ))
    def test_eq_is_symmetric_across_types(
        self,
        interval1: IntInterval | DateInterval,
        interval2: DateInterval | FloatInterval | IntInterval,
    ) -> None:
        # Regression test for #34: a discrete interval compared to a
        # continuous one raised TypeError instead of returning False.
        assert (interval1 == interval2) is False
        assert (interval2 == interval1) is False
        assert (interval1 != interval2) is True
        assert (interval2 != interval1) is True

    @pytest.mark.parametrize(('comparison', 'result'), (
        (IntInterval([1, 3]) > IntInterval([0, 2]), True),
        (IntInterval((1, 4)) > 1, False),
        (IntInterval((1, 6)) > [1, 6], False),
        (IntInterval((1, 6)) > 0, True),
    ))
    def test_gt_operator(self, comparison: bool, result: bool) -> None:
        assert comparison is result

    @pytest.mark.parametrize(('comparison', 'result'), (
        (IntInterval([1, 3]) >= IntInterval([0, 2]), True),
        (IntInterval((1, 4)) >= 1, False),
        (IntInterval((1, 6)) >= [1, 6], False),
        (IntInterval((1, 6)) >= 0, True),
    ))
    def test_ge_operator(self, comparison: bool, result: bool) -> None:
        assert comparison is result

    @pytest.mark.parametrize(('comparison', 'result'), (
        (IntInterval([0, 2]) < IntInterval([1, 3]), True),
        (IntInterval([2, 3]) < IntInterval([2, 3]), False),
        (IntInterval([2, 5]) < 6, True),
        (IntInterval([2, 5]) < 5, False),
        (IntInterval([2, 5]) < inf, True),
    ))
    def test_lt_operator(self, comparison: bool, result: bool) -> None:
        assert comparison is result

    @pytest.mark.parametrize(('comparison', 'result'), (
        (IntInterval([0, 2]) <= IntInterval([1, 3]), True),
        (IntInterval([1, 3]) <= IntInterval([1, 3]), True),
        (IntInterval([1, 7]) <= 8, True),
        (IntInterval([1, 6]) <= 5, False),
        (IntInterval([1, 5]) <= inf, True),
    ))
    def test_le_operator(self, comparison: bool, result: bool) -> None:
        assert comparison is result

    def test_integer_comparison(self) -> None:
        assert IntInterval([2, 2]) <= 3
        assert IntInterval([1, 3]) >= 0
        assert IntInterval([2, 2]) == IntInterval(2)
        assert IntInterval([2, 2]) != IntInterval(3)

    @pytest.mark.parametrize('value', (
        IntInterval([0, 2]),
        1,
        1.0,
        (-1, 1),
    ))
    def test_contains_operator_for_inclusive_interval(
        self,
        value: object,
    ) -> None:
        assert value in IntInterval([-1, 2])

    @pytest.mark.parametrize('value', (
        IntInterval([0, 2]),
        2,
        [-1, 1],
    ))
    def test_contains_operator_for_non_inclusive_interval(
        self,
        value: object,
    ) -> None:
        assert value not in IntInterval((-1, 2))

    @pytest.mark.parametrize(('interval1', 'interval2', 'expected'), (
        (IntInterval((0, 2)), IntInterval((0, 2)), True),
        (IntInterval([0, 2]), IntInterval([0, 2]), True),
        (
            IntInterval.from_string('[0, 2)'),
            IntInterval.from_string('[0, 2)'),
            True,
        ),
        (
            IntInterval.from_string('(0, 2]'),
            IntInterval.from_string('(0, 2]'),
            True,
        ),
        (IntInterval((0, 2)), IntInterval((1, 2)), False),
        (IntInterval((0, 2)), IntInterval((0, 1)), False),
        (IntInterval((0, 2)), IntInterval([0, 1]), False),
        (IntInterval((0, 2)), FloatInterval((0, 1)), False),
    ))
    def test_hash_operator_with_interval_attributes(
        self,
        interval1: IntInterval,
        interval2: IntInterval | FloatInterval,
        expected: bool,
    ) -> None:
        actual = (hash(interval1) == hash(interval2))
        assert actual == expected

    @pytest.mark.parametrize(('contains_check', 'expected'), (
        (IntInterval([0, 2]) in {IntInterval([0, 2]): ''}, True),
        (IntInterval([0, 2]) in {IntInterval((0, 2)): ''}, False),
        (
            IntInterval([0, 2]) in {IntInterval([0, 2]), IntInterval([5, 6])},
            True,
        ),
    ))
    def test_hash_operator_with_collections(
        self,
        contains_check: bool,
        expected: bool,
    ) -> None:
        assert contains_check is expected


class TestDiscreteRangeComparison:
    @pytest.mark.parametrize(('interval', 'interval2'), (
        ('[1, 3]', '[1, 4)'),
        ('(1, 5]', '[2, 5]'),
        ('(1, 6)', '[2, 5]'),
    ))
    def test_eq_operator(self, interval: str, interval2: str) -> None:
        assert (
            IntInterval.from_string(interval) ==
            IntInterval.from_string(interval2)
        )


class TestBinaryOperators:
    @pytest.mark.parametrize(('interval1', 'interval2', 'result'), (
        ('(2, 3]', '[3, 4)', IntInterval([3, 3])),
        ('(2, 10]', '[3, 40]', IntInterval([3, 10])),
        ('[0, 0]', '[0, 0]', IntInterval.from_string('[0, 0]')),
        ('[0, 0]', '(0, 0]', IntInterval.from_string('(0, 0]')),
        ('[0, 0)', '[0, 0]', IntInterval.from_string('[0, 0)')),
        ('(2, 2]', '(2, 2]', IntInterval.from_string('(2, 2]')),
        ('[2, 2)', '[2, 2)', IntInterval.from_string('[2, 2)')),
        ('(2, 3)', '[3, 4]', IntInterval.from_string('[3, 3)')),
        ('[2, 3]', '(3, 4)', IntInterval.from_string('(3, 3]')),
        # No integer lies between them, so they meet in an empty range (#44).
        ('(2, 3]', '[4, 40]', IntInterval.from_string('[4, 4)')),
    ))
    def test_and_operator(
        self,
        interval1: str,
        interval2: str,
        result: IntInterval,
    ) -> None:
        assert (
            IntInterval.from_string(interval1) &
            IntInterval.from_string(interval2) ==
            result
        )

    @pytest.mark.parametrize(('interval1', 'interval2'), (
        ('[2, 2]', '[5, 7)'),
        # (1, 3) holds only 2 and (3, 5) only 4. (2, 3) and (3, 4) were
        # here, but both are empty, and empty intervals combine with any.
        ('(1, 3)', '(3, 5)'),
    ))
    def test_and_operator_of_disjoint_intervals_is_empty(
        self,
        interval1: str,
        interval2: str,
    ) -> None:
        # This raised IllegalArgumentError, as | still does.
        for first, second in ((interval1, interval2), (interval2, interval1)):
            result = (
                IntInterval.from_string(first) &
                IntInterval.from_string(second)
            )
            assert result.empty
            assert type(result) is IntInterval

    @pytest.mark.parametrize(('interval1', 'interval2'), (
        ('[2, 2]', '[5, 7)'),
        # (1, 3) holds only 2 and (3, 5) only 4. (2, 3) and (3, 4) were
        # here, but both are empty, and empty intervals combine with any.
        ('(1, 3)', '(3, 5)'),
    ))
    def test_or_operator_with_illegal_arguments(
        self,
        interval1: str,
        interval2: str,
    ) -> None:
        with pytest.raises(IllegalArgumentError):
            (
                IntInterval.from_string(interval1) |
                IntInterval.from_string(interval2)
            )

    @pytest.mark.parametrize(('interval1', 'interval2', 'result'), (
        ('(2, 3]', '[3, 4)', IntInterval.from_string('(2, 4)')),
        ('(2, 10]', '[3, 40]', IntInterval.from_string('(2, 40]')),
        ('[0, 0]', '[0, 0]', IntInterval.from_string('[0, 0]')),
        ('[0, 0]', '(0, 0]', IntInterval.from_string('[0, 0]')),
        ('[0, 0)', '[0, 0]', IntInterval.from_string('[0, 0]')),
        ('(2, 2]', '(2, 2]', IntInterval.from_string('(2, 2]')),
        ('[2, 2)', '[2, 2)', IntInterval.from_string('[2, 2)')),
        ('(2, 3)', '[3, 4]', IntInterval.from_string('(2, 4]')),
        ('[2, 3]', '(3, 4)', IntInterval.from_string('[2, 4)')),
        # No integer lies between them, so they join up (#44).
        ('(2, 3]', '[4, 40]', IntInterval.from_string('[3, 40]')),
    ))
    def test_or_operator(
        self,
        interval1: str,
        interval2: str,
        result: IntInterval,
    ) -> None:
        assert (
            IntInterval.from_string(interval1) |
            IntInterval.from_string(interval2) ==
            result
        )


class TestEmptyIntervals:
    # Regression tests for #43: empty intervals with different bounds were
    # unequal, although they hold the same (no) values.
    @pytest.mark.parametrize(('interval1', 'interval2'), (
        (IntInterval.from_string('[5, 5)'), IntInterval.from_string('[3, 3)')),
        (IntInterval.from_string('[5, 5)'), IntInterval((2, 3))),
        (
            FloatInterval.from_string('(5, 5]'),
            FloatInterval.from_string('[1, 1)'),
        ),
        (
            FloatInterval([0, 5]) & FloatInterval((5, 15)),
            FloatInterval.from_string('[2, 2)'),
        ),
    ))
    def test_empty_intervals_are_equal(
        self,
        interval1: IntInterval | FloatInterval,
        interval2: IntInterval | FloatInterval,
    ) -> None:
        assert interval1 == interval2
        assert (interval1 != interval2) is False
        assert hash(interval1) == hash(interval2)
        assert len({interval1, interval2}) == 1

    def test_empty_intervals_of_different_types_are_not_equal(self) -> None:
        empty_int = IntInterval.from_string('[5, 5)')
        empty_float = FloatInterval.from_string('[5, 5)')
        assert empty_int != empty_float
        assert empty_float != empty_int

    @pytest.mark.parametrize('other', (
        IntInterval([5, 5]),
        IntInterval([1, 9]),
        5,
    ))
    def test_empty_interval_is_not_equal_to_non_empty(
        self,
        other: IntInterval | int,
    ) -> None:
        empty = IntInterval.from_string('[5, 5)')
        assert empty != other
        assert other != empty

    def test_equal_discrete_intervals_hash_equal(self) -> None:
        closed = IntInterval([1, 4])
        half_open = IntInterval.from_string('[1, 5)')
        assert closed == half_open
        assert hash(closed) == hash(half_open)


class TestContainsValue:
    @pytest.mark.parametrize(('value', 'interval', 'expected'), (
        (3, IntInterval([1, 5]), True),
        (1, IntInterval((1, 5)), False),
        (5, IntInterval.from_string('[1, 5]'), True),
        (6, IntInterval.at_least(3), True),
        (2, IntInterval.at_least(3), False),
        (2.5, FloatInterval((2.5, 3)), False),
        (2.5, FloatInterval.from_string('[2.5, 3)'), True),
        (date(2000, 1, 1), DateInterval.less_than(date(2000, 1, 2)), True),
    ))
    def test_value_in_interval(
        self,
        value: object,
        interval: IntInterval | FloatInterval | DateInterval,
        expected: bool,
    ) -> None:
        assert (value in interval) is expected

    def test_value_of_bound_type_builds_no_interval(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Regression test for #32: `in` built an interval from the value,
        # which made it about 25 times slower than comparing the bounds.
        interval = IntInterval([2000, 2500])

        def fail(*args: object, **kwargs: object) -> None:
            pytest.fail(f'built an interval: {args}, {kwargs}')

        monkeypatch.setattr(IntInterval, '__init__', fail)
        assert 2222 in interval
        assert 1999 not in interval

    def test_other_values_are_still_coerced(self) -> None:
        assert 2.0 in IntInterval([1, 3])
        assert IntInterval([2, 3]) in IntInterval([1, 3])
        assert [2, 3] in IntInterval([1, 3])


class TestSetOperationsWithEmpty:
    # An empty interval combined with one it wasn't "connected" to raised
    # IllegalArgumentError, depending on where its bounds happened to be.
    @pytest.mark.parametrize('other', (
        IntInterval([1, 2]),
        IntInterval.at_least(3),
        IntInterval.all(),
        IntInterval.from_string('[9, 9)'),
    ))
    def test_union(self, other: IntInterval) -> None:
        empty = IntInterval.from_string('[5, 5)')
        assert (other | empty) == other
        assert (empty | other) == other

    @pytest.mark.parametrize('other', (
        IntInterval([1, 2]),
        IntInterval.at_least(3),
        IntInterval.all(),
    ))
    def test_intersection(self, other: IntInterval) -> None:
        empty = IntInterval.from_string('[5, 5)')
        assert (other & empty).empty
        assert (empty & other).empty

    def test_float_intervals(self) -> None:
        empty = FloatInterval.from_string('(1.5, 1.5]')
        assert (FloatInterval([7, 8]) | empty) == FloatInterval([7, 8])
        assert (FloatInterval([7, 8]) & empty).empty


class TestSetOperationsCoerceOperands:
    # & and | raised AttributeError for anything but an interval, while
    # +, -, == and the comparisons took lists, tuples and numbers.
    @pytest.mark.parametrize(('expression', 'result'), (
        (lambda: IntInterval([1, 5]) & [2, 9], IntInterval([2, 5])),
        (lambda: [2, 9] & IntInterval([1, 5]), IntInterval([2, 5])),
        (
            lambda: IntInterval([1, 5]) & (2, 9),
            IntInterval.from_string('(2, 5]'),
        ),
        (lambda: IntInterval([1, 5]) & 3, IntInterval([3, 3])),
        (lambda: 3 & IntInterval([1, 5]), IntInterval([3, 3])),
        (lambda: IntInterval([1, 5]) | [4, 9], IntInterval([1, 9])),
        (
            lambda: (4, 9) | IntInterval([1, 5]),
            IntInterval.from_string('[1, 9)'),
        ),
        (lambda: IntInterval([1, 5]) | 6, IntInterval([1, 6])),
        (lambda: 6 | IntInterval([1, 5]), IntInterval([1, 6])),
        (lambda: FloatInterval([1, 5]) | [2.5, 9], FloatInterval([1, 9])),
        (lambda: IntInterval([1, 5]) & [None, 3], IntInterval([1, 3])),
    ))
    def test_coerced(
        self,
        expression: Callable[[], IntInterval | FloatInterval],
        result: IntInterval | FloatInterval,
    ) -> None:
        assert expression() == result

    @pytest.mark.parametrize('operand', ('a', None, object(), {1}))
    def test_other_operands_raise_type_error(self, operand: object) -> None:
        with pytest.raises(TypeError):
            _ = IntInterval([1, 5]) & operand
        with pytest.raises(TypeError):
            _ = IntInterval([1, 5]) | operand

    def test_disconnected_lists(self) -> None:
        assert (IntInterval([1, 5]) & [7, 9]).empty
        with pytest.raises(IllegalArgumentError):
            _ = [7, 9] | IntInterval([1, 5])


NON_OPERANDS = (None, object(), 'a', {1}, date(2000, 1, 1))


class TestNonIntervalOperands:
    # Operands that can't be made an interval used to raise AttributeError,
    # such as "'NoneType' object has no attribute 'lower'".
    @pytest.mark.parametrize('operand', NON_OPERANDS)
    def test_not_in_interval(self, operand: object) -> None:
        assert operand not in IntInterval([1, 5])

    @pytest.mark.parametrize('operand', NON_OPERANDS)
    def test_not_in_unbounded_interval(self, operand: object) -> None:
        # 'a' in IntInterval.all() was True.
        assert operand not in IntInterval.all()

    @pytest.mark.parametrize('operand', (None, 1))
    @pytest.mark.parametrize('interval', (
        DateInterval.all(),
        DateTimeInterval.all(),
    ))
    def test_not_in_other_types(
        self,
        interval: DateInterval | DateTimeInterval,
        operand: object,
    ) -> None:
        assert operand not in interval

    @pytest.mark.parametrize('operand', NON_OPERANDS)
    @pytest.mark.parametrize('operation', (
        operator.lt,
        operator.le,
        operator.gt,
        operator.ge,
        operator.add,
        operator.sub,
        lambda interval, operand: operand < interval,
        lambda interval, operand: operand - interval,
    ))
    def test_operators_raise_type_error(
        self,
        operation: Callable[[IntInterval, object], object],
        operand: object,
    ) -> None:
        with pytest.raises(TypeError, match=r'not supported|unsupported'):
            operation(IntInterval([1, 5]), operand)

    @pytest.mark.parametrize('operand', NON_OPERANDS)
    @pytest.mark.parametrize('method', ('glb', 'lub', 'inf', 'sup'))
    def test_methods_raise_type_error(
        self,
        method: str,
        operand: object,
    ) -> None:
        with pytest.raises(TypeError, match=rf'{method}\(\) takes'):
            getattr(IntInterval([1, 5]), method)(operand)

    @pytest.mark.parametrize('operand', NON_OPERANDS)
    def test_equality_is_false(self, operand: object) -> None:
        assert (IntInterval([1, 5]) == operand) is False
        assert (IntInterval([1, 5]) != operand) is True


class TestEqualityWithNonIntervals:
    # IntInterval([2, 2]) equalled 2 and the tuple (1, 3), and
    # IntInterval([1, 3]) equalled (0, 4), but their hashes differed, so
    # sets and dicts treated equal objects as different.
    @pytest.mark.parametrize(('interval', 'other'), (
        (IntInterval([2, 2]), 2),
        (IntInterval((1, 3)), 2),
        (IntInterval([2, 2]), (1, 3)),
        (IntInterval([1, 3]), (0, 4)),
        (IntInterval([1, 3]), [1, 3]),
        (FloatInterval([2, 2]), 2.0),
        (IntInterval.all(), inf),
    ))
    def test_not_equal(
        self,
        interval: IntInterval | FloatInterval,
        other: object,
    ) -> None:
        assert (interval == other) is False
        assert (other == interval) is False
        assert (interval != other) is True

    def test_sets_and_dicts(self) -> None:
        intervals = {IntInterval([2, 2]), IntInterval([5, 6])}
        assert 2 not in intervals
        assert IntInterval(2) in intervals
        assert len({IntInterval([2, 2]), 2}) == 2

    @pytest.mark.parametrize(('first', 'second'), (
        (IntInterval([1, 4]), IntInterval.from_string('[1, 5)')),
        (IntInterval((1, 3)), IntInterval([2, 2])),
        (IntInterval.from_string('[5, 5)'), IntInterval((2, 3))),
        (FloatInterval([1, 2]), FloatInterval([1.0, 2.0])),
    ))
    def test_equal_intervals_hash_equally(
        self,
        first: IntInterval | FloatInterval,
        second: IntInterval | FloatInterval,
    ) -> None:
        assert first == second
        assert hash(first) == hash(second)


class TestDisjointIntersection:
    @pytest.mark.parametrize(('first', 'second'), (
        (IntInterval([1, 3]), IntInterval([7, 9])),
        (IntInterval.at_most(3), IntInterval.at_least(7)),
        (FloatInterval([1, 3]), FloatInterval([3.5, 9])),
        (FloatInterval.less_than(3), FloatInterval.at_least(5)),
        (IntInterval([0, 10], step=5), IntInterval([15, 20], step=5)),
        (
            DateInterval([date(2000, 1, 1), date(2000, 1, 5)]),
            DateInterval([date(2000, 2, 1), date(2000, 2, 5)]),
        ),
    ))
    def test_is_empty(
        self,
        first: IntInterval | FloatInterval | DateInterval,
        second: IntInterval | FloatInterval | DateInterval,
    ) -> None:
        for result in (first & second, second & first):
            assert result.empty
            assert type(result) is type(first)
            assert result.step == first.step

    def test_empty_result_sits_at_the_gap(self) -> None:
        assert str(IntInterval([1, 3]) & IntInterval([7, 9])) == '[3, 3)'
        assert str(IntInterval([7, 9]) & IntInterval([1, 3])) == '[3, 3)'
