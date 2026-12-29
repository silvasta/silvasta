"""
Var: Concrete Named Variable Primitive

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:5]
"""

__all__: list[str] = [
    "Var",
    "get_named_value_item",
]

from typing import Any, Literal, Self, SupportsIndex, overload

from ..._types import _T
from .._field import UnitField
from ._catalog import NamedValue, NamedValueData
from ._errors import TupleIndexError, TupleKeyError, TupleTypeError
from ._mixins import FeedMixin


class Var[T: Any = Any](NamedValue[T], FeedMixin):
    """Concrete `(name, value)` variable with callable invocation and FeedMixin."""

    sep = UnitField[str]("=")

    def __new__(cls, name: object, value: T, /) -> Self:
        key: str = name if isinstance(name, str) else cls.format_key(name)
        return super().__new__(cls, key, value)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Invoke `self.value` if callable, otherwise return diagnostic text."""
        return (
            self.value(*args, **kwargs)
            if callable(self.value)
            else f"Not Callable: {self}[{self.value!r}]"
        )

    def parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        return (), {self.name: self.value}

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
    if isinstance(key, str):
        if key != target.name:
            raise TupleKeyError.pair(target, key)
        return target.value
    if isinstance(key, bool) or not isinstance(key, int):
        raise TupleTypeError.pair(target, key)
    if key not in (0, 1):
        raise TupleIndexError.pair(target, key)
    return target.name if key == 0 else target.value
