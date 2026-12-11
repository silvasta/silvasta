"""
Utils

                     DependencyLevel.sstcore.port.structures[0.1:0]
"""

__all__: list[str] = [
    "UnitField",
    "EvalField",
    "EvalFunc",
    "looks_like_evalfunc",
    "unpack_types",
    "get_slots",
    "iter_slot_names",
    "stringed",
    "uniqued",
    "is_notext_iter",
    "NameView",
    "portlink1",
]

import collections.abc as _cabc
import inspect as _inspect
import typing as _typing
from collections.abc import Callable
from functools import cache
from types import UnionType
from typing import Any, Self, Union

from .._types import Types as _T  # noqa:N814
from ..empty import VOID, MayBe, MayNot


def portlink1[C, P](_protocol: type[P], /) -> Callable[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""

        return cls

    return wrapper


@cache
def unpack_types(target: object, /) -> _T.Tuple[type]:
    """Flatten TypeAliases or UnionTypes into runtime-checkable Classes"""

    if isinstance(target, _typing.TypeAliasType):
        return unpack_types(target.__value__)

    if isinstance(target, UnionType) or _typing.get_origin(target) is Union:
        return tuple(
            cls
            for member in _typing.get_args(target)
            for cls in unpack_types(member)
        )
    if isinstance(target, _typing.TypeVar):
        return unpack_types(
            target.__default__
            if target.__default__ is not _typing.NoDefault
            else target.__bound__
        )
    if isinstance(resolved := _typing.get_origin(target) or target, type):
        return (resolved,)

    raise TypeError(f"Cannot unpack runtime type from {target!r}")


def get_slots(cls: type) -> _cabc.Iterable[str]:
    _slots = cls.__dict__.get("__slots__", ())
    return _slots if not isinstance(_slots, str) else (_slots,)


def iter_slot_names(target: object) -> _cabc.Iterable[str]:
    seen: set[str] = set()
    for cls in type(target).__mro__:
        for slot in get_slots(cls):
            if slot in ("__dict__", "__weakref__"):
                continue
            if slot.startswith("__") and not slot.endswith("__"):
                slot = f"_{cls.__name__.lstrip('_')}{slot}"
            if slot not in seen and hasattr(target, slot):
                seen.add(slot)
                yield slot


def uniqued(name: str, out: _T.StrDict | set[str]):
    """Increment Dict Key Suffix until it is Unique"""
    key: str = name
    counter = 1
    while key in out:
        key = f"{name}_{counter}"
        counter += 1
    return key


def is_notext_iter(target: object, /) -> bool:
    return isinstance(target, _cabc.Sequence) and not (
        isinstance(target, (str, bytes, bytearray))
    )


def stringed(val: object, /, *, verbose: bool = False) -> str:
    """Format values cleanly (types and functions by name unless verbose)"""
    if verbose:
        return repr(val)
    if isinstance(val, type):
        return val.__name__
    if callable(val) and hasattr(val, "__name__"):
        return getattr(val, "__qualname__", getattr(val, "__name__", repr(val)))
    return str(val)


#  LINE: -- Views -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _rich_colorize(target, color="bold cyan", /):
    return f"[{color}]{target}[/]" if color else target


class NameView:
    pattern: str
    keys: _T.Tuple[str]

    _color: _typing.ClassVar[str] = "cyan"

    @property
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, color: str, /) -> None:
        type(self)._color = color

    @property
    def _short(self) -> str:
        return f"{len(self.keys)}:"

    def __str__(self):
        return f"{type(self).__name__}[{self._short}]"

    def __repr__(self):
        _name = s[0:-1] if (s := f"{self}").endswith("]") else ""
        _keys = ", ".join(self.keys)
        return f"{_name} | '{self.pattern}' -> {{{_keys}}}]"

    def __rich__(self):
        """Final goal: all keys in pattern same color as extracted"""
        _name = _rich_colorize(type(self).__name__, self.color)
        _keys = ", ".join(_rich_colorize(k, self.color) for k in self.keys)
        return f"{_name}[{self._short} | '{self.pattern}' -> {{{_keys}}}]"


#  LINE: -- Field -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@_typing.runtime_checkable
class EvalFunc[Unit: Any = Any, Value: Any = Any](_typing.Protocol):
    def __call__(self, unit: Unit, /) -> Value:
        """Calculate the based on the Instance State"""


def looks_like_evalfunc(func: object, /) -> _typing.TypeIs[EvalFunc]:
    """
    Evaluate basic Parameters to confirm EvalFunc

    - Is the target callable, has len==1 and is positional only?
    - Desired signature is only: unit = self = host = instance

    """
    if not isinstance(func, EvalFunc):
        raise TypeError(f"Function has no __call__! {func=}")

    sig: _inspect.Signature = _inspect.signature(func)
    if (num_params := len(sig.parameters)) != 1:
        raise TypeError(f"Only 1 Positional Param allowed! {num_params=}")

    _P = _inspect.Parameter  # noqa:N806
    param: _P = next(iter(sig.parameters.values()))
    if param.kind not in (_P.POSITIONAL_ONLY, _P.POSITIONAL_OR_KEYWORD):
        raise TypeError(f"Only 1 Positional Param allowed! {param.kind=}")

    return True


class UnitField[Value]:
    """Cache Data per Instance by unit.__dict__"""

    def __init__(self, default: MayBe[Value], /):
        self._default: MayBe[Value] = default
        self._name: str = "waiting..."
        self._host: type = type(self)

    def __call__[Fn: Callable](self, func: Fn) -> Self:
        self._default: Fn = func  # TASK: how to wire this?
        return self

    def __contains__(self, target: object):
        """Heavily Wired! Change with care..."""
        return self._name in vars(target)

    def __str__(self):
        """Represent (HostCls::)Cls.field_name"""
        caller: type = type(self)
        scope: str = f"::{caller.__name__}" if caller is not self._host else ""
        return f"{self._host.__name__}{scope}.{self._name}"

    def __set_name__(self, host: type, name: str) -> None:
        """Define the Name, Assigner:{initial owner} and Hoster:{last owner}"""
        self._name: str = name
        self._host: type = host

    def __set__(self, unit: object, value: Value) -> None:
        """Update the per Instance Cache with the Value"""
        if not hasattr(unit, "__dict__"):
            raise TypeError(f"Missing {self}.__dict__: Unit Cache Impossible!")
        self[unit] = value

    def __setitem__(self, unit: object, value: Any):
        if value is VOID:
            raise RuntimeError(f"Assign Value or Default to Access: {self}")
        vars(unit)[self._name] = value

    def __getitem__(self, unit: object):
        if unit not in self:
            self[unit] = self._default
        return vars(unit)[self._name]

    @_typing.overload
    def __get__(self, unit: None, caller: type) -> Self: ...
    @_typing.overload
    def __get__(self, unit: object, caller: type) -> Value: ...
    def __get__(self, unit: MayNot, _caller: type) -> Self | Value:
        """Extract per Unit from Cache or try set Default"""
        return self if unit is None else self[unit]

    def __delete__(self, unit: object) -> None:
        """Remove the Value of Unit from the Cache"""
        vars(unit).pop(self._name, None)


class EvalField[Unit, Value](UnitField[Value]):
    """UnitField that evaluates callable values against the host."""

    def __init__(
        self,
        default: EvalFunc[Unit, Value],  # IDEA: Callable[...] here sent down?
        /,
    ):
        target: Any = default  # satisfy type checker
        if not looks_like_evalfunc(target):  # NOTE: always True or Raise
            raise TypeError(f"{self}: Invalid Func: {default=}")
        super().__init__(target)

    def __set__(self, unit: object, value: Any) -> None:
        if not looks_like_evalfunc(value):  # NOTE: always True or Raise
            raise TypeError(f"{self}: Invalid Func: {value=}")
        super().__set__(unit, value)

    def __getitem__(self, unit: object) -> Value:
        func: EvalFunc = super().__getitem__(unit)
        return func(unit)
