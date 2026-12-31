"""
Tupled Snapshot of Keyword Parameter

   DependencyLevel.sstcore.port.primitives.tupled.params[0.1.3:4:1]
"""

__all__: list[str] = [
    "Kwargs",
    "Kwargable",
    "is_kwargable",
    "KWARGS",
    "VarKey",
    "is_varkey",
]

import builtins as _b
import collections.abc as _cabc
import typing as _typing
from typing import Any, Self, SupportsIndex, overload

from ....zero import VOID
from ....zero import Types as _T  # noqa:N814
from ...essentials._frozen import frozendict
from ...mount._field import UnitField
from .._engine import MergeTypeError, merge_into_mapping
from .._zero import TupleTypeError
from ..catalog import CaptureMixin, FeedMixin, SingleTuple
from ._var import Var

type Kwargable = Kwargs[Any] | _T.StrMap | Var[Any]
type VarKey = Kwargs[Any] | _T.StrMap | _cabc.Set[str]


def is_kwargable(target: object, /) -> _typing.TypeIs[Kwargable]:
    """True for Kwargs, Mapping, or single Var."""
    return isinstance(target, (Kwargs, _cabc.Mapping, Var))


def is_varkey(target: object, /) -> _typing.TypeIs[VarKey]:
    """True for Kwargs, Mapping, or Set of key names."""
    return isinstance(target, (Kwargs, _cabc.Mapping, _cabc.Set))


class Kwargs[M: _T.Map = _T.StrDict](SingleTuple[M], CaptureMixin, FeedMixin):
    """Capture and Visualize Keyword Parameter"""

    sep = UnitField[str](", ")
    icon = UnitField[str]("**")

    @overload
    def __new__(cls) -> Kwargs[frozendict[str, Any]]: ...
    @overload
    def __new__[M2: _T.StrMap](cls, data: M2 | Kwargs[M2], /) -> Kwargs[M2]: ...
    @overload
    def __new__(cls, data: Var[Any], /) -> Kwargs[_T.StrDict]: ...
    @overload
    def __new__(cls, /, **pairs: Any) -> Kwargs[_T.StrDict]: ...
    def __new__(cls, data: Any = VOID, /, **pairs: Any) -> Any:
        """Store one mapping in the single slot without iterating keys into slots."""
        if data is VOID:
            return tuple.__new__(cls, (pairs or frozendict(),))
        if pairs:
            raise TupleTypeError.conflict(cls, "Mapping Or Keywords")
        if isinstance(data, cls):
            return data
        return tuple.__new__(cls, (cls.normalize(data),))

    @classmethod
    def normalize(cls, data: object, /) -> _T.StrMap:
        """Unwrap Kwargs / Var / Mapping into the inner string mapping."""
        if isinstance(data, Kwargs):
            return data.data
        if isinstance(data, Var):
            return {data.name: data.value}
        if isinstance(data, _cabc.Mapping):
            return data
        raise TupleTypeError.expect(cls, data, "a mapping")

    @classmethod
    def as_keys(cls, target: VarKey, /) -> _cabc.Container[str]:
        return target.data if isinstance(target, Kwargs) else target

    @property
    def frozen(self) -> frozendict[str, Any]:
        return frozendict(self.data)

    @property
    def dict(self) -> _b.dict[str, Any]:
        return _b.dict(self.data)

    @classmethod
    def absorb(cls, **kwargs: Any) -> Self:
        return cls(kwargs)

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        return cls(data)

    def parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return (), self.data

    def keys(self) -> _cabc.KeysView[str]:
        return self.data.keys()

    def __iter__(self) -> _cabc.Iterator[Var]:  # ty:ignore
        for name, value in self.data.items():
            yield Var(name, value)

    def _where(self, keys: _cabc.Container[str], /, keep: bool) -> Self:
        return type(self)(
            {k: v for k, v in self.data.items() if (k in keys) is keep}
        )

    def __or__(self, other: object, /) -> Self:
        if not is_kwargable(other):
            return NotImplemented
        extra: _T.StrMap = self.normalize(other)
        try:
            merged: M = merge_into_mapping(self.data, extra)
        except MergeTypeError:
            merged: dict[str, Any] = {**self.data, **extra}
        return type(self)(merged)

    @overload
    def __ror__[K, V](
        self, other: _b.dict[K, V], /
    ) -> _b.dict[K | str, V | Any]: ...
    @overload
    def __ror__[T: _T.Map](self, other: T, /) -> T: ...
    def __ror__(self, other: object, /) -> Any:
        return (
            NotImplemented
            if not isinstance(other, _cabc.Mapping)
            else merge_into_mapping(other, self.data)
        )

    def __and__(self, other: VarKey, /) -> Self:
        return (
            NotImplemented
            if not is_varkey(other)
            else self._where(self.as_keys(other), True)
        )

    def __sub__(self, other: VarKey, /) -> Self:
        return (
            NotImplemented
            if not is_varkey(other)
            else self._where(self.as_keys(other), False)
        )

    @_typing.overload
    def __getitem__(self, key: _typing.SupportsIndex, /) -> Any: ...
    @_typing.overload
    def __getitem__(self, key: slice, /) -> Self: ...
    @_typing.overload
    def __getitem__(self, key: str, /) -> Any: ...
    def __getitem__(self, key: str | SupportsIndex | slice, /) -> Any:
        if isinstance(key, slice):
            names = tuple(self.data.keys())[key]
            return type(self)({k: self.data[k] for k in names})
        if isinstance(key, SupportsIndex):
            return self.data[tuple(self.data.keys())[key]]
        return self.data[key]


KWARGS: Kwargs[frozendict[str, Any]] = Kwargs()
