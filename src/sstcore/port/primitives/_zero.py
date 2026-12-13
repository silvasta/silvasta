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
from collections.abc import Callable, Hashable, MutableMapping
from functools import cache
from types import UnionType
from typing import Any, Never, Self, Union
from weakref import WeakKeyDictionary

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
    # LATER: move to more general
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

# TASK: transfer to brick.field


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


class _Field[Key: Hashable, Value: Any, Result: Any]:
    """Cache Data per Instance by unit.__dict__"""

    @property
    def default(self) -> Value:
        if self._default is VOID:
            raise RuntimeError(f"Assign Value or Default to Access: {self}")
        return self._default

    def __init__(self, default: MayBe[Value] = VOID, /):
        self._default: MayBe[Value] = default
        self._name: str = "__set_name__(...pending)"
        self._host: type = type(self)

    def _data(self, target: object, /) -> MutableMapping[Key, Value]:
        """Subhook for Store"""
        raise NotImplementedError(target)

    def _key(self, target: Any, /) -> Key:
        """Subhook for Id"""
        return target

    def _apply(self, value: Value, _: Any, /) -> Result:
        """Subhook for Value -> Result transform"""
        return value

    def __call__(self, func: Value) -> Self:
        """Decorate Target Method with Params: @Field(...)"""
        self._default: Value = func
        return self

    def __set_name__(self, host: type, name: str) -> None:
        """Define the Name, Assigner:{initial owner} and Hoster:{last owner}"""
        self._name: str = name
        self._host: type = host

    def __str__(self):
        """Represent (HostCls::)Cls.field_name"""
        caller: type = type(self)
        scope: str = f"::{caller.__name__}" if caller is not self._host else ""
        return f"{self._host.__name__}{scope}.{self._name}"

    def __setitem__(self, target: Any, value: Value) -> None:
        if value is VOID:
            raise RuntimeError(f"Assign Value or Default to Access: {self}")
        self._data(target)[self._key(target)] = value

    def __getitem__(self, target: Any) -> Value:
        if target not in self:
            self[target] = self.default
        return self._data(target)[self._key(target)]

    def __contains__(self, target: object) -> bool:
        """Heavily Wired! Change with care..."""
        return self._key(target) in self._data(target)

    @_typing.overload
    def __get__(self, unit: None, caller: type) -> Self: ...
    @_typing.overload
    def __get__(self, unit: object, caller: type) -> Result: ...
    def __get__(self, unit: MayNot, _caller: type) -> Self | Result:
        """Extract per Unit from Cache or try set Default"""
        return self if unit is None else self._apply(self[unit], unit)


class UnitField[Value, Result = Value](_Field[str, Value, Result]):
    """Use Unit.__dict__ as Cache"""

    def _key(self, _: Any, /) -> str:
        return self._name

    def _data(self, unit: object) -> MutableMapping[str, Value]:
        return vars(unit)

    def __set__(self, unit: object, value: Value) -> None:
        """Update the per Instance Cache with the Value"""
        if not hasattr(unit, "__dict__"):
            raise TypeError(f"Missing {self}.__dict__: Unit Cache Impossible!")
        self[unit] = value


class EvalField[Unit, Result](UnitField[EvalFunc[Unit, Result], Result]):
    """Apply Unit into Callable Value"""

    def _apply(self, value: EvalFunc[Unit, Result], unit: Unit, /) -> Result:
        return value(unit)

    def __setitem__(self, target: object, value: Any) -> None:
        if looks_like_evalfunc(value):  # raises otherwise
            super().__setitem__(target, value)


class ClsField[Value](_Field[type, Value, Value]):
    """Use WeakRef Dics as Cache and CallerCls as Key"""

    def __init__(self, default: MayBe[Value] = VOID, /):
        super().__init__(default)
        self._cache: WeakKeyDictionary[type, Value] = WeakKeyDictionary()

    def _data(self, _=None, /) -> MutableMapping[type, Value]:
        return self._cache

    def _key(self, target: object, /) -> type:
        return target if isinstance(target, type) else type(target)

    def __set__(self, unit: object, _: object) -> Never:
        field = f"{type(unit).__name__}.{self._name}"
        raise AttributeError(f"Class-scoped! assign via {field}[cls] = ...")

    def __getitem__(self, target: object) -> Value:
        for base in self._key(target).__mro__:
            if base in self._data():
                return self._data()[base]
        return self.default
