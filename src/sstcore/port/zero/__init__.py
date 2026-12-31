"""
Define Sentinel, Types, Predicates, nothing that should Raise

- LockedClsMeta: Factory for Immutable Class Containers
- Types: All frequently used shortcuts (use _T, avoid collections.abc)
- is_: Predicates with ergonomic is_.* access

                                  DependencyLevel.sstcore.port[0:0]
"""

from . import _empty
from ._empty import *

__all__: list[str] = [
    "Types",
    "is_",
    *_empty.__all__,
    "LockedClsMeta",
]


from . import _predicate as is_
from ._types import LockedClsMeta, Types

_T = Types


# AI: link is the shortcut of portlink and LinkXxx already used frequently as prefix
def linkzero[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""
        return cls

    return wrapper
