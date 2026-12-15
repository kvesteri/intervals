import copy
import pickle

import pytest
from infinity import inf

from intervals import FloatInterval, IntInterval


@pytest.mark.parametrize(('name', 'value'), (
    ('lower', 3),
    ('upper', 9),
    ('lower_inc', False),
    ('upper_inc', True),
    ('step', 2),
    ('type', float),
    ('anything', 1),
))
def test_attributes_cannot_be_set(name: str, value: object) -> None:
    interval = IntInterval.from_string('[1, 5)')
    with pytest.raises(AttributeError, match='immutable; use replace'):
        setattr(interval, name, value)
    assert interval == IntInterval.from_string('[1, 5)')


def test_attributes_cannot_be_deleted() -> None:
    interval = IntInterval([1, 5])
    with pytest.raises(AttributeError, match='immutable'):
        del interval.lower_inc


def test_hash_cannot_change_in_a_set() -> None:
    interval = IntInterval([1, 3])
    intervals = {interval}
    with pytest.raises(AttributeError):
        interval.upper = 10  # type: ignore[misc]
    assert interval in intervals


@pytest.mark.parametrize(('changes', 'expected'), (
    ({'upper': 10}, '[1, 10)'),
    ({'lower': None}, '[, 5)'),
    ({'lower_inc': False, 'upper_inc': True}, '(1, 5]'),
    ({'upper': inf}, '[1,)'),
))
def test_replace(changes: dict[str, object], expected: str) -> None:
    interval = IntInterval.from_string('[1, 5)')
    result = interval.replace(**changes)  # type: ignore[arg-type]
    assert str(result) == expected
    assert str(interval) == '[1, 5)'


def test_replace_keeps_class_and_step() -> None:
    interval = IntInterval([0, 10], step=2)
    result = interval.replace(lower=4)
    assert type(result) is IntInterval
    assert result.step == 2


def test_replace_rounds_to_a_new_step() -> None:
    result = IntInterval([0, 10]).replace(step=3)
    assert (result.lower, result.upper, result.step) == (0, 9, 3)


@pytest.mark.parametrize('clone', (
    copy.copy,
    copy.deepcopy,
    lambda interval: pickle.loads(pickle.dumps(interval)),
))
def test_copies_are_equal(clone: object) -> None:
    interval = FloatInterval.from_string('(1.5, 2]')
    result = clone(interval)  # type: ignore[operator]
    assert result == interval
    assert hash(result) == hash(interval)
