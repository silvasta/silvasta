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
]

from enum import StrEnum
from typing import Any, Self

from ..._types import _T
from ...raising import SstPortError
from ..format import _fmt


class TupleError(SstPortError):
    """Base exception for all structured tuple operations."""


class TupleTypeError(TupleError, TypeError):
    """Type mismatch in structured tuple construction, mixing, or coercion."""

    @classmethod
    def unmixed_base(cls, target: object, /) -> Self:
        name: str = _fmt.objname(target)
        return cls(f"Mix {name}(TupleBase) into a NamedTuple first!")

    @classmethod
    def expect_notext_seq(cls, target_cls: type, fail: object, /) -> Self:
        name: str = _fmt.clsname(target_cls)
        bad: str = _fmt.objname(fail)
        return cls(f"{name}() expects a non-text sequence, not {bad}")

    @classmethod
    def expect_iterable(cls, target_cls: type, fail: object, /) -> Self:
        name: str = _fmt.clsname(target_cls)
        bad: str = _fmt.objname(fail)
        return cls(f"{name}() expects an iterable, got {bad}")

    @classmethod
    def expect_mapping(cls, target_cls: type, fail: object, /) -> Self:
        name: str = _fmt.clsname(target_cls)
        bad: str = _fmt.objname(fail)
        return cls(f"{name}() expects a mapping, got {bad}")

    @classmethod
    def ambiguous_kwargs(cls, target_cls: type, /) -> Self:  # FIX: pairs?
        name: str = _fmt.clsname(target_cls)
        return cls(f"{name}() takes a mapping or keyword arguments, not both")

    @classmethod
    def extra_kwargs(cls, target_cls: type, /) -> Self:
        name: str = _fmt.clsname(target_cls)
        return cls(f"{name}() cannot combine {name} with extra kwargs")

    @classmethod
    def pair_subscript(cls, target: object, key: object, /) -> Self:
        return cls(f"{target}: unsupported key {_fmt.objname(key)}[{key!r}]")


class TupleValueError(TupleError, ValueError):
    """Invalid value in tuple domain operations."""

    @classmethod
    def duplicate_origin(cls, origin: object, /) -> Self:
        return cls(f"Duplicate ExplainedTuple origin: {origin!r}")


class TupleKeyError(TupleError, KeyError):
    """Missing key or unresolvable member lookup on a structured tuple."""

    @classmethod
    def missing_key(cls, key: object, /) -> Self:
        label: str = key if isinstance(key, str) and key else f"{key!r}"
        return cls(label, key)

    @classmethod
    def pair_key(cls, target: Any, key: str, /) -> Self:
        return cls(f"{target} got {key=} but needs name={target.name!r}")


class TupleIndexError(TupleError, IndexError):
    """Out-of-bounds positional index on a structured tuple."""

    @classmethod
    def pair_index(cls, target: object, index: int, /) -> Self:
        return cls(f"{target} got {index=} but needs [0, 1]")


class TupleCreateError(TupleTypeError):
    """Failure during smart TupleBase.create() or .evolve() resolution."""

    def __init__(
        self,
        cls: type,
        /,
        *,
        op: str = "create",
        missing: _T.Seq[str] = (),
        pending: _T.StrMap | None = None,
        reason: str = "",
    ) -> None:
        self.target_cls: type = cls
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
        super().__init__(f"{cls.__name__}.{op}() failed: {detail}")

    @classmethod
    def fields(
        cls, target_cls: type, field: str, /, *, op: str = "create"
    ) -> Self:
        return cls(
            target_cls, op=op, reason=f"Multiple values for field {field!r}"
        )

    @classmethod
    def argfail(
        cls, target_cls: type, expected: int, got: int, /, *, op: str = "create"
    ) -> Self:
        reason = f"takes at most {expected} positional arguments, got {got}"
        return cls(target_cls, op=op, reason=reason)

    @classmethod
    def unresolved(
        cls,
        target_cls: type,
        /,
        *,
        op: str = "create",
        missing: _T.Seq[str] = (),
        pending: _T.StrMap | None = None,
    ) -> Self:
        return cls(target_cls, op=op, missing=missing, pending=pending)


class TupleViewError(TupleValueError):
    """Invalid CaptureView mode requested during attribute capture."""

    def __init__(self, view: object, /, *, valid: str) -> None:
        super().__init__(
            f"Invalid capture view {view!r}; expected one of: {valid}"
        )

    @classmethod
    def invalid_view(cls, view: object, view_cls: type[StrEnum], /) -> Self:
        return cls(view, valid=", ".join(view_cls))


class JsonTypeError(TupleTypeError):
    """Structural type mismatch during Tupled JSON (de)serialization."""

    def __init__(
        self, cls: type, fail: object, /, expected: str = "Object"
    ) -> None:
        name: str = _fmt.clsname(cls)
        bad: str = _fmt.objname(fail)
        super().__init__(f"{name} expected JSON {expected}, got {bad}")
