"""
Core Identity, Type Guards, Protocols, and Centralized Tuple Errors

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0]
"""

__all__: list[str] = [
    "TupleError",
    "TupleTypeError",
    "TupleCreateError",
    "TupleValueError",
    "TupleViewError",
    "TupleKeyError",
    "TupleIndexError",
    "JsonTypeError",
    #
    "Tupled",
    "iter_tuplefields",
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_string_map",
    "is_plain_seq",
    "is_tupled_cls",
]

import collections.abc as _cabc
import typing as _typing
from enum import StrEnum
from typing import Any, NamedTuple, Self

from ..._types import _T
from ...raising import SstPortError
from ..format import _fmt, is_notext_seq

type Variadics = tuple[_T.Tuple, _T.StrMap]


class Tupled:
    """Root marker and factory contract for TupleBase classes."""

    # if TYPE_CHECKING:
    #
    #     @classmethod
    #     def create(cls, *args: Any, **kwargs: Any) -> Self:
    #         """Build new Tuple from scratch"""
    #         raise NotImplementedError(cls, args, kwargs)
    #
    #     def evolve(self, *args: Any, **changes: Any) -> Self:
    #         """Rebuild Tuple with subset of existing attributes"""
    #         raise NotImplementedError(type(self), args, changes)


def is_tupled_cls(target: object, /) -> _typing.TypeIs[type[Tupled]]:
    """Is the target a TupleBase subclass?"""
    cls: object = _typing.get_origin(target) or target
    return isinstance(cls, type) and issubclass(cls, Tupled)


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


def is_plain_seq(target: object, /) -> _typing.TypeGuard[_T.Seq]:
    """Is the target a non-text Sequences and not a structured Tupled record?"""
    # FIX: check again this combinations...
    return is_notext_seq(target) and not isinstance(target, Tupled)


def is_string_map(target: object, /) -> _typing.TypeIs[_T.StrMap]:
    """Is the Target a Mapping with string only Keys?"""
    return isinstance(target, _cabc.Mapping) and all(
        isinstance(k, str) for k in target
    )


#  LINE: -- Errors -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class TupleError(SstPortError):
    """Base exception for all structured tuple operations."""


class TupleTypeError(TupleError, TypeError):
    """Type mismatch in structured tuple construction, mixing, or coercion."""

    @classmethod
    def unmixed(cls, target: object, /) -> Self:
        _name = _fmt.objname(target)
        return cls(f"Mix {_name}(TupleBase) into a NamedTuple first!")

    @classmethod
    def expect(cls, owner: type, fail: object, /, what: str) -> Self:
        _name, _bad = _fmt.clsname(owner), _fmt.objname(fail)
        return cls(f"{_name}() expects {what}, got {_bad}")

    @classmethod
    def conflict(cls, owner: type, why: str, /) -> Self:
        return cls(f"{_fmt.clsname(owner)}() {why}")

    @classmethod
    def pair(cls, target: object, key: object, /) -> Self:
        _name, _bad = _fmt.objname(key), _fmt.objname(target)
        return cls(f"{target}: unsupported key {_bad}[{key!r}]")


class TupleValueError(TupleError, ValueError):
    """Invalid value in tuple domain operations."""

    @classmethod
    def duplicated(cls, origin: object, /) -> Self:  # LATER: generalize
        return cls(f"Duplicate ExplainedTuple origin: {origin!r}")


class TupleKeyError(TupleError, KeyError):
    """Missing key or unresolvable member lookup on a structured tuple."""

    @classmethod
    def missing(cls, key: object, /) -> Self:
        label: str = key if isinstance(key, str) and key else f"{key!r}"
        return cls(label, key)

    @classmethod
    def pair(cls, target: Any, key: str, /) -> Self:
        # NEXT: target.name?
        return cls(f"{target} got {key=} but needs name={target.name!r}")


class TupleIndexError(TupleError, IndexError):
    """Out-of-bounds positional index on a structured tuple."""

    @classmethod
    def pair(cls, target: object, index: int, /) -> Self:
        return cls(f"{target} got {index=} but needs [0, 1]")


class TupleCreateError(TupleTypeError):
    """Failure during smart TupleBase.create() or .evolve() resolution."""

    target_cls: type
    missing: tuple[str, ...]
    pending: dict[str, Any]

    @classmethod
    def failed(
        cls,
        target: type,
        /,
        *,
        op: str = "create",
        missing: _T.Seq[str] = (),
        pending: _T.StrMap | None = None,
        reason: str = "",
    ) -> Self:
        parts: list[str] = [reason] if reason else []
        if miss := tuple(missing):
            parts.append(f"missing={list(miss)}")
        if pend := dict(pending) if pending else {}:
            parts.append(f"unexpected={pend}")
        detail: str = ", ".join(parts) or "invalid arguments"
        error: Self = cls(f"{target.__name__}.{op}() failed: {detail}")
        # LATER: why not just another __init__?
        error.target_cls, error.missing, error.pending = target, miss, pend
        return error

    @classmethod
    def fields(cls, target: type, field: str, /, *, op: str = "create") -> Self:
        reason = f"Multiple values for field {field!r}"
        return cls.failed(target, op=op, reason=reason)

    @classmethod
    def argfail(
        cls, target: type, expected: int, got: int, /, *, op: str = "create"
    ) -> Self:
        reason = f"takes at most {expected} positional arguments, got {got}"
        return cls.failed(target, op=op, reason=reason)

    @classmethod
    def unresolved(
        cls,
        target: type,
        /,
        *,
        op: str = "create",
        missing: _T.Seq[str] = (),
        pending: _T.StrMap | None = None,
    ) -> Self:
        return cls.failed(target, op=op, missing=missing, pending=pending)


class TupleViewError(TupleValueError):
    """Invalid CaptureView mode requested during attribute capture."""

    @classmethod
    def invalid_view(cls, view: object, view_cls: type[StrEnum], /) -> Self:
        valid: str = ", ".join(view_cls)
        return cls(f"Invalid capture view {view!r}; expected one of: {valid}")


class JsonTypeError(TupleTypeError):
    """Structural type mismatch during Tupled JSON (de)serialization."""

    @classmethod
    def expected(
        cls, owner: type, fail: object, /, what: str = "Object"
    ) -> Self:
        _name, _bad = _fmt.clsname(owner), _fmt.objname(fail)
        return cls(f"{_name} expected JSON {what}, got {_bad}")
