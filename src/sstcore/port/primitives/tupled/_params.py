"""
Tuples assembled to Params

            DependencyLevel.sstcore.port.primitives.tupled[0.1.2:1]
"""

__all__: list[str] = [
    "Params",
]

import collections.abc as _cabc
import typing as _typing
from collections.abc import Callable
from typing import Any, Self, SupportsIndex, overload

from ..._types import Types as _T  # noqa:N814
from ...empty import MayNot
from .._field import UnitField
from . import _parts
from ._base import TupleBase
from ._catalog import FeedMixin, VariadicsData
from ._parts import ARGS, KWARGS, Args, Kwargs


class Params[A: _cabc.Sequence[Any] = _T.Tuple, K: _T.Map = _T.StrDict](
    VariadicsData[Args[A], Kwargs[K]], FeedMixin, TupleBase
):
    """Capture and Visualize 1 Signature"""

    sep = UnitField[str](", ")
    icon = UnitField[str]("***")

    @_typing.overload
    def __new__(cls, args: Self, /) -> Self: ...
    @_typing.overload
    def __new__(
        cls,
        args: Args[Any] | _cabc.Iterable[Any] = ARGS,
        kwargs: Kwargs[Any] | _T.StrMap = KWARGS,
    ) -> Self: ...
    def __new__(cls, args: Any = ARGS, kwargs: Any = KWARGS):
        if isinstance(args, cls):
            if kwargs is KWARGS:
                return args
            raise TypeError(
                f"{cls.__name__}() cannot take kwargs with a {cls.__name__} instance"
            )
        if not isinstance(args, Args):
            args: Args = Args(args)
        if not isinstance(kwargs, Kwargs):
            kwargs: Kwargs = Kwargs(kwargs)
        return tuple.__new__(cls, (args, kwargs))

    def __or__(self, other: Params | Kwargs[Any] | _T.StrMap, /) -> Self:
        """Merge two Params (concatenating args and updating kwargs)."""
        if _typing.TYPE_CHECKING:
            other: Any = other
        if isinstance(other, Params):
            return type(self)(
                self.args + other.args, self.kwargs | other.kwargs
            )
        if isinstance(other, (Kwargs, _cabc.Mapping)):
            return type(self)(self.args, self.kwargs | other)
        return NotImplemented

    def __ror__(self, other: Kwargs[Any] | _T.StrMap, /) -> Self:
        if _typing.TYPE_CHECKING:
            other: Any = other
        if isinstance(other, (Kwargs, _cabc.Mapping)):
            return type(self)(self.args, Kwargs(other) | self.kwargs)
        return NotImplemented

    def __add__(self, other: Args[Any] | _cabc.Sequence[Any], /) -> Self:
        if _parts.is_notext_seq(other):
            return type(self)(self.args + other, self.kwargs)
        return NotImplemented

    def __radd__(self, other: Args[Any] | _cabc.Sequence[Any], /) -> Self:
        if isinstance(other, Args) or (
            not isinstance(other, TupleBase) and _parts.is_notext_seq(other)
        ):
            return type(self)(Args(other) + self.args, self.kwargs)
        return NotImplemented

    def __sub__(self, other: _parts.KeyFilter, /) -> Self:
        if _typing.TYPE_CHECKING:
            other: Any = other
        if isinstance(other, (Kwargs, _cabc.Set, _cabc.Mapping)):
            return type(self)(self.args, self.kwargs - other)
        return NotImplemented

    def __bool__(self) -> bool:
        return bool(self.args) or bool(self.kwargs)

    def __iter__(self) -> _cabc.Iterator[Any]:
        yield from self.args

    @overload
    def __getitem__(self, key: SupportsIndex, /) -> Any: ...
    @overload
    def __getitem__(self, key: slice, /) -> tuple[Any, ...]: ...
    @overload
    def __getitem__(self, key: str, /) -> Any: ...
    def __getitem__(self, key: str) -> Any:
        return self.kwargs[key]

    def keys(self) -> _cabc.KeysView[str]:
        return self.kwargs.keys()

    def joins(self) -> _cabc.Iterator:
        yield from self.args
        yield from self.kwargs

    def feed[R](self, func: Callable[..., R], /) -> R:
        """Apply captured *args,**kwargs to Function"""
        return func(*self, **self)

    if _typing.TYPE_CHECKING:  # CHECK: still needed without TupleBase.mix?

        @classmethod
        def create(
            cls,
            args: MayNot[_cabc.Iterable[Any] | Args[Any]] = None,
            kwargs: MayNot[_T.StrMap | Kwargs[Any]] = None,
        ) -> Self: ...

    @classmethod
    def absorb(cls, *args, **kwargs) -> Self:
        return cls(Args(args), Kwargs(kwargs))

    @classmethod
    def inspect(cls, target, /, *, view: _parts.VarsView = "dict") -> Self:
        """Capture both __slots__ (in args) and vars() (in kwargs) of Target."""
        return cls(
            args=Args.slots(target), kwargs=Kwargs.vars(target, view=view)
        )
