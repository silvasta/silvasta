"""
Define basic Types, Sentinel and Predicates

                                  DependencyLevel.sstcore.port[0:0]
"""

__all__: list[str] = [
    "LockedClsMeta",
    "Types",
]


from ._types import LockedClsMeta, Types

_T = Types


def zerolink[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""
        return cls

    return wrapper


def linkzero[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""
        return cls

    return wrapper
