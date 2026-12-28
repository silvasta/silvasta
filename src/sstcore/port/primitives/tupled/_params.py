"""
Tupled Snapshot of realised Params

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:7]
"""

__all__: list[str] = [
    "Params",
    "PARAMS",
]

import collections.abc as _cabc
from typing import Any, Self, SupportsIndex, overload

from ..._types import Types as _T  # noqa:N814
from .._frozen import frozendict
from ._args import ARGS, Args, is_argable
from ._catalog import FeedMixin, VariadicsBase
from ._core import TupleTypeError
from ._kwargs import KWARGS, Kwargs, VarKey, is_kwargable, is_varkey


class Params[A: _cabc.Sequence[Any] = _T.Tuple, K: _T.Map = _T.StrDict](
    VariadicsBase[Args[A], Kwargs[K]]  # CHECK: why from Kwargs?
):
    """Capture and Visualize 1 Signature"""

    @overload
    def __new__(cls) -> Params[tuple[()], frozendict[str, Any]]: ...
    @overload
    def __new__(cls, args: Self, /) -> Self: ...
    @overload
    def __new__(
        cls,
        args: Args[Any] | _cabc.Iterable[Any] = ARGS,
        kwargs: Kwargs[Any] | _T.StrMap = KWARGS,
    ) -> Self: ...
    def __new__(cls, args: Any = ARGS, kwargs: Any = KWARGS) -> Any:
        if isinstance(args, cls):
            if kwargs is KWARGS:
                return args
            raise TupleTypeError(
                f"{cls.__name__}() cannot take kwargs alongside a {cls.__name__} instance"
            )
        return tuple.__new__(cls, (Args(args), Kwargs(kwargs)))

    def __bool__(self) -> bool:
        return bool(self.args) or bool(self.kwargs)

    def __or__(self, other: Params | Kwargs[Any] | _T.StrMap, /) -> Self:
        """Merge two Params (concatenating args and updating kwargs)."""
        if isinstance(other, Params):
            return type(self)(
                self.args + other.args, self.kwargs | other.kwargs
            )
        if is_kwargable(other):
            return type(self)(self.args, self.kwargs | other)
        return NotImplemented

    def __ror__(self, other: object, /) -> Self:
        return (
            NotImplemented
            if not is_kwargable(other)
            else type(self)(self.args, Kwargs(other) | self.kwargs)
        )

    def __add__(self, other: Args[Any] | _cabc.Sequence[Any], /) -> Self:
        return (
            NotImplemented
            if not is_argable(other)
            else type(self)(self.args + other, self.kwargs)
        )

    def __radd__(self, other: Args[Any] | _cabc.Sequence[Any], /) -> Self:
        return (
            NotImplemented
            if not is_argable(other)
            else type(self)(Args(other) + self.args, self.kwargs)
        )

    def __and__(self, other: VarKey, /) -> Self:
        return (
            NotImplemented
            if not is_varkey(other)
            else type(self)(self.args, self.kwargs & other)
        )

    def __sub__(self, other: VarKey, /) -> Self:
        return (
            NotImplemented
            if not is_varkey(other)
            else type(self)(self.args, self.kwargs - other)
        )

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

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        """Route `.vars(target)` into `kwargs`."""
        return cls(ARGS, Kwargs(data))

    @classmethod
    def _from_slots(cls, data: _T.StrMap, /) -> Self:
        """Route `.slots(target)` into `args` so `slots | vars == inspect`."""
        return cls(Args._from_capture(data), KWARGS)

    @classmethod
    def _from_inspect(cls, slots: _T.StrMap, attrs: _T.StrMap, /) -> Self:
        """Capture `__slots__` in `args` and `vars()` in `kwargs`."""
        return cls(Args._from_capture(slots), Kwargs(attrs))

    @classmethod
    def absorb(cls, *args: Any, **kwargs: Any) -> Self:
        return cls(Args(args), Kwargs(kwargs))


FeedMixin._variadics_cls = Params

PARAMS: Params[Any, Any] = Params()
