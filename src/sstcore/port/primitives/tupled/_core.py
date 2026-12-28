"""
Core Identity, Type Guards, Protocols, and Centralized Tuple Errors

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0]
"""

__all__: list[str] = [
    "Tupled",
    "default_keyformat",
    "KeyFormatting",
    "resolve_keyformat",
    # guards & field iteration
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_tuplebase_cls",
    "is_plain_seq",
    "is_string_map",
    "iter_tuplefields",
    # concrete container mergers
    "merge_into_sequence",
    "merge_into_mapping",
    "Variadics",
]

import collections.abc as _cabc
import typing as _typing
from types import NotImplementedType
from typing import Any, NamedTuple, Protocol, Self, overload

from ..._types import _T, _LockedClsMeta
from ..format import is_notext_seq


class TupleTypes(metaclass=_LockedClsMeta):
    # NEXT: where to collect the types?
    # NEXT: everywhere distributed...
    """Define the Inputs, Params and Types for the Tupled Setup"""


type Variadics = tuple[_T.Tuple, _T.StrMap]


class Tupled:
    """Root marker and factory contract for TupleBase classes."""

    @classmethod
    def is_member(cls, target: object, /) -> _typing.TypeIs[Self]:
        """Narrow target to an instance of this Tupled class"""
        return isinstance(target, cls)

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        raise NotImplementedError(cls, args, kwargs)

    def evolve(self, *args: Any, **changes: Any) -> Self:
        raise NotImplementedError(type(self), args, changes)


def default_keyformat(target: object, /) -> str:
    """Default picklable key formatter delegating to format protocol"""
    return target if isinstance(target, str) else f"{target}"


class KeyFormatting(Protocol):
    def __call__(self, target: object, /) -> str:
        """Callable protocol rendering arbitrary objects into string keys"""


def resolve_keyformat(target: object, /) -> KeyFormatting:
    """Extract callable key formatter from UnitField"""
    raw: Any = getattr(target, "keyformat", default_keyformat)
    if callable(default := getattr(raw, "_default", None)):
        return default
    return raw if callable(raw) else default_keyformat


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_namedtuple(target: object, /) -> _typing.TypeIs[NamedTuple]:
    """Is the target an instance of a NamedTuple class?"""
    return is_namedtuple_cls(type(target))


def is_namedtuple_cls(target: object, /) -> _typing.TypeIs[type[NamedTuple]]:
    cls: object = _typing.get_origin(target) or target
    return (
        isinstance(cls, type)
        and issubclass(cls, tuple)
        and isinstance(fields := getattr(cls, "_fields", None), tuple)
        and all(isinstance(f, str) for f in fields)
        and callable(getattr(cls, "_asdict", None))
    )


def is_tuplebase_cls(target: object, /) -> _typing.TypeIs[type[Tupled]]:
    cls: object = _typing.get_origin(target) or target
    return isinstance(cls, type) and issubclass(cls, Tupled)


def is_plain_seq(target: object, /) -> _typing.TypeIs[_T.Seq]:
    """True for non-text Sequences that are NOT structured Tupled records"""
    return is_notext_seq(target) and not isinstance(target, Tupled)


def _forward(**data) -> _T.StrMap:
    # AI_QUESTION: probably not the most efficient solution, but it works, right?
    return data


def is_string_map(target: object) -> _typing.TypeIs[_T.StrMap]:
    """It the Target a Mapping that keeps all Keys at String Conversion?"""
    return (
        False
        if not isinstance(target, _cabc.Mapping)
        else len(target) == len(_forward(**target))
    )


def iter_tuplefields(target: NamedTuple, /) -> _T.YieldVar:
    """Bypass custom __iter__ overrides to yield (field_name, value) pairs"""
    return zip(target._fields, tuple.__iter__(target), strict=True)


#  LINE: -- Concrete Container Mergers -- -- - -- -- - -- -- - -- -- - -- --


@overload
def merge_into_sequence[T](
    target: tuple[T, ...], extra: _T.Seq, /
) -> tuple[T | Any, ...]: ...
@overload
def merge_into_sequence[T](
    target: list[T], extra: _T.Seq, /
) -> list[T | Any]: ...
@overload
def merge_into_sequence[Seq: _T.Seq](
    target: Seq, extra: _T.Seq, /
) -> Seq | NotImplementedType: ...
def merge_into_sequence(target: _T.Seq, extra: _T.Seq, /) -> Any:
    """Concatenate `[target + extra]` preserving the concrete sequence type of `target`."""
    if (cls := type(target)) is tuple:
        return (*target, *extra)
    if cls is list:
        return [*target, *extra]
    if issubclass(cls, (str, bytes, bytearray)):
        return NotImplemented

    if (lhs_add := getattr(cls, "__add__", None)) is not None:
        try:
            payload = cls(extra)  # ty:ignore
        except TypeError:
            payload = extra
        result = lhs_add(target, payload)
        if result is not NotImplemented and type(result) is cls:
            return result

    try:
        return cls((*target, *extra))  # ty:ignore
    except TypeError:
        return NotImplemented


@overload
def merge_into_mapping[K, V](
    target: dict[K, V], extra: _T.Map, /
) -> dict[K | Any, V | Any]: ...
@overload
def merge_into_mapping[M: _T.Map](
    target: M, extra: _T.Map, /
) -> M | NotImplementedType: ...
def merge_into_mapping(target: _T.Map, extra: _T.Map, /) -> Any:
    """Merge `{target | extra}` preserving the concrete mapping type of `target`."""
    if (cls := type(target)) is dict:
        return {**target, **extra}

    _payload = extra if type(extra) is dict else dict(extra)
    if (lhs_or := getattr(cls, "__or__", None)) is not None:
        result = lhs_or(target, _payload)
        if result is not NotImplemented and type(result) is cls:
            return result
    try:
        return cls({**target, **extra})  # ty:ignore
    except TypeError:
        return NotImplemented
