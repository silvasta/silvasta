"""
Most basic parts

- Keep Attr Definition
- Assign general methods and dunders

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:1] - following func
             OR
            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:2] - following base
             AND
            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0] - the mixins
"""

__all__: list[str] = [
    "NamedValueData",
    "SingleTupleData",
    "VariadicsData",
    "ExplainedData",
    # external
    "SigVarData",
    "TypedVarData",
    # bases
    "NamedValue",
    "SingleTuple",
    # mixins
    "CaptureMixin",
    "FeedMixin",
]

import builtins as _b
import collections.abc as _cabc
import typing as _typing
from collections.abc import Callable
from functools import partial
from inspect import _ParameterKind
from typing import Any, Self

from ..._types import Types as _T  # noqa:N814
from ...empty import VOID
from .._hashed import HashedTuple
from ..format import format_named_value
from . import _func
from ._func import SlotView, VarsView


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

# IDEA: apply some of the tupled features or format already here
# - level above TupleBase, probably same holds for local bases?


class SigVarData(_typing.NamedTuple):
    name: str
    kind: _ParameterKind
    default: Any = VOID  # CHECK: just use inspect.Parameter._empty?
    annotation: Any = VOID  # CHECK: just use inspect.Parameter._empty?


class TypedVarData(_typing.NamedTuple):
    name: str
    annotation: Any = VOID
    required: bool = True
    readonly: bool = False


#  LINE: -- Bases  -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class NamedValue[T: Any = Any](NamedValueData[T]):
    """Define the Handling and Visualization of the Name and Value"""

    def __bool__(self) -> bool:
        return bool(self.value)

    def __format__(self, spec: str) -> str:
        return format_named_value(self, spec)

    def __getitem__(self, key: str | int) -> T | str:  # ty: ignore
        """Hardcore Encode Default Behaviour plus Var()[name]=value access"""
        return _func.get_named_value_item(self, key)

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


# IDEA: split:
# - above: the (exportable) data and (mixed) bases
# - below: the mixins

#  LINE: -- Mixin -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class CaptureMixin:
    """Uniform object-introspection constructors (.vars, .slots, .inspect)."""

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        raise NotImplementedError(data)

    @classmethod
    def _from_inspect(cls, slots: _T.StrMap, attrs: _T.StrMap, /) -> Self:
        """Default merges slots + vars; Params overrides to split args vs kwargs."""
        return cls._from_capture({**slots, **attrs})

    @classmethod
    def vars(cls, target: object, /, *, view: VarsView = "dict") -> Self:
        return cls._from_capture(_func.extract_vars(target, view=view))

    @classmethod
    def slots(cls, target: object, /, *, view: SlotView = "dict") -> Self:
        return cls._from_capture(_func.extract_slots(target, view=view))

    @classmethod
    def inspect(cls, target: object, /, *, view: VarsView = "dict") -> Self:
        slot_view: SlotView = "frozen" if view == "frozen" else "dict"
        return cls._from_inspect(
            _func.extract_slots(target, view=slot_view),
            _func.extract_vars(target, view=view),
        )


class FeedMixin:
    """Uniform callable feeding, currying, and payload composition."""

    _variadics_cls: _typing.ClassVar[type[Any]]

    def _feed_parts(self) -> tuple[tuple[Any, ...], dict[str, Any]]:
        """Return (positional_tuple, keyword_dict) for invocation or merging."""
        # AI_TASK: resolve this once for all mixins, maybe with Params?
        raise NotImplementedError

    def feed[R](self, func: Callable[..., R], /) -> R:
        _args, _kwargs = self._feed_parts()
        return func(*_args, **_kwargs)

    def bind[R](self, func: Callable[..., R], /) -> partial[R]:
        _args, _kwargs = self._feed_parts()
        return partial(func, *_args, **_kwargs)

    def __matmul__(self, other: Any, /) -> Any:
        if isinstance(other, FeedMixin):
            # TODO: this calculation for more general use, e.g. Params.__or__, etc..
            _a1, _k1 = self._feed_parts()
            _a2, _k2 = other._feed_parts()
            return self._variadics_cls((*_a1, *_a2), {**_k1, **_k2})
        if callable(other):
            return self.feed(other)
        return NotImplemented

    def __rmatmul__[R](self, func: _T.Factory[R], /) -> R:
        return self.feed(func) if callable(func) else NotImplemented
