"""
Collect TypeArgs Helper for tupled and flow

-
"""

__all__: list[str] = [
    "TypeParamTypes",
    "is_type_param",
    "is_concrete_type",
    "resolve_type_args",
    "resolve_type_hints",
    "resolve_type_env",
    "substitute_type_args",
]


import functools
import operator
import types
import typing as _t
from collections.abc import Mapping
from typing import Any, Generic, ParamSpec, TypeIs, TypeVar

from ..empty import VOID, MayNot

type TypeParamTypes = TypeVar | ParamSpec | _t.TypeVarTuple


def is_type_param(target: object, /) -> TypeIs[TypeParamTypes]:
    return isinstance(target, TypeParamTypes.__value__)


def _is_empty(target: object, /) -> bool:
    return target is VOID or target is Ellipsis


def is_concrete_type(target: object, /) -> bool:
    if _is_empty(target) or is_type_param(target):
        return False
    if isinstance(target, (tuple, list)):
        return all(is_concrete_type(item) for item in target)
    return True


def resolve_type_args(
    target: object, *, origin: MayNot[type] = None
) -> dict[TypeParamTypes, Any]:
    """Resolve type parameters specifically declared on `origin` (or `target`'s class)."""
    target_cls = target if isinstance(target, type) else type(target)
    wanted = origin or target_cls
    env = resolve_type_env(target)
    return {
        param: env[param] for param in _get_type_params(wanted) if param in env
    }


def resolve_type_hints(cls: type, /) -> dict[str, Any]:
    """Collect type hints on `cls` with all inherited generic bases substituted."""
    hints = _t.get_type_hints(cls)
    if not (env := resolve_type_env(cls)):
        return hints
    return {key: substitute_type_args(hint, env) for key, hint in hints.items()}


def resolve_schema_hints(cls: type[Any]) -> dict[str, Any]:
    """Resolve annotations and substitute TypeVars across parameterized generic bases."""
    hints: dict[str, Any] = dict(resolve_type_hints(cls))
    type_map: dict[Any, Any] = {}
    for base in getattr(cls, "__mro__", ()):
        for orig in getattr(base, "__orig_bases__", ()):
            origin: Any = _t.get_origin(orig)
            tparams: tuple[Any, ...] = getattr(
                origin, "__type_params__", ()
            ) or getattr(origin, "__parameters__", ())
            for param, arg in zip(tparams, _t.get_args(orig), strict=False):
                type_map[param] = type_map.get(arg, arg)
    return {name: type_map.get(ann, ann) for name, ann in hints.items()}


_SKIP_ORIGINS = (Generic, _t.Protocol)


def resolve_type_env(target: object, /) -> dict[TypeParamTypes, Any]:
    """Walk __orig_class__ and __orig_bases__ across MRO to build the full TypeParam -> arg env."""
    target_cls = target if isinstance(target, type) else type(target)
    env: dict[TypeParamTypes, Any] = {}

    def visit(alias: Any) -> None:
        owner = _t.get_origin(alias)
        if not isinstance(owner, type) or owner in _SKIP_ORIGINS:
            return

        params = _get_type_params(owner)
        raw_args = tuple(
            substitute_type_args(a, env) for a in _t.get_args(alias)
        )
        aligned = _align_args(params, raw_args)
        if len(params) != len(aligned):
            return

        for param, arg in zip(params, aligned, strict=True):
            if is_type_param(param) and param not in env:
                env[param] = arg

    if not isinstance(target, type) and (
        orig_cls := getattr(target, "__orig_class__", None)
    ):
        visit(orig_cls)

    for klass in target_cls.__mro__:
        for base in getattr(klass, "__orig_bases__", ()):
            visit(base)

    return env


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


def _get_type_params(owner: type, /) -> tuple[Any, ...]:
    # Supports both PEP 695 (__type_params__) and legacy Generic[T] (__parameters__)
    return tuple(
        getattr(owner, "__type_params__", ())
        or getattr(owner, "__parameters__", ())
    )


def substitute_type_args(arg: Any, env: Mapping[Any, Any], /) -> Any:
    if not env:
        return arg
    if is_type_param(arg):
        return env.get(arg, arg)
    if isinstance(arg, (tuple, list)):
        return type(arg)(substitute_type_args(item, env) for item in arg)

    owner, raw = _t.get_origin(arg), _t.get_args(arg)
    if owner is None or not raw:
        return arg

    updated = tuple(substitute_type_args(item, env) for item in raw)
    if updated == raw:
        return arg

    # Fix: PEP 604 `X | Y` has origin `types.UnionType`, which is not subscriptable
    if owner is types.UnionType:
        return functools.reduce(operator.or_, updated)
    try:
        return owner[updated[0]] if len(updated) == 1 else owner[updated]
    except TypeError:
        return arg
