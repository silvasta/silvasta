"""
TypeArg Extraction

              DependencyLevel.sstcore.port.primitives.flow[0.1.1:0]
"""

__all__: list[str] = [
    "TypeArg",
    "ResultSource",
    "ParamSource",
    "Sourced",
]


import typing as _t
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum, auto
from inspect import Parameter, Signature
from typing import Any, Generic, NamedTuple, ParamSpec, Self

from ..._types import _T
from ...empty import VOID, MayNot
from .. import _zero
from ..format import FormatSpec, _fmt, addfmt


class ResultSource(StrEnum):
    """Define the Sources for the Values of a TypeArg"""

    GENERIC = auto()
    FUNC = auto()
    DEFAULT = auto()
    UNBOUND = auto()
    NONE = auto()

    @classmethod
    def pick(
        cls, gen_value, func_return, default_type
    ) -> Sourced[ResultSource]:
        if _zero.is_concrete_type(gen_value):
            return Sourced(gen_value, cls.GENERIC)
        if _zero.is_concrete_type(func_return):
            return Sourced(func_return, cls.FUNC)
        if default_type is not VOID:
            return Sourced(default_type, cls.DEFAULT)
        if _zero.is_type_param(gen_value):
            return Sourced(gen_value, cls.UNBOUND)
        return Sourced(VOID, cls.NONE)


class ParamSource(StrEnum):
    """Define the Sources for the Params of a TypeArg"""

    GENERIC = auto()
    FUNC = auto()
    UNKNOWN = auto()

    @classmethod
    def pick(cls, gen_params, func_params) -> Sourced[ParamSource]:
        if gen_params is not VOID:
            return Sourced(gen_params, cls.GENERIC)
        if func_params is not VOID:
            return Sourced(func_params, cls.FUNC)
        return Sourced(Ellipsis, cls.UNKNOWN)


class Sourced[S: StrEnum](NamedTuple):
    """Capture a Value that has a predefined Source"""

    value: Any
    source: S


@addfmt(icon="τ", sep=" | ", str_spec="", repr_spec="v")
@dataclass(frozen=True, slots=True)
class TypeArg:
    result: Sourced[ResultSource]
    params: Sourced[ParamSource]
    # IMPORTANT: try to keep VOID as flag against Parameter.empty
    # - avoid VOID object defaults, it should almost never be assigned
    # - in TypeArg and SigArg: use Parameter.empty assignments?
    # - VOID still fine for any intermediate transfer or function default
    # it should just not become a second None against that needs to be guarded everywhere...
    func_return: Any = VOID
    default_type: Any = VOID

    def sig(self) -> tuple[str, str]:
        return _fmt.params(self.params.value), _fmt.types(self.result.value)

    def summary(self) -> str:
        return f"{self.render()} via {self.params.source}"

    def render(self) -> str:
        shown: str = _fmt.types(self.result.value)
        return f"{_fmt.params(self.params.value)} -> {shown}"

    def format_body(self, spec: FormatSpec) -> _T.StrIter:
        yield self.summary() if spec.verbose else self.render()
        if spec.verbose:
            if self.func_return is not VOID:
                yield f"func={_fmt.types(self.func_return)}"
            if self.default_type is not VOID:
                yield f"default={_fmt.types(self.default_type)}"
            yield f"result={self.result.source}"

    @classmethod
    def detect(
        cls,
        target: object,
        /,
        *,
        origin: MayNot[type] = None,
        func: Any = VOID,
        default: Any = VOID,
    ) -> Self:
        """Inspect Type Arguments for a Generic Instance or Cls"""
        resolved: dict = _zero.resolve_type_args(target, origin=origin)
        gen_params, gen_value = _split_resolved_args(resolved)
        func_params, func_return = _resolve_func(target, func)
        default_type = _resolve_default(target, default)
        return cls(
            result=ResultSource.pick(gen_value, func_return, default_type),
            params=ParamSource.pick(gen_params, func_params),
            func_return=func_return,
            default_type=default_type,
        )


def _resolve_default(target, default):
    if default is VOID:
        default = getattr(target, "_default", VOID)
    return default if default is VOID or default is None else type(default)


def _resolve_func(target: object, func: Any) -> tuple[Any, Any]:
    return (
        _inspect_callable(call)
        if (call := _resolve_func_input(target, func))
        else (VOID, VOID)
    )


def _inspect_callable(func: Callable[..., Any]) -> tuple[Any, Any]:
    if (_signature := _zero.safe_sig(func)) is VOID:
        return VOID, VOID

    hints: _T.StrDict = _zero.safe_type_hints(func)
    _return: Any = hints.get("return", _signature.return_annotation)
    returned: Any = _resolve_empty_return(_return)
    params: tuple[Any, ...] = tuple(
        hints.get(name, _resolve_empty_param(param))
        for name, param in _signature.parameters.items()
    )
    return params, returned


def _resolve_func_input(target: object, func: Any) -> MayNot[Callable]:
    if func is not VOID:
        return func if callable(func) else None
    if hasattr(target, "_func"):
        call: object = target._func
        return call if callable(call) else None
    if callable(target) and not isinstance(target, type):
        return target


def _resolve_empty_param(param: Parameter) -> Any:
    return Any if param.annotation is Signature.empty else param.annotation


def _resolve_empty_return(returned, /) -> Any:
    # WARN: VOID was handled here like a regular value...
    # before:
    # return VOID if returned is Signature.empty else returned
    # - it is fine as function return to signalise that absolutely nothing is resolved
    # - marker for failed or missing values, temporary, especially when None is valid value
    return Any if returned is Signature.empty else returned


_SKIP_ORIGINS = (Generic, _t.Protocol)


def _split_resolved_args(resolved: Mapping[Any, Any]) -> tuple[Any, Any]:
    """Extract (params, value) from a resolved type-parameter mapping."""
    if not resolved:
        return VOID, VOID

    items: list[tuple[Any, Any]] = list(resolved.items())
    params: Any = VOID
    value: Any = VOID

    for param, arg in items:
        if isinstance(param, ParamSpec) and params is VOID:
            params: Any = arg
        else:  # last non-ParamSpec type argument wins
            value: Any = arg

    if params is VOID and len(items) == 2:  # Fallback for 2-arg generics
        return items[0][1], items[1][1]  # without a ParamSpec Like[In, Out]

    return params, value
