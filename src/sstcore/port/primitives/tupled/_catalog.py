"""
Most basic parts

- Keep Attr Definition
- Assign general methods and dunders

            DependencyLevel.sstcore.port.primitives.tupled[0.1.2:0]
"""

__all__: list[str] = [
    "NamedValue",
    "SingleTuple",
    "SigVarData",
    "TypedVarData",
    # tuple methods
    "get_named_value_item",
    "merge_into_mapping",
    "merge_into_sequence",
    # AI_TASK: fill all public members
]

import builtins as _b
import collections.abc as _cabc
import typing as _typing
from collections.abc import Callable
from inspect import _ParameterKind
from types import NotImplementedType
from typing import Any, overload

from ... import empty as _empty
from ..._types import Types as _T  # noqa:N814
from .._hashed import HashedTuple
from ..format import format_named_value


class NamedValueData[T: Any = Any](_typing.NamedTuple):
    name: str
    value: T


class SingleTupleData[T: Any = Any](_typing.NamedTuple):
    data: T


class VariadicsData[
    A: SingleTuple[Any] = SingleTuple[Any],
    K: SingleTuple[Any] = SingleTuple[Any],
](_typing.NamedTuple):
    args: A
    kwargs: K


class ExplainedData[T: Any = Any](_typing.NamedTuple):
    origin: T
    title: str
    detail: Any = ""


#  LINE: -- external -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SigVarData(_typing.NamedTuple):
    name: str
    kind: _ParameterKind
    default: Any = _empty.VOID  # CHECK: just use inspect.Parameter._empty?
    annotation: Any = _empty.VOID  # CHECK: just use inspect.Parameter._empty?


class TypedVarData(_typing.NamedTuple):
    name: str
    annotation: Any = _empty.VOID
    required: bool = True
    readonly: bool = False


#  LINE: -- Bases with Default Methods -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class NamedValue[T: Any = Any](NamedValueData[T]):
    """Define the Handling and Visualization of the Name and Value"""

    def __bool__(self) -> bool:
        return bool(self.value)

    def __format__(self, spec: str) -> str:
        return format_named_value(self, spec)

    def __getitem__(self, key: str | int) -> T | str:  # ty: ignore
        """Hardcore Encode Default Behaviour plus Var()[name]=value access"""
        return get_named_value_item(self, key)

    def keys(self) -> _cabc.KeysView[str]:
        return _cabc.KeysView({self.name: None})

    def hashed(self, strict: bool = True) -> HashedTuple:
        """Recursively Enforce Freeze and Hash (strict=False -> str(obj))"""
        return HashedTuple(*self, strict=strict)


class SingleTuple[T: Any = Any](SingleTupleData[T]):
    """Define the Forwarding of the Single Data Point"""

    def __iter__(self) -> _cabc.Iterator:
        yield from self.data

    def __len__(self) -> int:  # ty:ignore
        return len(self.data)

    def __bool__(self) -> bool:
        return bool(self.data)

    def __contains__(self, item: object) -> bool:
        return item in self.data

    @property
    def tuple(self) -> _b.tuple[T]:
        return _b.tuple(self.data)

    @property
    def list(self) -> _b.list[T]:
        return _b.list(self.data)

    @property
    def set(self) -> _b.set[T]:
        return _b.set(self.data) if HashedTuple.accepts(self.data) else set()


class FeedMixin:
    """Enable `container @ func`, `func @ container`, and `a @ b @ func` stacking."""

    def feed[R](self, func: Callable[..., R], /) -> R:
        raise NotImplementedError(func)

    def params(self) -> VariadicsData:  # CHECK: was Params before
        # IDEA: just use Self for @ ? (rename params hook)
        raise NotImplementedError

    @_typing.overload
    def __matmul__(self, other: FeedMixin, /) -> VariadicsData: ...
    @_typing.overload
    def __matmul__[R](self, other: Callable[..., R], /) -> R: ...
    def __matmul__(self, other: Any, /) -> Any:
        """Check FeedMixin BEFORE callable() because Var defines __call__"""
        if isinstance(other, FeedMixin):
            return self.params() | other.params()
        if callable(other):
            return self.feed(other)
        return NotImplemented

    def __rmatmul__[R](self, func: Callable[..., R], /) -> R:
        return self.feed(func) if callable(func) else NotImplemented


#  LINE: -- Operations -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def get_named_value_item[T](self, key: str | int) -> T | str:
    """Hardcore Encode Default Behaviour plus Var()[name]=value access"""
    if _typing.TYPE_CHECKING:
        key: Any = key
    match key:
        case int() as index if index == 0:
            return self.name
        case int() as index if index == 1:
            return self.value
        case int() as index:
            raise IndexError(f"{self} got {index=} but needs [0, 1]")
        case str() if key != (name := self.name):
            raise KeyError(f"{self} got {key=} but needs {name=}")
        case str():
            return self.value
        case _:
            raise TypeError(f"{self}: Unknown {type(key)}[{key=}]")


@overload
def merge_into_mapping[K, V](
    target: dict[K, V], extra: _T.Map
) -> dict[K | Any, V | Any]: ...
@overload
def merge_into_mapping[M: _T.Map](
    target: M, extra: _T.Map
) -> M | NotImplementedType: ...
def merge_into_mapping(target: _T.Map, extra: _T.Map, /) -> Any:
    """Apply {Target | Extra} to type of target with overwrites from extra"""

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


@overload
def merge_into_sequence[T](
    target: tuple[T, ...], extra: _T.Seq
) -> tuple[T | Any, ...]: ...
@overload
def merge_into_sequence[T](target: list[T], extra: _T.Seq) -> list[T | Any]: ...
@overload
def merge_into_sequence[Seq: _T.Seq](
    target: Seq, extra: _T.Seq
) -> Seq | NotImplementedType: ...
def merge_into_sequence(target: _T.Seq, extra: _T.Seq, /) -> Any:
    """Apply [Target + Extra] to type of target with overwrites from extra"""

    if (cls := type(target)) is tuple:
        return (*target, *extra)
    if cls is list:
        return [*target, *extra]
    if issubclass(cls, (str, bytes, bytearray)):
        return NotImplemented

    if (lhs_add := getattr(cls, "__add__", None)) is not None:
        try:
            _payload = cls(extra)  # ty:ignore
        except TypeError:
            _payload = extra
        _result = lhs_add(target, _payload)
        if _result is not NotImplemented and type(_result) is cls:
            return _result

    try:
        return cls((*target, *extra))  # ty:ignore
    except TypeError:
        return NotImplemented
