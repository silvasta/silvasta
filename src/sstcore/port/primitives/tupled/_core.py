"""
Core Identity, Type Guards, Protocols, and Centralized Tuple Errors

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0]
"""

__all__: list[str] = [
    "Tupled",
    "Variadics",
    "KeyFormatting",
    "resolve_keyformat",
    "default_keyformat",
    # guards & field iteration
    "iter_tuplefields",
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_tuplebase_cls",
    "is_plain_seq",
    "is_string_map",
    # concrete container mergers
    "merge_into_sequence",
    "merge_into_mapping",
    "MergeTypeError",
]

import collections.abc as _cabc
import typing as _typing
from typing import Any, NamedTuple, Protocol, Self, TypeIs, overload

from ..._types import _T
from ...raising import SstPortError
from .._frozen import frozendict
from ..format import is_notext_seq

type Variadics = tuple[_T.Tuple, _T.StrMap]


class Tupled:
    """Root marker and factory contract for TupleBase classes."""

    @classmethod
    def is_member(cls, target: object, /) -> _typing.TypeIs[Self]:
        """Narrow target to an instance of this Tupled class"""
        return isinstance(target, cls)

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        """Build new Tuple from scratch"""
        raise NotImplementedError(cls, args, kwargs)

    def evolve(self, *args: Any, **changes: Any) -> Self:
        """Rebuild Tuple with subset of existing attributes"""
        raise NotImplementedError(type(self), args, changes)


def default_keyformat(target: object, /) -> str:
    """Provide picklable key formatter placeholder"""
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


def iter_tuplefields(target: NamedTuple, /) -> _T.YieldVar:
    """Bypass Tupled.__iter__ overrides and yield (field, value) pairs"""
    return zip(target._fields, tuple.__iter__(target), strict=True)


def is_namedtuple(target: object, /) -> _typing.TypeIs[NamedTuple]:
    """Is the target an instance of a NamedTuple class?"""
    return is_namedtuple_cls(type(target))


def is_namedtuple_cls(target: object, /) -> _typing.TypeIs[type[NamedTuple]]:
    """Is the target an instance of the NamedTuple meta?"""
    cls: object = _typing.get_origin(target) or target
    return (
        isinstance(cls, type)
        and issubclass(cls, tuple)
        and isinstance(fields := getattr(cls, "_fields", None), tuple)
        and all(isinstance(f, str) for f in fields)
        and callable(getattr(cls, "_asdict", None))
    )


def is_tuplebase_cls(target: object, /) -> _typing.TypeIs[type[Tupled]]:
    """Is the target a TupleBase subclass?"""
    cls: object = _typing.get_origin(target) or target
    return isinstance(cls, type) and issubclass(cls, Tupled)


def is_plain_seq(target: object, /) -> _typing.TypeGuard[_T.Seq]:
    """Is the target a non-text Sequences and not a structured Tupled record?"""
    return is_notext_seq(target) and not isinstance(target, Tupled)


def is_string_map(target: object, /) -> _typing.TypeIs[_T.StrMap]:
    """Is the Target a Mapping with string only Keys?"""
    return isinstance(target, _cabc.Mapping) and all(
        isinstance(k, str) for k in target
    )


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


type _TextOrMap = str | bytes | bytearray | memoryview | _cabc.Mapping


def _is_text(target: object, /) -> TypeIs[_TextOrMap]:
    """Is the Target like a char Iterable?"""
    return isinstance(target, _TextOrMap.__value__)


def _is_tupled(target: object, /) -> TypeIs[Tupled]:
    return isinstance(target, Tupled)


def _is_seq(target: object, /) -> TypeIs[_T.Seq]:
    """Is the Target a Sequence?"""
    return isinstance(target, _cabc.Sequence)


def _is_map(target: object, /) -> TypeIs[_T.Map]:
    """Is the Target a Mapping?"""
    return isinstance(target, _cabc.Sequence)


class MergeTypeError(SstPortError, TypeError):
    """
    Raise on Failed Operations outside of Operators

    - disjointed from _error as it might move with merge_* below
    """


@overload
def merge_into_sequence[T, U](
    left: tuple[T, ...], right: _T.Seq[U], /
) -> tuple[T | U, ...]:
    """Simply Merge the right Sequence into the left Tuple"""


@overload
def merge_into_sequence[T, U](
    left: list[T], right: _T.Seq[U], /
) -> list[T | U]:
    """Simply Merge the right Sequence into the left List"""


@overload
def merge_into_sequence[S: _T.Seq](left: S, right: _T.Seq, /) -> S:
    """Try to Rebuild the left Sequence Type"""


def merge_into_sequence(left: object, right: object, /) -> Any:
    """Concatenate [left + right] non-Tupled Sequence to type(left)"""

    if not _is_seq(left) or _is_text(left) or _is_tupled(left):
        raise MergeTypeError(f"{left=} failed the entry conditions")

    if not _is_seq(right) or _is_text(right):
        raise MergeTypeError(f"{right=} failed the entry conditions")

    if (cls := type(left)) is tuple:
        return (*left, *right)
    if cls is list:
        return [*left, *right]

    if (lhs_add := getattr(cls, "__add__", None)) is not None:
        payload: _T.Seq = _try_sequence_payload(cls, right)
        if _is_valid(result := lhs_add(left, payload), cls):
            # LATER: consider guarding lhs_add
            return result

    return _last_try_feed_or_raise(cls, (*left, *right))


def _try_sequence_payload[S: Any, R](cls: type[S], right: R) -> S | R:
    try:
        return cls(right)
    except TypeError:
        return right


def _is_valid[V](result: object, cls: type[V], /) -> TypeIs[V]:
    return result is not NotImplemented and type(result) is cls


def _last_try_feed_or_raise[V: Any](cls: type[V], feed, /) -> V:
    try:
        return cls(feed)
    except TypeError as error:
        raise MergeTypeError(f"{cls} failed to load {feed}") from error


@overload
def merge_into_mapping[K1, V1, K2, V2](
    left: dict[K1, V1], right: _cabc.Mapping[K2, V2], /
) -> dict[K1 | K2, V1 | V2]:
    """Simply Merge the right Mapping into the left Dict"""


@overload
def merge_into_mapping[K1, V1, K2, V2](
    left: frozendict[K1, V1], right: _cabc.Mapping[K2, V2], /
) -> frozendict[K1 | K2, V1 | V2]:
    """Simply Merge the right Mapping into the left FrozenDict"""


@overload
def merge_into_mapping[M: _T.Map](left: M, right: _T.Map, /) -> M:
    """Try to Rebuild the left Mapping Type"""


def merge_into_mapping(left: object, right: object, /) -> Any:
    """Merge {left | right} and preserve the left mapping type"""

    if not _is_map(left) or not _is_map(right):
        raise MergeTypeError(f"{left=} or {right=} failed the entry conditions")

    if (cls := type(left)) is dict:
        return {**left, **right}

    if (lhs_or := getattr(cls, "__or__", None)) is not None:
        if _is_valid(result := lhs_or(left, dict(right)), cls):
            # LATER: consider guarding lhs_or
            return result

    return _last_try_feed_or_raise(cls, {**left, **right})
