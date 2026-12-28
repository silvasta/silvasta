"""
Tupled Snapshot of Positional Parameter

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:6]
"""

__all__: list[str] = [
    "Args",
    "Argable",
    "is_argable",
    "ARGS",
]

import collections.abc as _cabc
import typing as _typing
from typing import Any, Self, overload

from ..._types import Types as _T  # noqa:N814
from .._field import UnitField
from ..format import _fmt
from ._catalog import CaptureMixin, FeedMixin, SingleTuple
from ._core import is_plain_seq, merge_into_sequence
from ._error import TupleTypeError
from ._mixins import KeyFormatMixin
from ._var import Var

# AI_TASK: symmetric setup of Args/Kwargs
# - Argable/Kwargable and is_(kw)argable
# - merge_into_(sequence|mapping)
# - normalize/unwrap: Mapping->Kwargs.data, Sequence|Args.data

type Argable[T = Any] = Args[Any] | _cabc.Sequence[T]


def is_argable(target: object, /) -> _typing.TypeIs[Argable[Any]]:
    """True for Args or plain non-text Sequences (excludes Var/Kwargs/Params)."""
    return isinstance(target, Args) or is_plain_seq(target)


class Args[S: _cabc.Sequence[Any] = _T.Tuple](
    SingleTuple[S], KeyFormatMixin, CaptureMixin, FeedMixin
):
    """Capture, Compose, and Visualize Positional Parameters (`*args`)."""

    sep = UnitField[str](", ")
    icon = UnitField[str]("*")

    @overload
    def __new__(cls) -> Args[tuple[()]]: ...
    @overload
    def __new__[Seq: _T.Seq](cls, data: Seq | Args[Seq], /) -> Args[Seq]: ...
    @overload
    def __new__(cls, data: _cabc.Iterable[Any], /) -> Args[_T.Tuple]: ...
    def __new__(cls, data: Any = (), /) -> Any:
        """Store one sequence in the single slot without unpacking it into tuple fields."""
        if isinstance(data, cls):
            return data
        if isinstance(data, Args):
            return tuple.__new__(cls, (data.data,))
        match data:
            case str() | bytes() | bytearray():
                raise TupleTypeError.expect_notext_seq(cls, data)
            case tuple():
                normalized: _T.Tuple = data
            case _cabc.Iterable():
                normalized: _T.Tuple = tuple(data)
            case _:
                raise TupleTypeError.expect_iterable(cls, data)
        return tuple.__new__(cls, (normalized,))

    def _feed_parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return tuple(self.data), {}

    def keys(self):
        return _cabc.KeysView({i: None for i, _ in enumerate(self)})

    def mapped(self) -> _T.StrDict:
        """Transform Sequential Args into Mapped Kwargs (unwrapping Vars & deduplicating keys)."""
        out: dict[str, Any] = {}
        for item in self.data:
            name, val = (
                (self.keyformat(item), item)
                if not isinstance(item, Var)
                else item
            )
            out[_fmt.uniqued(name, out)] = val
        return out

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        return cls(tuple(Var(name, val) for name, val in data.items()))

    @classmethod
    def absorb(cls, *args: Any) -> Self:
        return cls(args)

    @overload
    def __getitem__(self, index: int, /) -> Any: ...
    @overload
    def __getitem__(self, index: slice, /) -> tuple[Any, ...]: ...
    @overload
    def __getitem__(self, index: str, /) -> Any: ...
    def __getitem__(self, index: int | slice | str, /) -> Any:  # ty:ignore
        return (
            self.data[index]
            if isinstance(index, (int, slice))
            else self.mapped()[index]
        )

    def __add__(self, other: Self | _cabc.Sequence) -> Self:
        return (
            NotImplemented
            if not is_argable(other)
            else type(self).absorb(*self, *other)  # CHECK:
        )

    def __radd__[Seq: _cabc.Sequence](self, other: Seq) -> Seq:
        return (
            NotImplemented
            if not is_plain_seq(other)
            else merge_into_sequence(other, self.data)
        )


ARGS: Args = Args()
