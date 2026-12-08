"""
Detect (and future) Analyze MRO Inheritance

                                                 DependencyLevel[0]
"""

__all__: list[str] = [
    "mro",
    "namespace",
]

from . import _mro as mro
from . import _namespace as namespace
