"""Python tools for handling intervals (ranges of comparable objects)."""

from .exc import (
    IllegalArgument,
    IllegalArgumentError,
    IntervalError,
    IntervalException,
    InvalidBoundError,
    RangeBoundsError,
    RangeBoundsException,
)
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
    'IllegalArgumentError',
    'IntInterval',
    'Interval',
    'IntervalError',
    'IntervalException',
    'IntervalFactory',
    'InvalidBoundError',
    'NumberInterval',
    'RangeBoundsError',
    'RangeBoundsException',
    'canonicalize',
)


__version__ = '0.9.1'
