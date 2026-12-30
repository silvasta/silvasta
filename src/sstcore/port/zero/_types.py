"""
Group TypeDefs as Classes and Merge them to Modules

- bundle loose type definitions for the different port modules
- belongs to their corresponding port module, import from there, not from here!

                           DependencyLevel.sstcore.port.zero[0.0:0]
"""  # TODO:

__all__: list[str] = [
    "Types",
    "LockedClsMeta",
]

import collections.abc as _cabc
from typing import Any, Never


class LockedClsMeta(type):
    """
    Disable Mutation and Instantiation for NameSpace Only Classes

    Currently Exposed at:
        from sstcore.primitives import LockedClsMeta
    """

    _name: str = "Locked"

    def _show(cls, name: str = "") -> str:
        return f"{cls._name}[{cls.__name__}{f'.{name}' if name else ''}]"

    def __call__(cls, *_, **__) -> Never:
        raise TypeError(f"{cls._show()} is Not available as Instance!")

    def __setattr__(cls, name: str, _value: Any) -> Never:
        raise AttributeError(f"{cls._show(name)} is read-only")

    def __delattr__(cls, name: str) -> Never:
        raise AttributeError(f"{cls._show(name)} cannot be deleted")


class Types(metaclass=LockedClsMeta):
    """Collect Types.. for Types: Meta, Mixin, Composite Stuff"""

    # sequence
    type Tuple[T = Any] = tuple[T, ...]
    type StrTuple = Tuple[str]
    type Seq[T = Any] = _cabc.Sequence[T]
    type StrSeq = Seq[str]
    # mapping
    type StrDict[V = Any] = dict[str, V]
    type Map[K = Any, V = Any] = _cabc.Mapping[K, V]
    type StrMap[V = Any] = Map[str, V]
    type MutMap[K = Any, V = Any] = _cabc.MutableMapping[K, V]
    type MutStrMap[V = Any] = MutMap[str, V]
    # collect
    type Set[T] = set[T] | frozenset[T]
    type StrSet = Set[str]
    type Hash = _cabc.Hashable

    # iteration
    type Iter[T = Any] = _cabc.Iterable[T]
    type StrIter = Iter[str]
    type Yield[T = Any] = _cabc.Iterator[T]
    type YieldVar[V] = _cabc.Iterator[tuple[str, V]]

    # callable
    type Call[**Param, Result = Any] = _cabc.Callable[Param, Result]
    type Void[**Param] = Call[Param, None]
    type Bool[**Param] = Call[Param, bool]
    ## test how well this works
    type StrTo[**Param] = Call[Param, str]
    type ToStr[Result = Any] = Call[[str], Result]
    ## test how well this works
    type Boot[Result = Any] = Call[[], Result]
    type Load[Result = Any] = Call[..., Result]

    # mixing, composition, meta
    type Proto = type
    type Mixin = type
    type Bases[Unit = Any] = Tuple[type[Unit]]
    type NameSpace = dict[str, Any]

    # NEXT:
    # type Errors[E: BaseException = Exception] = Tuple[type[E]]  # CHECK: ._error

    # experimental
    type _Intersect[T, S] = type[T & S]  # ty:ignore
    type _NoIntersect[T, S] = type[T]
