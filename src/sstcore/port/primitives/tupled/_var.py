"""
Var: Concrete Named Variable Primitive

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:5]
"""

__all__: list[str] = [
    "Var",
    "get_named_value_item",
]

import typing as _typing
from typing import Any, Literal, Self, SupportsIndex, overload

from ..._types import _T
from .._field import UnitField
from ._base import TupleBase
from ._catalog import NamedValueData
from ._core import KeyFormatting, TupleIndexError, TupleKeyError, TupleTypeError
from ._mixins import FeedMixin, NamedValueMixin


def _resolve_keyformat(cls: type) -> KeyFormatting:  # TODO: unpack this!
    """Extract callable key formatter from UnitField descriptor or class attr."""
    raw: Any = getattr(cls, "keyformat", str)
    if callable(default := getattr(raw, "_default", None)):
        return default
    return raw if callable(raw) else str


class Var[T: Any = Any](
    NamedValueData[T],
    NamedValueMixin[T],
    TupleBase,
    FeedMixin,
):
    """Concrete `(name, value)` variable with callable invocation and FeedMixin."""

    sep = UnitField[str]("=")
    keyformat = UnitField[KeyFormatting](lambda v: f"{v}")

    def __new__(cls, name: object, value: T, /) -> Self:
        key: str = (
            name if isinstance(name, str) else _resolve_keyformat(cls)(name)
        )
        return super().__new__(cls, key, value)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Invoke `self.value` if callable, otherwise return diagnostic text."""
        return (
            self.value(*args, **kwargs)
            if callable(self.value)
            else f"Not Callable: {self}[{self.value!r}]"
        )

    def _feed_parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return (), {self.name: self.value}

    @classmethod
    def is_unit(cls, item: object, /) -> _typing.TypeIs[Self]:
        return cls.is_member(item)

    @classmethod
    def named(cls, item: Self | T, /) -> Self:
        return item if cls.is_member(item) else cls(item, item)

    @classmethod
    def gettr(cls, target: object, name: str, /) -> Self:
        """Extract `getattr(target, name)` as `Var(name, value)`."""
        return cls(name, getattr(target, name))

    @overload
    def __getitem__(self, key: Literal[0], /) -> str: ...
    @overload
    def __getitem__(self, key: Literal[1], /) -> T: ...
    @overload
    def __getitem__(self, key: SupportsIndex, /) -> str | T: ...
    @overload
    def __getitem__(self, key: slice, /) -> tuple[Any, ...]: ...
    @overload
    def __getitem__(self, key: str, /) -> T: ...
    def __getitem__(  # ty:ignore
        self, key: str | SupportsIndex | slice, /
    ) -> T | str | tuple[Any, ...]:
        return get_named_value_item(self, key)


def get_named_value_item[T](
    target: NamedValueData[T], key: str | SupportsIndex | slice, /
) -> T | str | tuple[Any, ...]:
    """Support positional [0, 1], slice [:], and mapping-style [target.name] access."""
    if isinstance(key, slice):
        return tuple.__getitem__(target, key)
    if isinstance(key, int) and not isinstance(key, bool):
        if key == 0:
            return target.name
        if key == 1:
            return target.value
        raise TupleIndexError(f"{target} got index={key} but needs [0, 1]")
    if isinstance(key, str):
        if key != (name := target.name):
            raise TupleKeyError(f"{target} got {key=} but needs {name=}")
        return target.value
    raise TupleTypeError(f"{target}: Unknown {type(key)}[{key=}]")
