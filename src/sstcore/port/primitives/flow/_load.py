"""
Loader

                     DependencyLevel.sstcore.port.structures[0.3:1]
"""

__all__: list[str] = [
    "Loader",
    "LoaderInputs",
    "is_nullary",
    "TypeArg",
]


import typing as _t
from collections.abc import Callable, Iterator
from inspect import Parameter, signature
from typing import ClassVar, Literal, Self
from typing import Unpack as _U  # noqa: N814

from typing_extensions import TypedDict

from ..._types import Types as _T  # noqa:N814
from ..._types import _LockedClsMeta
from ...empty import VOID, MayBe, MayNot
from ..format._fmt import rich_colorize as _c
from ._typearg import TypeArg


class Loader[**P, T]:
    """Govern the tools and state for predefined Loading"""

    def __init__(
        self, func: MayNot[_LI.Func[P, T]] = None, /, **tkw: _U[_LI.Extras[T]]
    ):
        """So far no check if Loader can complete, use Loader.__bool__"""
        self._func: MayNot[_LI.Func[P, T]] = func
        self._default: MayBe[T] = tkw.get("default", VOID)
        self._prefer: _LI.Preference = tkw.get("prefer", "func")

        self._counter: int = 0
        # LATER: use counter similar to util._quick._names
        self._total_counter: int = 0
        self._value: MayBe[T] = VOID

    def __bool__(self) -> bool:
        """Is the Value loaded by Call or any Fallback?"""
        return self._value is not VOID

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> T:
        """Extract or Install Value by configured order or Raise if Empty"""
        self.load(*args, **kwargs)
        return self.value

    @property
    def value(self) -> T:
        """Provide the loaded Value or Raise"""
        if self._value is not VOID:
            return self._value
        _maybe = "but is" if self.is_ready else "and not"
        raise LookupError(f"Value not loaded, {_maybe} available: {self!r}")

    @property
    def is_ready(self) -> bool:
        """Is a Callable or static Default configured?"""
        return self._func is not None or self._default is not VOID

    @property
    def is_pending(self) -> bool:
        """No Value loaded but Loader is Ready"""
        return self.is_ready and not bool(self)

    @property
    def type_args(self) -> TypeArg:
        return TypeArg.detect(
            self, origin=Loader, func=self._func, default=self._default
        )

    @classmethod
    def loading(
        cls, loading: MayNot[_LI.Loading[P, T]], /, **tkw: _U[_LI.Extras[T]]
    ) -> Self:
        """Create Loader from Function, existing Loader or just by Kwargs"""
        return (
            loading.clone().update(**tkw)
            if isinstance(loading, cls)
            else cls(loading, **tkw)
        )

    def clone(self) -> Self:
        """Copy this Unit configuration with fresh state and empty value"""
        return type(self)(
            self._func, default=self._default, prefer=self._prefer
        )

    def update(self, **tkw: _t.Unpack[_LI.Extras[T]]) -> Self:
        """Assign new Parameter to this Unit and return it"""
        if "default" in tkw:
            self._default: T | VOID = tkw["default"]
        if "prefer" in tkw:
            self._prefer: _LI.Preference = tkw["prefer"]
        return self

    def bind(self, func: Callable[P, T], /) -> Callable[P, T]:
        """Attach or replace the Loader function and reset execution state"""
        self._func: _LI.Func[P, T] = func
        self.reset()
        return func

    def reset(self) -> int:
        """Delete the current Value and  provide the reset Counter"""
        _counted, self._counter = self._counter, 0
        self._value: VOID = VOID
        return _counted

    def load(self, *args: P.args, **kwargs: P.kwargs) -> MayBe[T]:
        """Fetch Value or Assign from launched Loaders in Preferencered Order"""
        if self:
            return self._value
        for maybe_loaded_value in self._load(*args, **kwargs):
            if maybe_loaded_value is not VOID:
                self._value: T = maybe_loaded_value
                return maybe_loaded_value
        return VOID

    def _load(self, *args, **kwargs) -> Iterator:
        """Invoke Locations in Preferencered Order to Install new Value"""
        match self._prefer:
            case "func":
                yield self._call(*args, **kwargs)
                yield self._default
            case "default":
                yield self._default
                yield self._call(*args, **kwargs)

    def call(self, *args: P.args, **kwargs: P.kwargs) -> MayBe[T]:
        """Execute Loader Function if assigned without any State change"""
        if self._func is None:
            return VOID
        return self._func(*args, **kwargs)

    def _call(self, *args: P.args, **kwargs: P.kwargs) -> MayBe[T]:
        """Launch Loader Function and Increment Counter on Success"""
        if (result := self.call(*args, **kwargs)) is not VOID:
            self._counter += 1
            self._total_counter += 1
        return result

    _color: ClassVar[str] = "bold steel_blue1"  # LATER: global color strategy

    @property
    def color(self) -> str:  # LATER: global color strategy
        return self._color

    @color.setter
    def color(self, color: str, /) -> None:  # LATER: global color strategy
        type(self)._color = color

    def __str__(self) -> str:
        name: str = type(self).__name__
        is_ready: str = "👍️" if self.is_ready else "👎️"
        _in, _out = self.type_args.sig()
        _typearg = f"{_in} -> {_out}"
        _source = self.type_args.params.source
        return f"{name}[{is_ready}({self._value}) | {_typearg} via {_source}]"

    def __repr__(self) -> str:
        _d = {
            "func": getattr(self._func, "__name__", repr(self._func)),
            "default": repr(self._default),
            "prefer": self._prefer,
            "counter": f"{self._counter}/{self._total_counter}",
            "type_args": self.type_args,
        }
        return f"{self}({', '.join(f'{k}={v}' for k, v in _d.items())})"

    def __rich__(self) -> str:
        # LATER: apply port.color.Color or brick.color.Colors
        _orange = "orange_red1"
        _name = _c(type(self).__name__, self.color)
        _is_ready = _c("👍️", "green") if self.is_ready else _c("👎️", _orange)
        _value = _c(self._value, _orange if self._value is VOID else "cyan")
        _in, _out = self.type_args.sig()
        _typearg = f"{_c(_in, 'steel_blue1')} -> {_c(_out, 'green')}"
        _source = _c(self.type_args.params.source, "steel_blue1")
        return f"{_name}[{_is_ready}({_value}) | {_typearg} via {_source}]"


def is_nullary(func: MayNot[_T.Call], /) -> bool:
    """Is this Function callable without any Input?"""
    if func is None:
        return False
    try:
        _params = signature(func).parameters.values()
    except TypeError, ValueError:
        return False
    return not any(
        param.kind
        in (Parameter.POSITIONAL_ONLY, Parameter.POSITIONAL_OR_KEYWORD)
        and param.default is Parameter.empty
        for param in _params
    )


class LoaderInputs(metaclass=_LockedClsMeta):
    """Collect the Loader Type Definitions and Inputs"""

    type Loading[**P, T] = Loader[P, T] | Func[P, T]
    type Preference = Literal["func", "default"]

    class Func[**P, Target](_t.Protocol):
        def __call__(self, *args: P.args, **kwargs: P.kwargs) -> Target:
            """Define the Typed and Parametrized Call of the Loader"""

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class Extras[T](TypedDict, total=False):  # NEXT: close??
        default: MayBe[T]
        prefer: LoaderInputs.Preference

    class _Loader[**P, T](TypedDict, total=False):
        loader: Loader[P, T] | LoaderInputs.Loading[P, T]

    class Loaded[**P, T](_Loader[P, T], Extras):
        """Extend the Base with the Loader Cls itself"""


_LI = LoaderInputs
