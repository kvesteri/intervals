Changelog
---------

Here you can see the full list of changes between each intervals release.


Unreleased
^^^^^^^^^^

- Added type annotations and a PEP 561 ``py.typed`` marker
- Added Python 3.12 – 3.15 to the supported versions and test matrix
- Dropped support for Python 3.5 – 3.11; Python 3.12 or newer is now required
- Moved CI from Travis to GitHub Actions
- Made the package and test suite pass ``mypy --strict``
- Added ruff linting to CI
- Enabled all of mypy's optional checks
- Enabled ruff's preview rules
- Enabled every relevant ruff rule
- Replaced isort and flake8 with ruff
- Fixed the ``IntInterval`` coercion error message, which contained a literal ``%s``
- Removed the Python 2 ``__nonzero__`` method
- Made the interval classes generic in their bound type, such as ``IntInterval`` being ``AbstractInterval[int, int]``, so type checkers see the types of bounds and results
- The ``step`` parameter of the factory class methods, such as ``closed()`` and ``from_string()``, is now an explicit keyword argument instead of ``**kwargs``
- ``IntervalParser`` now returns a tuple instead of a list
- **Breaking:** ``lower_inc``, ``upper_inc`` and ``step`` are now keyword-only in interval constructors, ``Interval()`` and ``canonicalize()``
- Renamed the exceptions to ``IntervalError``, ``RangeBoundsError`` and ``IllegalArgumentError``; the old names remain as aliases
- Fixed ``==`` raising ``TypeError`` when comparing a discrete interval with a continuous one; it now returns ``False`` both ways (#34)
- Fixed ``glb()`` and ``lub()`` taking the inclusiveness of a bound from the wrong interval, and documented what they compute (#35)
- Fixed ``DecimalInterval`` step rounding going through floats, which turned bounds such as ``Decimal('0.9')`` into ``Decimal('0.8999999999999999')`` (#57)
- All number intervals now round to ``step`` in Decimal arithmetic, so ``FloatInterval`` gives the nearest float (``0.3``, not ``0.30000000000000004``) and rounding never gives ``-0``. Removed ``py2round()`` and the ``rounding_type`` class attribute
- Discrete intervals with no value between them, such as ``IntInterval('(1, 2]')`` and ``IntInterval('[3, 5]')``, are now connected: ``is_connected()`` returns ``True``, ``|`` joins them and ``&`` gives an empty interval instead of raising ``IllegalArgumentError`` (#44)
- ``IntInterval`` now accepts whole floats and Decimals such as ``3.0`` and ``Decimal('3.00')``; only values with a fractional part are rejected. ``Interval()`` still guesses a float interval for them (#56)
- All empty intervals of the same type, such as ``IntInterval('[5, 5)')`` and ``IntInterval('(2, 3)')``, are now equal and hash equal, and the docs explain that ``&`` of intervals that only touch is empty (#43)
- Fixed equal discrete intervals, such as ``IntInterval([1, 4])`` and ``IntInterval('[1, 5)')``, having different hashes
- ``canonicalize()`` no longer changes the inclusiveness of infinite bounds, which changed whether the interval held infinity. As a result, intervals that differ only in whether they hold infinity are no longer equal: ``IntInterval([1, inf]) != IntInterval.at_least(1)`` (#37)
- ``DateInterval.from_string()`` and ``DateTimeInterval.from_string()`` now parse ISO 8601 bounds, such as ``'[2000-01-01, 2000-02-01)'``; before they always raised ``TypeError`` (#45)
- Made ``value in interval`` about 25 times faster when ``value`` is of the interval's bound type, by comparing it with the bounds instead of building an interval from it (#32)
- ``canonicalize()`` accepts ``lower_inc`` and ``upper_inc`` positionally again, as released SQLAlchemy-Utils passes them, but this is deprecated and warns; pass them as keyword arguments
- Moved packaging metadata from ``setup.py`` to ``pyproject.toml``; the package metadata now gives the license as the SPDX expression ``BSD-3-Clause``
- **Breaking:** intervals are now immutable. Assigning to ``lower``, ``upper``, ``lower_inc``, ``upper_inc``, ``step`` or any other attribute raises ``AttributeError``, and ``copy_args()`` is removed; use the new ``replace()`` method to get a changed copy. Changing an interval that was in a set or a dict key used to silently change its hash
- Require infinity 2.0 or newer. Its fixes make subtraction with unbounded intervals work: ``1 - IntInterval.at_least(1)`` is now ``[, 0]``, where it used to raise ``TypeError``. Arithmetic between an unbounded interval and a non-number, such as a string, now raises ``TypeError``. intervals now uses infinity's own type hints instead of a bundled stub
- Fixed intervals with a step other than the default losing it. ``canonicalize()``, copies and ``==`` dropped it, so ``IntInterval([0, 10], step=2) == IntInterval([0, 11])`` was ``True`` and a stepped interval wasn't even equal to itself. Intervals with different steps are now unequal, hash with their step, and ``+``, ``-``, ``&``, ``|``, ``glb()`` and ``lub()`` keep the step both operands share
- ``in`` now respects the step: ``5 in IntInterval([0, 10], step=2)`` is ``False``, and an interval is in a stepped one only if all its values are steps of it. As a result, a continuous interval such as ``FloatInterval([1.5, 2])`` is no longer in an ``IntInterval``, and a list such as ``[2, 4]`` means every integer from 2 to 4
- **Breaking:** bounds that are not multiples of the step now round inward instead of to the nearest multiple, so an interval holds exactly the steps between the given bounds: ``IntInterval([1, 5], step=3)`` is ``[3, 3]`` (was ``[0, 6]``, which added 0 and 6), and ``IntInterval.open(1, 5, step=2)`` is ``[2, 4]`` (was ``(2, 6)``, which lost 2). A bound that moves becomes closed, and bounds with no step between them give an empty interval. Bounds that are multiples of the step are unchanged
- Fixed ``Interval.from_string()`` always returning a ``CharacterInterval``. It now tries integers, floats, dates and datetimes: ``Interval.from_string('[1, 5)')`` is ``IntInterval('[1, 5)')``
- Fixed the open and closed ends of ``+`` and ``-``. A bound of a sum or difference is now included only if both bounds it comes from are, so ``FloatInterval.from_string('(1, 5)') - 1`` is ``(0.0, 4.0)`` (was ``[0.0, 4.0]``) and ``(1, 3] + [0, 1]`` is ``(1.0, 4.0]`` (was ``[1.0, 4.0]``). Discrete intervals are closed first, so ``[1, 3) + [1, 3)`` holds 2, 3 and 4. Arithmetic with an empty interval gives an empty interval
- ``from_string()`` ignores whitespace around the interval; before, leading whitespace made the lower bound open and trailing whitespace the upper one. Malformed strings, such as ``'1, 5'``, ``'{1, 5}'``, ``'[1, 5'``, ``'[1, 2, 3]'`` and the empty string, now raise ``IntervalError`` instead of giving an interval or a ``ValueError``. Write ``'(,)'`` for an interval without bounds
- ``hyphenized`` raises ``TypeError`` for empty intervals and intervals without a lower bound, which hyphen notation can't express; before, ``IntInterval.at_most(3).hyphenized`` gave ``' - 3'``, which reads back as ``-3``, and empty intervals gave one of their bounds. ``from_string()`` now reads a trailing hyphen after a negative number, such as ``'-3 -'``, which ``IntInterval.at_least(-3).hyphenized`` gives
- ``|`` and ``&`` with an empty interval no longer depend on where its bounds are: the union is the other interval and the intersection is empty. Before, ``IntInterval([1, 2]) | IntInterval.from_string('[5, 5)')`` raised ``IllegalArgumentError`` while ``IntInterval([1, 9]) | IntInterval.from_string('[5, 5)')`` worked
- ``&`` and ``|`` take lists, tuples and single values on either side, like the other operators: ``IntInterval([1, 5]) & [2, 9]`` is ``[2, 5]`` and ``6 | IntInterval([1, 5])`` is ``[1, 6]``. Before, they raised ``AttributeError``. Operands that can't be made an interval raise ``TypeError``
- Operands that can't be made an interval, such as ``None``, a string or a set for an ``IntInterval``, no longer raise ``AttributeError``. ``in`` gives ``False`` (``'a' in IntInterval.all()`` was ``True``), the operators raise ``TypeError``, and ``glb()``, ``lub()``, ``inf()`` and ``sup()`` raise ``TypeError`` with a message naming the operand's type
- Added ``InvalidBoundError``, raised by every interval class for a bound it can't hold, such as ``IntInterval([1, 'x'])``, ``DateInterval([1, 2])`` or ``FloatInterval([date(2000, 1, 1), 2])``. Before, these raised ``ValueError``, ``TypeError``, ``IntervalError`` or ``decimal.InvalidOperation``, depending on the class. **Breaking:** ``InvalidBoundError`` subclasses only ``IntervalError``, so code that caught ``ValueError`` or ``TypeError`` for bad bounds should catch ``IntervalError`` or ``InvalidBoundError`` instead
- ``FloatInterval`` and ``DecimalInterval`` reject NaN bounds with ``InvalidBoundError``; ``FloatInterval([nan, 2])`` was accepted and held nothing
- ``DateInterval`` converts datetime bounds to their dates; it kept them, and they couldn't be compared with dates
- ``IntInterval`` accepts any whole number, such as ``Fraction(3, 1)`` or a NumPy integer
- ``[5, 1] in interval`` raises ``RangeBoundsError`` instead of a ``TypeError`` about ``NotImplemented``, and ``glb()``, ``lub()``, ``inf()`` and ``sup()`` raise it instead of returning ``NotImplemented``
- **Breaking:** ``==`` compares intervals only. A value, list or tuple is never equal to an interval, so ``IntInterval([2, 2]) == 2`` and ``IntInterval([1, 3]) == (0, 4)`` are now ``False``. Before, they were ``True`` but hashed differently, so sets and dicts treated equal objects as different. Use ``2 in interval``, or compare with ``IntInterval(2)``
- **Breaking:** removed ``CharacterInterval``. Strings are ordered alphabetically, so it held every string between its bounds, such as ``'bzzz'`` in ``['a', 'c']``, which was rarely what was wanted. ``Interval()`` and ``Interval.from_string()`` now raise ``IntervalError`` for bounds that aren't numbers, dates or datetimes, such as ``Interval(['a', 'c'])``
- Added iteration and ``len()`` for discrete, bounded intervals: ``list(IntInterval.from_string('(1, 5]'))`` is ``[2, 3, 4, 5]`` and ``len()`` of it is 4. Float steps don't add up errors. Intervals without a step or without a bound raise ``TypeError``
- **Breaking:** ``&`` of intervals with no values in common returns an empty interval instead of raising ``IllegalArgumentError``, whether they touch or lie apart: ``IntInterval([1, 3]) & IntInterval([7, 9])`` is ``IntInterval('[3, 3)')``. ``|`` still raises for intervals that aren't connected, since their union isn't an interval
- Added ``overlaps()``, whether two intervals share a value (unlike ``is_connected()``, intervals that only touch don't overlap), and ``difference()``, the values of an interval not in another, as a tuple of up to two intervals: ``IntInterval([1, 10]).difference([4, 5])`` is ``([1, 4), (5, 10])``
- Removed ``Pygments`` from the ``test`` extra and ``tox.ini``; nothing used it


0.9.1 (2020-12-31)
^^^^^^^^^^^^^^^^^^

- Fixed discrete interval length (#53)


0.9.0 (2020-07-16)
^^^^^^^^^^^^^^^^^^

- Fixed interval coercion (#42)
- Dropped py27 and py34 support


0.8.1 (2017-12-06)
^^^^^^^^^^^^^^^^^^

- Fixed interval coercion (#41)


0.8.0 (2016-07-10)
^^^^^^^^^^^^^^^^^^

- Added is_connected utility method
- Made interval constructor throw IllegalArgument exception for intervals such as (a..a)
- Fixed some edge cases with interval intersections
- Fixed interval union (#33)


0.7.1 (2016-03-05)
^^^^^^^^^^^^^^^^^^

- Added support for step argument in ``from_string`` factory method
- Added better error message when passing string as a first constructor argument


0.7.0 (2016-02-27)
^^^^^^^^^^^^^^^^^^

- Added canonicalize to main module import
- Added factory methods for easier interval initialization ``open``, ``closed``, ``open_closed``, ``closed_open``, ``greater_than``, ``at_least``, ``less_than``, ``at_most`` and ``all``
- Renamed ``open`` and ``closed`` properties to ``is_open`` and ``is_closed``


0.6.0 (2016-01-28)
^^^^^^^^^^^^^^^^^^

- Removed interval constructor string parsing
- Added new class method from_string


0.5.0 (2014-03-25)
^^^^^^^^^^^^^^^^^^

- Drop python 2.6 support


0.4.0 (2014-10-30)
^^^^^^^^^^^^^^^^^^

- Made intervals hashable
- Added CharacterInterval class


0.3.2 (2014-10-21)
^^^^^^^^^^^^^^^^^^

- Fixed interval datetime type guessing
- Fixed code examples in docs
- Fixed IntInterval step rounding
- Added better test suite (now docs are tested also)


0.3.1 (2014-06-24)
^^^^^^^^^^^^^^^^^^

- Fixed setup.py packages


0.3.0 (2014-03-18)
^^^^^^^^^^^^^^^^^^

- Added ``__bool__`` implementation for all interval types
- Added ``__int__`` support for ``IntInterval``


0.2.4 (2014-02-25)
^^^^^^^^^^^^^^^^^^

- Added step argument to ``AbstractInterval`` constructor

0.2.3 (2014-02-25)
^^^^^^^^^^^^^^^^^^

- Improved hyphen range parsing
- Fixed ``glb`` and ``lub`` methods
- Added ``inf`` and ``sup`` methods


0.2.2 (2014-02-20)
^^^^^^^^^^^^^^^^^^

- Fixed comparison to ``None``
- Added ``glb`` and ``lub`` methods


0.2.1 (2014-02-17)
^^^^^^^^^^^^^^^^^^

- Fixed ``__lt__`` and ``__le__`` operators (``total_ordering`` was not working)


0.2.0 (2014-01-10)
^^^^^^^^^^^^^^^^^^

- Added improved arithmetics
- Added ``centre``, ``radius``, ``discrete`` and ``length`` properties
- Added support for custom typed intervals
- Added support for discrete intervals
- Added support for ``__radd__`` and ``__rsub__``
- Added ``degenerate`` property
- Added support for contains
- Added ``Interval`` subclasses (``IntInterval``, ``DateInterval``,
  ``DateTimeInterval``, ``FloatInterval`` and ``DecimalInterval``)
- Updated infinity dependency to 0.1.3


0.1.1 (2014-01-09)
^^^^^^^^^^^^^^^^^^

- Added interval ``length`` property


0.1.0 (2014-01-09)
^^^^^^^^^^^^^^^^^^

- Initial public release
