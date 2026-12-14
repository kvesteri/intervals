"""Python tools for handling intervals (ranges of comparable objects)."""

from .exc import IllegalArgument, IntervalException, RangeBoundsException
from .interval import (
    AbstractInterval,
    canonicalize,
    CharacterInterval,
    DateInterval,
    DateTimeInterval,
    DecimalInterval,
    FloatInterval,
    Interval,
    IntervalFactory,
    IntInterval,
    NumberInterval,
)

__all__ = (
    'AbstractInterval',
    'CharacterInterval',
    'DateInterval',
    'DateTimeInterval',
    'DecimalInterval',
    'FloatInterval',
    'IllegalArgument',
    'IntInterval',
    'Interval',
    'IntervalException',
    'IntervalFactory',
    'NumberInterval',
    'RangeBoundsException',
    'canonicalize',
)


__version__ = '0.9.1'
