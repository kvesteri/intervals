"""Packaging for intervals."""
import re
from pathlib import Path

from setuptools import setup

HERE = Path(__file__).resolve().parent

LONG_DESCRIPTION = """
intervals
---------

Python tools for handling intervals (ranges of comparable objects).
"""


def get_version() -> str:
    """Read ``__version__`` from the package without importing it."""
    init = HERE / 'intervals' / '__init__.py'
    contents = init.read_text(encoding='utf-8')
    pattern = r"^__version__ = '(.*?)'$"
    return re.search(pattern, contents, re.MULTILINE).group(1)


extras_require = {
    'test': [
        'pytest>=2.2.3',
        'Pygments>=1.2',
        'ruff==0.17.7',
        'mypy>=0.790; platform_python_implementation == "CPython"',
    ],
}


setup(
    name='intervals',
    version=get_version(),
    url='https://github.com/kvesteri/intervals',
    license='BSD',
    author='Konsta Vesterinen',
    author_email='konsta@fastmonkeys.com',
    description=(
        'Python tools for handling intervals (ranges of comparable objects).'
    ),
    long_description=LONG_DESCRIPTION,
    packages=['intervals'],
    package_data={'intervals': ['py.typed']},
    zip_safe=False,
    include_package_data=True,
    platforms='any',
    python_requires='>=3.10',
    dependency_links=[],
    install_requires=[
        'infinity>=0.1.3',
    ],
    extras_require=extras_require,
    classifiers=[
        'Environment :: Web Environment',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: BSD License',
        'Operating System :: OS Independent',
        'Programming Language :: Python',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
        'Programming Language :: Python :: 3.15',
        'Programming Language :: Python :: Implementation :: CPython',
        'Programming Language :: Python :: Implementation :: PyPy',
        'Topic :: Internet :: WWW/HTTP :: Dynamic Content',
        'Topic :: Software Development :: Libraries :: Python Modules',
        'Typing :: Typed',
    ],
)
