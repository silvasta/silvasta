"""
Core Identity, Type Guards, Protocols, and Centralized Tuple Errors

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0]
"""

__all__: list[str] = [
    # protocols & anchors
    "Tupled",
    "KeyFormatting",
    # guards & field iteration
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_tuplebase_cls",
    "iter_tuplefields",
    # errors
    "TupleError",
    "TupleTypeError",
    "TupleCreateError",
    "TupleValueError",
    "TupleViewError",
    "TupleKeyError",
    "TupleIndexError",
    "JsonTypeError",
]

import typing as _typing
from typing import Any, NamedTuple, Protocol, Self

from ..._types import _T
from ...raising import SstPortError


class Tupled:
    """Root marker and factory contract for TupleBase classes."""

    @classmethod
    def is_member(cls, target: object, /) -> _typing.TypeIs[Self]:
        """Narrow target to an instance of this Tupled class"""
        return isinstance(target, cls)

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        raise NotImplementedError(args, kwargs)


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


def iter_tuplefields(target: NamedTuple, /) -> _T.Yield[tuple[str, Any]]:
    """Bypass custom __iter__ overrides to yield (field_name, value) pairs"""
    return zip(target._fields, tuple.__iter__(target), strict=True)


class KeyFormatting(Protocol):
    """Callable protocol rendering arbitrary objects into string keys."""

    def __call__(self, target: object, /) -> str: ...


#  LINE: -- Errors -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class TupleError(SstPortError):
    """Base exception for all structured tuple operations."""


class TupleTypeError(TupleError, TypeError):
    """Type mismatch in structured tuple construction, mixing, or coercion."""


class TupleCreateError(TupleTypeError):
    """Failure during smart TupleBase.create() or .evolve() resolution."""

    def __init__(
        self,
        cls: type,
        /,
        *,
        missing: _T.Seq[str] = (),
        pending: _T.StrMap | None = None,
        reason: str = "",
    ) -> None:
        self.target_cls = cls
        self.missing: _T.StrTuple = tuple(missing)
        self.pending: _T.StrDict = dict(pending) if pending else {}
        parts: list[str] = []
        if reason:
            parts.append(reason)
        if self.missing:
            parts.append(f"missing={list(self.missing)}")
        if self.pending:
            parts.append(f"unexpected={self.pending}")
        detail: str = ", ".join(parts) or "invalid arguments"
        super().__init__(f"{cls.__name__}.create() failed: {detail}")


class TupleValueError(TupleError, ValueError):
    """Invalid value in tuple domain operations."""


class TupleViewError(TupleValueError):
    """Invalid MapView mode requested during attribute capture."""

    def __init__(self, view: object, /, *, valid: str):
        super().__init__(
            f"Invalid capture view {view!r}; expected one of: {valid}"
        )


class TupleKeyError(TupleError, KeyError):
    """Missing key or unresolvable member lookup on a structured tuple."""

    def __str__(self) -> str:
        return Exception.__str__(self)


class TupleIndexError(TupleError, IndexError):
    """Out-of-bounds positional index on a structured tuple."""


class JsonTypeError(TupleTypeError):
    """Structural type mismatch during Tupled JSON (de)serialization."""

    def __init__(
        self, cls: type, fail: Any, /, expected: str = "Object"
    ) -> None:
        tup: str = cls.__name__
        other: str = type(fail).__name__
        super().__init__(f"{tup} expected JSON {expected}, got {other}")
