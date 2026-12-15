from datetime import date, datetime, timedelta, timezone, UTC

import pytest
from infinity import inf

from intervals import DateInterval, DateTimeInterval, InvalidBoundError


@pytest.mark.parametrize(('string', 'expected'), (
    # Regression tests for #45: date intervals couldn't be parsed.
    ('[2000-01-01,]', (date(2000, 1, 1), inf, True, True)),
    (
        '[2000-01-01, 2000-02-01)',
        (date(2000, 1, 1), date(2000, 2, 1), True, False),
    ),
    ('(, 2000-01-01]', (-inf, date(2000, 1, 1), False, True)),
))
def test_date_interval_from_string(
    string: str,
    expected: tuple[object, object, bool, bool],
) -> None:
    interval = DateInterval.from_string(string)
    assert (
        interval.lower,
        interval.upper,
        interval.lower_inc,
        interval.upper_inc,
    ) == expected


def test_datetime_interval_from_string() -> None:
    interval = DateTimeInterval.from_string(
        '[2000-01-01T10:00+00:00, 2000-01-02 11:30+02:00)',
    )
    assert interval.lower == datetime(2000, 1, 1, 10, tzinfo=UTC)
    assert interval.upper == datetime(
        2000, 1, 2, 11, 30, tzinfo=timezone(timedelta(hours=2)),
    )
    assert interval.lower_inc
    assert not interval.upper_inc


@pytest.mark.parametrize('interval', (
    DateInterval([date(2000, 1, 1), date(2000, 2, 1)]),
    DateInterval([date(2000, 1, 1), None]),
    DateTimeInterval((
        datetime(2000, 1, 1, 8, 15, tzinfo=UTC),
        datetime(2000, 1, 2, tzinfo=UTC),
    )),
))
def test_str_round_trips(interval: DateInterval | DateTimeInterval) -> None:
    assert type(interval).from_string(str(interval)) == interval


@pytest.mark.parametrize('string', ('[2000-13-01,]', '[(2000-01-01),]'))
def test_invalid_date_string(string: str) -> None:
    with pytest.raises(
        InvalidBoundError, match=r'month must be|Invalid isoformat',
    ):
        DateInterval.from_string(string)
