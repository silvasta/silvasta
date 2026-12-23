"""
Define the Fields required for the Primitives

                     DependencyLevel.sstcore.port.primitives[0.1:0]
"""

__all__: list[str] = [
    "UnitField",
    "EvalField",
    "ClsField",
    "EvalFunc",
    "looks_like_evalfunc",
]

import inspect as _inspect
import typing as _typing
from collections.abc import Hashable, MutableMapping
from typing import Any, Never, Self
from weakref import WeakKeyDictionary

from ..empty import VOID, MayBe, MayNot

# TASK: adapt in brick.field: (and expose this from here there)
# class KeyedField[K, V, R](NamedField):
#     def _data(self, target) -> MutableMapping[K, V]: ...
#     def _key(self, target) -> K: ...
#     def _apply(self, value: V, target) -> R: ...
#     # __getitem__/__setitem__/__contains__/__get__ as in port._Field


@_typing.runtime_checkable
class EvalFunc[Unit: Any = Any, Value: Any = Any](_typing.Protocol):
    def __call__(self, unit: Unit, /) -> Value:
        """Calculate the based on the Instance State"""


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


class EvalField[Unit, Result](UnitField[EvalFunc[Unit, Result], Result]):
    """Apply Unit into Callable Value"""

    def _apply(self, value: EvalFunc[Unit, Result], unit: Unit, /) -> Result:
        return value(unit)

    def __setitem__(self, target: object, value: Any) -> None:
        if looks_like_evalfunc(value):  # raises otherwise
            super().__setitem__(target, value)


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
