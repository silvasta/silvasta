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

import typing as _typing
from collections.abc import Hashable, MutableMapping
from inspect import Parameter, Signature
from typing import Any, Never, Self
from weakref import WeakKeyDictionary

from ..empty import VOID, MayBe, MayNot
from ..raising import SstPortError
from ._zero import safe_sig


class PortFieldError(SstPortError): ...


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

    def _data(self, unit: object, /) -> MutableMapping[Key, Value]:
        """Subhook for Store"""
        raise NotImplementedError(unit)

    def _key(self, unit: Any, /) -> Key:
        """Subhook for Id"""
        return unit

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

    def __setitem__(self, unit: Any, value: Value) -> None:
        if value is VOID:
            raise RuntimeError(f"Assign Value or Default to Access: {self}")
        self._data(unit)[self._key(unit)] = value

    def __getitem__(self, unit: Any) -> Value:
        if unit not in self:
            self[unit] = self.default
        return self._data(unit)[self._key(unit)]

    def __contains__(self, unit: object) -> bool:
        """Heavily Wired! Change with care..."""
        return self._key(unit) in self._data(unit)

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

    def _key(self, unit: object, /) -> type:
        return unit if isinstance(unit, type) else type(unit)

    def __set__(self, unit: object, _: object) -> Never:
        field = f"{type(unit).__name__}.{self._name}"
        raise AttributeError(f"Class-scoped! assign via {field}[cls] = ...")

    def __getitem__(self, unit: object) -> Value:
        for base in self._key(unit).__mro__:
            if base in self._data():
                return self._data()[base]
        return self.default


class EvalField[Unit, Result](UnitField[EvalFunc[Unit, Result], Result]):
    """Apply Unit into Callable Value"""

    def _apply(self, value: EvalFunc[Unit, Result], unit: Unit, /) -> Result:
        return value(unit)

    def __setitem__(self, unit: object, value: Any) -> None:
        """Ensure Value Callable (only) with Unit - Or Raise all Errors"""

        if not looks_like_evalfunc(value, tracker=(tracker := [])):
            raise ExceptionGroup("EvalFail!", tracker)

        super().__setitem__(unit, value)


def looks_like_evalfunc(
    func: object, /, *, tracker: MayNot[list[Exception]] = None
) -> _typing.TypeIs[EvalFunc]:
    """
    Evaluate basic Parameters to confirm EvalFunc

    - Is the Target callable, has len==1 and is positional only?
    - Desired signature is only: unit = self = host = instance

    """
    if tracker is None:
        tracker: list[Exception] = []
    _track = tracker.append
    count_before: int = len(tracker)

    if not isinstance(func, EvalFunc):
        _track(PortFieldError.weave(TypeError)(t"{func} is no EvalFunc!"))

    signature: MayBe[Signature] = safe_sig(func)
    if signature is VOID:
        text = t"No inspectable signature for {func}"
        _track(PortFieldError.weave(TypeError)(text))
        return False

    if len(signature.parameters) == 0:
        text = t"1 Positional Param Required! Got 0: {signature}"
        _track(PortFieldError.weave(TypeError)(text))
        return False

    if (n := len(signature.parameters)) != 1:
        text = t"Only 1 Positional Param allowed! Got {n}: {signature}"
        _track(PortFieldError.weave(TypeError)(text))

    _Param = Parameter  # noqa:N806
    param: _Param = next(iter(signature.parameters.values()))
    if param.kind not in (_Param.POSITIONAL_ONLY, _Param.POSITIONAL_OR_KEYWORD):
        text = t"Only 1 Positional Param allowed! Receivied: {param.kind}"
        _track(PortFieldError.weave(TypeError)(text))

    return len(tracker) == count_before


if __name__ == "__main__":
    # from rich import print

    class Demo:
        def __init__(self, flag: bool = True) -> None:
            self.flag = flag

        @EvalField
        def icon(self) -> str:
            return "★" if self.flag else "↺"

    def ok(u: Demo) -> str:
        return "⚡" if u.flag else "·"

    def bad_zero() -> str:
        return "x"

    def bad_two(a: object, b: object) -> str:
        return f"{a}{b}"

    def bad_kwonly(*, u: Demo) -> str:
        return "kw"

    def bad_varargs(*args: object) -> str:
        return str(args)

    demo = Demo()
    print("Default @EvalField access ->", demo.icon)

    cases: list[tuple[str, Any]] = [
        ("valid fn", ok),
        ("non-callable (2 errors)", 42),
        ("0 params", bad_zero),
        ("2 params", bad_two),
        ("kw-only param", bad_kwonly),
        ("*args param", bad_varargs),
    ]

    for label, candidate in cases:
        print(f"\n--- {label} ---")
        # from outside: demo.icon = candidate
        # silvan@omen-u2604:~/sstcore|latest 
        # ⇒  um sstcore.port.primitives._field
        # RaiserParams[◈ | a, b, A=22.3, 0]
        # RaiserParams[◈ | a, b, hey=1, 0]
        # <frozen runpy>:129: RuntimeWarning: 'sstcore.port.primitives._field' found in sys.modules after import of package 'sstcore.port.primitives', but prior to execution of 'sstcore.port.primitives._field'; this may result in unpredictable behaviour
        # Default @EvalField access -> ★
        #
        # --- valid fn ---
        #   assigned OK -> ⚡
        #
        # --- non-callable (2 errors) ---
        #   + Exception Group Traceback (most recent call last):
        #   |   File "<frozen runpy>", line 201, in _run_module_as_main
        #   |   File "<frozen runpy>", line 87, in _run_code
        #   |   File "/home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/primitives/_field.py", line 238, in <module>
        #   |     demo.icon = candidate
        #   |     ^^^^^^^^^
        #   |   File "/home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/primitives/_field.py", line 113, in __set__
        #   |     self[unit] = value
        #   |     ~~~~^^^^^^
        #   |   File "/home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/primitives/_field.py", line 150, in __setitem__
        try:
            demo.icon = candidate
            print("  assigned OK ->", demo.icon)

        except* PortFieldError as eg:
            print(f"  caught {len(eg.exceptions)}x PortFieldError:")
            for err in eg.exceptions:
                print(f"    - {type(err).__name__}: {err}")

        except* TypeError as eg:
            print(f"  caught plain TypeError group: {eg.exceptions}")

    print("\n--- direct tracker reuse ---")
    shared: list[Exception] = []
    for candidate in (42, bad_kwonly, ok):
        passed = looks_like_evalfunc(candidate, tracker=shared)
        print(
            f"  {candidate!r:<28} -> passed={passed}, total_tracked={len(shared)}"
        )
    if shared:
        try:
            raise ExceptionGroup("Batch EvalFail!", shared)
        except ExceptionGroup as eg:
            print(f"  batch group ({len(eg.exceptions)} errors):", eg)
