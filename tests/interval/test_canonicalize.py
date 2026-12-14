from datetime import date

import pytest
from infinity import inf, is_infinite

from intervals import canonicalize, DateInterval, IntInterval


def test_canonicalize_integer_intervals() -> None:
    assert str(canonicalize(IntInterval([1, 4]))) == '[1, 5)'
    assert str(canonicalize(
        IntInterval((1, 7)), lower_inc=True, upper_inc=True,
    )) == '[2, 6]'
    assert str(canonicalize(
        IntInterval([1, 7]), lower_inc=False, upper_inc=True,
    )) == '(0, 7]'


def test_canonicalize_date_intervals() -> None:
    interval = canonicalize(DateInterval([date(2000, 2, 2), date(2000, 2, 6)]))
    assert interval.upper == date(2000, 2, 7)


@pytest.mark.parametrize('interval', (
    IntInterval((None, None)),
    IntInterval([None, None]),
    IntInterval.at_least(3),
    IntInterval.at_most(3),
    IntInterval([1, inf]),
    IntInterval([-inf, 1]),
))
@pytest.mark.parametrize(('lower_inc', 'upper_inc'), (
    (True, False),
    (True, True),
    (False, False),
))
def test_canonicalize_keeps_infinite_bounds(
    interval: IntInterval,
    lower_inc: bool,
    upper_inc: bool,
) -> None:
    # Regression test for #37: an infinite bound's inclusiveness flipped,
    # so the canonical interval did or didn't hold infinity.
    result = canonicalize(interval, lower_inc=lower_inc, upper_inc=upper_inc)
    assert (inf in result) is (inf in interval)
    assert (-inf in result) is (-inf in interval)
    if is_infinite(interval.lower):
        assert result.lower_inc is interval.lower_inc
    if is_infinite(interval.upper):
        assert result.upper_inc is interval.upper_inc


def test_intervals_differing_in_infinity_are_not_equal() -> None:
    assert IntInterval([1, inf]) != IntInterval.at_least(1)
    assert IntInterval((None, None)) != IntInterval([None, None])


@pytest.mark.parametrize('interval', (
    IntInterval((None, None)),
    IntInterval.greater_than(3),
    IntInterval.less_than(3),
))
def test_length_of_unbounded_interval(interval: IntInterval) -> None:
    assert interval.length == inf
