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
from typing import Any, Self, SupportsIndex, overload

from ..._types import Types as _T  # noqa:N814
from .._field import UnitField
from ..format import _fmt
from ._catalog import CaptureMixin, FeedMixin, SingleTuple
from ._core import (
    KeyFormatting,
    MergeTypeError,
    _is_seq,
    is_plain_seq,
    merge_into_sequence,
)
from ._error import TupleTypeError
from ._mixins import KeyFormatMixin
from ._var import Var

type Argable[T = Any] = Args[Any] | _cabc.Sequence[T]


def is_argable(target: object, /) -> _typing.TypeIs[Argable[Any]]:
    """True for Args or plain non-text Sequences (excludes Var/Kwargs/Params)"""
    return isinstance(target, Args) or is_plain_seq(target)


class Args[S: _cabc.Sequence[Any] = _T.Tuple](
    SingleTuple[S], KeyFormatMixin, CaptureMixin, FeedMixin
):
    """Capture, Compose, and Visualize Positional Parameters: *Args"""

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
        return (
            tuple.__new__(cls, (cls.normalize(data),))
            if not isinstance(data, cls)
            else data
        )

    @classmethod
    def normalize(cls, data: object, /) -> _cabc.Sequence[Any]:
        """Unwrap Args / keep tuple|list / tuple-ize other iterables; reject text."""
        if isinstance(data, Args):
            return data.data
        if isinstance(data, (str, bytes, bytearray)):
            raise TupleTypeError.expect(cls, data, "a non-text sequence")
        if isinstance(data, (tuple, list)):
            return data
        if isinstance(data, _cabc.Iterable):
            return tuple(data)
        raise TupleTypeError.expect(cls, data, "an iterable")

    @classmethod
    def absorb(cls, *args: Any) -> Self:
        return cls(args)

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        return cls(tuple(Var(name, val) for name, val in data.items()))

    def parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return tuple(self.data), {}

    def keys(self):
        return _cabc.KeysView({i: None for i, _ in enumerate(self)})

    def mapped(self) -> _T.StrDict:
        """Transform Sequential Args into Mapped Kwargs (unwrapping Vars & deduplicating keys)."""
        out: dict[str, Any] = {}
        fmt: KeyFormatting = type(self).format_key
        for item in self.data:
            name, val = item if isinstance(item, Var) else (fmt(item), item)
            out[_fmt.uniqued(name, out)] = val
        return out

    def __add__(self, other: Self | _cabc.Sequence) -> Self:
        return (
            NotImplemented
            if not is_argable(other)
            else type(self)((*self.data, *self.normalize(other)))
        )

    def __radd__[Seq: _cabc.Sequence](self, other: Seq) -> Seq:
        if not _is_seq(other):
            return NotImplemented
        try:
            return merge_into_sequence(other, self.data)
        except MergeTypeError:
            return NotImplemented

    @overload
    def __getitem__(self, key: SupportsIndex, /) -> Any: ...
    @overload
    def __getitem__(self, index: slice, /) -> tuple[Any, ...]: ...
    @overload
    def __getitem__(self, index: str, /) -> Any: ...
    def __getitem__(self, index: int | slice | str, /) -> Any:
        return (
            self.data[index]
            if isinstance(index, (int, slice))
            else self.mapped()[index]
        )


ARGS: Args = Args()
