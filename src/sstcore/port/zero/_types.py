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
import typing as _typing
from typing import Any, ParamSpec, TypeVar, TypeVarTuple


class LockedClsMeta(type):
    """
    Disable Mutation and Instantiation for NameSpace Only Classes

    Currently Exposed at:
        from sstcore.primitives import LockedClsMeta
    """

    _name: str = "Locked"

    def _show(cls, name: str = "") -> str:
        return f"{cls._name}[{cls.__name__}{f'.{name}' if name else ''}]"

    def __call__(cls, *_, **__) -> _typing.Never:
        raise TypeError(f"{cls._show()} is Not available as Instance!")

    def __setattr__(cls, name: str, _value: Any) -> _typing.Never:
        raise AttributeError(f"{cls._show(name)} is read-only")

    def __delattr__(cls, name: str) -> _typing.Never:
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
    ## fixed output
    type Void[**Param] = Call[Param, None]  # nothing returned
    type Bool[**Param] = Call[Param, bool]  # predicate
    type StrTo[Result = Any] = Call[[str], Result]  # str -> T: parse/decode
    ## fixed input
    type ToStr[**Param] = Call[Param, str]  # T -> str: formatter
    type Boot[Result = Any] = Call[[], Result]  # produce without input
    type Load[Result = Any] = Call[..., Result]  # produce with input

    # mixing, composition, meta
    type Proto = type
    type Mixin = type
    type Bases[Unit = Any] = Tuple[type[Unit]]
    type NameSpace = dict[str, Any]

    # generic
    type TypeParam = TypeVar | ParamSpec | TypeVarTuple

    # experimental
    type _Intersect[T, S] = type[T & S]  # ty:ignore
    type _NoIntersect[T, S] = type[T]
