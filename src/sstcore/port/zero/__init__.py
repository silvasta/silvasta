"""
Define Sentinel, Types, Predicates, nothing that should Raise

- LockedClsMeta: Factory for Immutable Class Containers
- Types: All frequently used shortcuts (use _T, avoid collections.abc)
- is_: Predicates with ergonomic is_.* access

                                  DependencyLevel.sstcore.port[0:0]
"""

from . import _announce, _nonething, _types
from ._announce import *
from ._nonething import *
from ._types import *

__all__: list[str] = [
    *_announce.__all__,
    *_types.__all__,
    "def_",
    "is_",
    *_nonething.__all__,
]

from . import _announce as def_
from . import _typecheck as is_
from ._types import Types as _T  # noqa:N814 - avoid this with import _T


def zerolink[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""
        return cls

    return wrapper
