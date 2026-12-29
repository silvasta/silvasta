"""
Centralized Tuple Assembly Station: Mixins, Pure Data Schemas, and Shared Bases

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:4]
"""

from . import _data, _mixins
from ._data import *  # noqa: F403

# LATER: resolve this somehow!
# either build another subpackage with __init__ or import single
from ._mixins import *  # noqa: F403

__all__: list[str] = [
    *_mixins.__all__,
    *_data.__all__,
    "NamedValue",
    "SingleTuple",
    "HeavyTupleMix",
    "VariadicsBase",
    # "RaiserParamBase",CHECK:
    "SigVarBase",
    "TypedVarBase",
]


import builtins as _b
import collections.abc as _cabc
import inspect as _inspect
from collections.abc import KeysView
from inspect import _ParameterKind
from typing import Any, Self, reveal_type

from ..._types import _T
from ...empty import VOID
from .._field import UnitField
from .._hashed import HashedTuple
from ..format import format_named_value
from ._base import TupleBase
from ._data import RaiserParamsData, SingleTupleData, VariadicsData
from ._mixins import AnnotatedVarMixin, CaptureMixin, FeedMixin, KeyFormatMixin


class HeavyTupleMix(FeedMixin, CaptureMixin, KeyFormatMixin, TupleBase):
    """Pre-assemble some of the currently most powerful mixins"""


class NamedValue[T: Any = Any](
    _data.NamedValueData[T],
    KeyFormatMixin,  # TEST: here probably yes
    TupleBase,
):
    """Shared base for (name, value) pairs"""

    def __bool__(self) -> bool:
        return bool(self.value)

    def __format__(self, spec: str) -> str:
        return format_named_value(self, spec)

    def keys(self) -> KeysView[str]:
        return KeysView({self.name: None})

    def hashed(self, strict: bool = True) -> HashedTuple:
        """Recursively freeze and hash (strict=False falls back to str(obj))."""
        return HashedTuple(self.name, self.value, strict=strict)


class SingleTuple[T: Any = Any](_data.SingleTupleData[T], TupleBase):
    """Shared base forwarding collection protocols to a single inner `data` slot."""

    def __iter__(self) -> _cabc.Iterator[Any]:
        yield from self.data

    def __len__(self) -> int:  # ty:ignore
        return len(self.data)

    def __bool__(self) -> bool:
        return bool(self.data)

    def __contains__(self, item: object) -> bool:
        return item in self.data

    @property
    def tuple(self) -> _b.tuple[Any, ...]:
        return _b.tuple(self)

    @property
    def list(self) -> _b.list[Any]:
        return _b.list(self)

    @property
    def set(self) -> _b.set[Any]:
        items = _b.tuple(self)
        return _b.set(items) if HashedTuple.accepts(items) else _b.set()

    def hashed(self, strict: bool = True) -> _cabc.Hashable:
        return HashedTuple.hash(self, strict=strict)


class VariadicsBase[
    A: SingleTuple[Any] = SingleTuple[Any],
    K: SingleTuple[Any] = SingleTuple[Any],
](_data.VariadicsData[A, K], HeavyTupleMix):
    """Shared base for `(args, kwargs)` composite call payloads."""

    sep = UnitField[str](", ")
    icon = UnitField[str]("***")

    def __bool__(self) -> bool:
        return bool(self.args) or bool(self.kwargs)

    def __iter__(self) -> _cabc.Iterator[Any]:
        yield from self.args

    def keys(self) -> _cabc.KeysView[str]:
        return self.kwargs.data.keys()

    def joins(self) -> _cabc.Iterator[Any]:
        yield from self.args
        yield from self.kwargs

    def parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return tuple(self.args.data), self.kwargs.data


class _RaiserParamBase(_data.RaiserParamsData, HeavyTupleMix):
    # LATER: create generic root that holds 2..N Params (or other parts)
    pass


#  LINE: -- External Variable Bases -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SigVarBase(_data.SigVarData, AnnotatedVarMixin, TupleBase):
    """Shared TupleBase foundation for callable signature parameters (`SigVar`)."""

    icon = UnitField[str]("λ")
    sep = UnitField[str](": ")

    def __new__(
        cls,
        name: str,
        kind: _ParameterKind,
        default: Any = VOID,
        annotation: Any = VOID,
    ) -> Self:
        empty = _inspect.Parameter.empty
        _default = VOID if default is empty else default
        _annotation = VOID if annotation is empty else annotation
        return tuple.__new__(cls, (name, kind, _default, _annotation))

    @property
    def has_default(self) -> bool:
        return self.default is not VOID

    def joins(self) -> _cabc.Iterator[str]:
        yield self.name
        if self.has_annotation:
            yield (
                f"{self.typename} = {self.default!r}"
                if self.has_default
                else self.typename
            )
        elif self.has_default:
            yield f"= {self.default!r}"


class TypedVarBase(_data.TypedVarData, AnnotatedVarMixin, TupleBase):
    """Shared TupleBase foundation for TypedDict item descriptors (`TypedVar`)."""

    icon = UnitField[str]("κ")
    sep = UnitField[str](": ")

    @property
    def is_optional(self) -> bool:
        return not self.required

    @property
    def is_mutable(self) -> bool:
        return not self.readonly

    @property
    def qualifiers(self) -> str:
        optional: str = "?" if not self.required else ""
        read_only: str = "" if self.readonly else ""
        return f"{optional}{read_only}"

    def joins(self) -> _cabc.Iterator[str]:
        yield f"{self.name}{self.qualifiers}"
        yield self.typename


if __name__ == "__main__":
    #  LINE: -- Attempt 2 -- -- - -- -- - -- -- - -- -- - -- -- - -- --
    #  - assuming that the RaiserParamsData without proper TupleBase failed

    class RaiserParams1(HeavyTupleMix, RaiserParamsData): ...

    a1 = SingleTupleData((1, 2))
    a2 = SingleTupleData(("a", "b"))

    k1 = SingleTupleData({"attr": "hello"})
    k2 = SingleTupleData({"a": 2, "b": 4})

    r1 = RaiserParams1.create(a1, k1, a2, k2)
    reveal_type(r1)
    print(r1)

    r2 = r1.evolve(text=VariadicsData(a1, k2))
    reveal_type(r2)
    print(r2)
