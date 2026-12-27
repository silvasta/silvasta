"""
TypeArg Extraction

                     DependencyLevel.sstcore.port.structures[0.3:0]
"""

__all__: list[str] = [
    "TypeParamTypes",
    "is_type_param",
    "is_concrete_type",
    "Sourced",
    "ResultSource",
    "ParamSource",
    "resolve_type_args",
    "TypeArg",
]


import typing as _t
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum, auto
from inspect import Parameter, Signature, signature
from typing import Any, Generic, NamedTuple, ParamSpec, Self, TypeIs, TypeVar

from ...empty import VOID, MayNot
from ..format import _fmt

type TypeParamTypes = TypeVar | ParamSpec | _t.TypeVarTuple


def is_empty(target: object, /) -> bool:
    return target is VOID or target is Ellipsis


def is_type_param(target: object, /) -> TypeIs[TypeParamTypes]:
    return isinstance(target, TypeParamTypes.__value__)


def is_concrete_type(target: object, /) -> bool:
    if is_empty(target) or is_type_param(target):
        return False
    if isinstance(target, (tuple, list)):
        return all(is_concrete_type(item) for item in target)
    return True


class Sourced[S: StrEnum](NamedTuple):
    """Capture a Value that has a predefined Source"""

    value: Any
    source: S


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
        if is_concrete_type(gen_value):
            return Sourced(gen_value, cls.GENERIC)
        if is_concrete_type(func_return):
            return Sourced(func_return, cls.FUNC)
        if default_type is not VOID:
            return Sourced(default_type, cls.DEFAULT)
        if is_type_param(gen_value):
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


_SKIP_ORIGINS = (Generic, _t.Protocol)


def resolve_type_args(target: object, *, origin: MayNot[type] = None) -> dict:
    """
    Walk __orig_class__ and __orig_bases__ across the MRO to resolve type

    parameters for `origin` (or `target`'s own class if `origin` is None).
    """
    target_cls = target if isinstance(target, type) else type(target)
    wanted = origin or target_cls

    env: dict[Any, Any] = {}
    matched: MayNot[dict[Any, Any]] = None

    def visit(alias: Any) -> None:
        nonlocal matched
        owner = _t.get_origin(alias)
        if not isinstance(owner, type) or owner in _SKIP_ORIGINS:
            return

        params = tuple(getattr(owner, "__type_params__", ()))
        raw_args = tuple(_substitute(a, env) for a in _t.get_args(alias))
        aligned = _align_args(params, raw_args)
        if len(params) != len(aligned):
            return

        mapping = dict(zip(params, aligned, strict=True))
        if owner is wanted and matched is None:
            matched = mapping

        for param, arg in mapping.items():
            if is_type_param(param) and param not in env:
                env[param] = arg

    if not isinstance(target, type) and (
        orig_cls := getattr(target, "__orig_class__", None)
    ):
        visit(orig_cls)

    for klass in target_cls.__mro__:
        for base in getattr(klass, "__orig_bases__", ()):
            visit(base)

    return matched or {}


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


def _align_args(
    params: tuple[Any, ...], args: tuple[Any, ...]
) -> tuple[Any, ...]:
    """Pack variadic args when a single ParamSpec or TypeVarTuple is present."""
    variadic = [
        i
        for i, p in enumerate(params)
        if isinstance(p, (ParamSpec, _t.TypeVarTuple))
    ]
    if len(variadic) != 1:
        return args

    idx = variadic[0]
    tail = len(params) - idx - 1
    if len(args) < idx + tail:
        return args

    mid = args[idx : len(args) - tail if tail else len(args)]
    first = mid[0] if len(mid) == 1 else None

    if isinstance(params[idx], ParamSpec) and (
        first is Ellipsis
        or getattr(_t.get_origin(first), "__name__", None) == "Concatenate"
    ):
        packed: Any = first
    elif len(mid) == 1 and isinstance(mid[0], (tuple, list)):
        packed = mid[0]
    else:
        packed = mid

    return args[:idx] + (packed,) + (args[-tail:] if tail else ())


def _substitute(arg: Any, env: Mapping[Any, Any]) -> Any:
    if not env:
        return arg
    if is_type_param(arg):
        return env.get(arg, arg)
    if isinstance(arg, (tuple, list)):
        return type(arg)(_substitute(item, env) for item in arg)

    owner, raw = _t.get_origin(arg), _t.get_args(arg)
    if owner is None or not raw:
        return arg

    updated = tuple(_substitute(item, env) for item in raw)
    if updated == raw:
        return arg
    try:
        return owner[updated[0]] if len(updated) == 1 else owner[updated]
    except TypeError:
        return arg


#  LINE: -- resolve -- -- - -- -- - -- -- - -- -- - -- -- - -- --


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


def _resolve_func_input(target: object, func: Any) -> MayNot[Callable]:
    if func is not VOID:
        return func if callable(func) else None
    if hasattr(target, "_func"):
        call: object = target._func
        return call if callable(call) else None
    if callable(target) and not isinstance(target, type):
        return target


def _map_param(param: Parameter) -> Any:
    return Any if param.annotation is Signature.empty else param.annotation


def _map_return(returned, /) -> Any:
    return VOID if returned is Signature.empty else returned


def _inspect_callable(func: Callable[..., Any]) -> tuple[Any, Any]:
    try:
        sig = signature(func)
    except TypeError, ValueError:
        return VOID, VOID
    try:
        hints = _t.get_type_hints(func)
    except NameError, TypeError, ValueError:
        hints = {}

    returned = _map_return(hints.get("return", sig.return_annotation))
    params = tuple(
        hints.get(name, _map_param(param))
        for name, param in sig.parameters.items()
    )
    return params, returned


#  LINE: -- Main -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@dataclass(frozen=True, slots=True)
class TypeArg:
    result: Sourced[ResultSource]
    params: Sourced[ParamSource]
    func_return: Any = VOID
    default_type: Any = VOID

    def render(self) -> str:
        shown: str = _fmt.types(self.result.value)
        # LATER: (forward) formatting
        return f"{_fmt.params(self.params.value)} -> {shown}"

    def sig(self) -> tuple[str, str]:
        return _fmt.params(self.params.value), _fmt.types(self.result.value)

    def summary(self) -> str:
        return f"{self.render()} via {self.params.source}"

    def extras(self) -> str:
        parts: list[str] = []
        if self.func_return is not VOID:
            parts.append(f"func={_fmt.types(self.func_return)}")
        if self.default_type is not VOID:
            parts.append(f"default={_fmt.types(self.default_type)}")
        return ", ".join(parts) or "-"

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
        resolved: dict[Any, Any] = resolve_type_args(target, origin=origin)
        gen_params, gen_value = _split_resolved_args(resolved)
        func_params, func_return = _resolve_func(target, func)
        default_type = _resolve_default(target, default)
        return cls(
            result=ResultSource.pick(gen_value, func_return, default_type),
            params=ParamSource.pick(gen_params, func_params),
            func_return=func_return,
            default_type=default_type,
        )
