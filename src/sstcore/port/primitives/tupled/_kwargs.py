"""
Tupled Snapshot of Keyword Parameter

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:6]
"""

__all__: list[str] = [
    "Kwargs",
    "KWARGS",
    "Kwargable",
    "VarKey",
    "is_kwargable",
    "is_varkey",
    "merge_into_mapping",
]

import builtins as _b
import collections.abc as _cabc
import typing as _typing
from types import NotImplementedType
from typing import Any, Self, SupportsIndex, overload

from ..._types import Types as _T  # noqa:N814
from ...empty import VOID
from .._field import UnitField
from .._frozen import frozendict
from ._catalog import CaptureMixin, FeedMixin, SingleTuple
from ._core import TupleTypeError
from ._var import Var

# AI_TASK: symmetric setup of Args/Kwargs
# - Argable/Kwargable and is_(kw)argable
# - merge_into_(sequence|mapping)
# - normalize/unwrap: Mapping->Kwargs.data, Sequence|Args.data

type Kwargable = Kwargs[Any] | _T.StrMap | Var[Any]
type VarKey = Kwargs[Any] | _T.StrMap | _cabc.Set[str]


def is_kwargable(target: object, /) -> _typing.TypeIs[Kwargable]:
    """True for Kwargs, Mapping, or single Var."""
    return isinstance(target, (Kwargs, _cabc.Mapping, Var))


def is_varkey(target: object, /) -> _typing.TypeIs[VarKey]:
    """True for Kwargs, Mapping, or Set of key names."""
    return isinstance(target, (Kwargs, _cabc.Mapping, _cabc.Set))


def _unwrap_kwargable(target: Kwargable, /) -> _T.StrMap:
    # TODO: resolve this to like: Kwargs.normalize
    if isinstance(target, Kwargs):
        return target.data
    if isinstance(target, Var):
        return {target.name: target.value}
    return target


# TODO: Kwrgs.normalize: unwrap Kwargable -> **map


def _unwrap_keyfilter(target: VarKey, /) -> _T.StrMap | _cabc.Set[str]:
    # TODO: resolve this to like: Kwargs.key_...
    return target.data if isinstance(target, Kwargs) else target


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
            raise TupleTypeError(  # TODO: max 1 line
                f"{cls.__name__}() takes a mapping or keyword arguments, not both"
            )
        if isinstance(data, cls):
            return data
        if isinstance(data, Kwargs):
            return tuple.__new__(cls, (data.data,))
        match data:  # TODO: Apply the _unwrap_* above!
            case Var(name=k, value=v):
                return tuple.__new__(cls, ({k: v},))
            case _cabc.Mapping():
                return tuple.__new__(cls, (data,))
            case _:
                raise TupleTypeError(
                    f"{cls.__name__}() expected a mapping, got {type(data).__name__}"
                )

    @classmethod
    def absorb(cls, **kwargs: Any) -> Self:
        return cls(kwargs)

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        return cls(data)

    def _feed_parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return (), self.data

    def keys(self) -> _cabc.KeysView[str]:
        return self.data.keys()

    def __iter__(self) -> _cabc.Iterator[Var]:  # ty:ignore
        for name, value in self.data.items():
            yield Var(name, value)

    @_typing.overload
    def __getitem__(self, key: _typing.SupportsIndex, /) -> Any: ...
    @_typing.overload
    def __getitem__(self, key: slice, /) -> Self: ...  # NEXT:
    @_typing.overload
    def __getitem__(self, key: str, /) -> Any: ...
    def __getitem__(self, key: str | int) -> Any:
        if isinstance(key, slice):
            sliced_keys = tuple(self.data.keys())[key]
            # NEXT: slice returns a subset of Self
            # return tuple(self.data[k] for k in sliced_keys)
            raise NotImplementedError(sliced_keys)
        if isinstance(key, SupportsIndex):
            target_key = tuple(self.data.keys())[key]
            return self.data[target_key]
        return self.data[key]

    def __or__(self, other: object, /) -> Self:
        if not is_kwargable(other):
            return NotImplemented
        other_map: _T.StrMap = _unwrap_kwargable(other)
        _merged = merge_into_mapping(self.data, _unwrap_kwargable(other))
        # TODO: why so many steps?
        if _merged is NotImplemented:
            _merged = {**self.data, **other_map}
        return type(self)(_merged)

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
        _keys = _unwrap_keyfilter(other)
        return (
            NotImplemented
            if not is_varkey(other)
            # TODO: helper, k:v for ... if FLAG in _unwrap_keyfilter(other)
            else type(self)({k: v for k, v in self.data.items() if k in _keys})
        )

    def __sub__(self, other: VarKey, /) -> Self:
        _keys = _unwrap_keyfilter(other)
        return (
            NotImplemented
            if not is_varkey(other)
            else type(self)(
                # TODO: helper, k:v for ... if FLAG in _unwrap_keyfilter(other)
                {k: v for k, v in self.data.items() if k not in _keys}
            )
        )

    @property
    def frozen(self) -> frozendict[str, Any]:
        return frozendict(self.data)

    @property
    def dict(self) -> _b.dict[str, Any]:
        return _b.dict(self.data)


KWARGS: Kwargs[frozendict[str, Any]] = Kwargs()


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
    # IDEA: raise instead of NotImplemented? check before call
    if (cls := type(target)) is dict:
        return {**target, **extra}

    _payload = extra if type(extra) is dict else dict(extra)

    if (lhs_or := getattr(cls, "__or__", None)) is not None:
        _result = lhs_or(target, _payload)
        if _result is not NotImplemented and type(_result) is cls:
            return _result
    try:
        return cls({**target, **extra})  # ty:ignore
    except TypeError:
        return NotImplemented
