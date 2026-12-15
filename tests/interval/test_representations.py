import pytest

from intervals import CharacterInterval, IntInterval


@pytest.mark.parametrize(('interval', 'string'), (
    (IntInterval((1, 3)), '2'),
    (IntInterval([1, 1]), '1'),
    (IntInterval([1, 3]), '1 - 3'),
    (IntInterval.from_string('(1, 5]'), '2 - 5'),
    (IntInterval.from_string('[1,]'), '1 -'),
))
def test_hyphenized(interval: IntInterval, string: str) -> None:
    assert interval.hyphenized == string


@pytest.mark.parametrize('interval', (
    IntInterval([1, 3]),
    IntInterval([-3, -1]),
    IntInterval([-3, 5]),
    IntInterval([-2, -2]),
    IntInterval.at_least(3),
    IntInterval.at_least(-3),
    IntInterval.greater_than(-3),
))
def test_hyphenized_round_trip(interval: IntInterval) -> None:
    result = IntInterval.from_string(interval.hyphenized)
    assert {v for v in range(-9, 9) if v in result} == {
        v for v in range(-9, 9) if v in interval
    }


@pytest.mark.parametrize(('interval', 'message'), (
    # ' - 3' read back as the single value -3, and an empty interval was
    # written as one of its bounds.
    (IntInterval.at_most(3), 'without a lower bound'),
    (IntInterval.all(), 'without a lower bound'),
    (IntInterval.from_string('[3, 3)'), 'Empty'),
    (IntInterval((1, 2)), 'Empty'),
))
def test_hyphenized_refuses_what_it_cannot_write(
    interval: IntInterval,
    message: str,
) -> None:
    with pytest.raises(TypeError, match=message):
        _ = interval.hyphenized


def test_trailing_hyphen_after_negative_number() -> None:
    # '-3 -' raised ValueError.
    assert IntInterval.from_string('-3 -') == IntInterval([-3, None])


@pytest.mark.parametrize('bounds', (
    ['a', 'b,c'],
    [' a', 'b '],
    ['say "hi"', 'z'],
    ['back\\slash', 'z'],
    [',', '\\'],
    ['a', 'x, y, z'],
))
def test_character_interval_str_round_trips(bounds: list[str]) -> None:
    # Commas broke parsing, surrounding whitespace was stripped, and quotes
    # and backslashes didn't survive.
    for lower_inc in (True, False):
        interval = CharacterInterval(bounds, lower_inc=lower_inc)
        assert CharacterInterval.from_string(str(interval)).equals(interval)


@pytest.mark.parametrize(('interval', 'string'), (
    (CharacterInterval(['a', 'b,c']), '[a, "b,c"]'),
    (CharacterInterval([' a', 'b']), '[" a", b]'),
    (CharacterInterval(['say "hi"', 'z']), r'["say \"hi\"", z]'),
    (CharacterInterval(['a\\b', 'z']), r'["a\\b", z]'),
    (CharacterInterval(['a', 'b c']), '[a, b c]'),
    (CharacterInterval.at_least('a,b'), '["a,b",)'),
))
def test_str_quotes_bounds_that_need_it(
    interval: CharacterInterval,
    string: str,
) -> None:
    assert str(interval) == string


@pytest.mark.parametrize(('string', 'bounds'), (
    ('["a, b", c]', ('a, b', 'c')),
    ('[" a ", b]', (' a ', 'b')),
    (r'["a\"b", c]', ('a"b', 'c')),
    ('[a, "b"]', ('a', 'b')),
    ('[, "x"]', (None, 'x')),
))
def test_from_string_reads_quoted_bounds(
    string: str,
    bounds: tuple[str | None, str],
) -> None:
    assert CharacterInterval.from_string(string) == CharacterInterval(
        list(bounds),
    )


def test_numbers_are_written_as_before() -> None:
    assert str(IntInterval.from_string('(1, 5]')) == '(1, 5]'
    assert str(IntInterval.at_most(3)) == '(, 3]'
