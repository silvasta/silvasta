"""
Leaf Annotation, Generic Type-Param, and Signature Algebra

Single controlled gateway over annotationlib, typing, and inspect.

                  DependencyLevel.sstcore.port.labor.essentials[0.1.0:0]
"""

__all__: list[str] = [
    "QUALIFIERS",
    "unwrap_qualifiers",
    #
    "resolve_type_env",
    "resolve_type_args",
    "substitute_type_args",
    "resolve_type_hints",
    # Signature extraction
    "safe_sig",
    "inspect_callable_types",
]

import functools
import operator
import types
import typing as _t
from collections.abc import Callable, Mapping
from inspect import Signature
from typing import Any, Generic, ParamSpec

import typing_extensions as _te

from ...zero import _T, VOID, May, MayBe, is_
from ...zero.safe import get_type_params, safe_sig, safe_type_hints

_SKIP_ORIGINS: tuple[type, ...] = (Generic, _t.Protocol)


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


QUALIFIERS: tuple[Any, ...] = (
    _t.Required,
    _t.NotRequired,
    _t.ReadOnly,
    _te.Required,
    _te.NotRequired,
    _te.ReadOnly,
)


def unwrap_qualifiers(annot: Any, /) -> Any:  # IMPORTANT: safe??
    """Strip Required / NotRequired / ReadOnly wrappers from an annotation."""
    while _t.get_origin(annot) in QUALIFIERS:
        args = _t.get_args(annot)
        if not args:
            break
        annot = args[0]
    return annot


def resolve_type_env(target: object, /) -> dict[_T.TypeParam, Any]:
    """Walk __orig_class__ and __orig_bases__ to map TypeParam -> arg."""
    target_cls = target if isinstance(target, type) else type(target)
    env: dict[_T.TypeParam, Any] = {}

    def visit(alias: Any) -> None:
        owner = _t.get_origin(alias)
        if not isinstance(owner, type) or owner in _SKIP_ORIGINS:
            return

        params = get_type_params(owner)
        raw_args = tuple(
            substitute_type_args(a, env) for a in _t.get_args(alias)
        )
        aligned = _align_args(params, raw_args)
        if len(params) != len(aligned):
            return

        for param, arg in zip(params, aligned, strict=True):
            if is_.type_param(param) and param not in env:
                env[param] = arg

    if not isinstance(target, type) and (
        orig_cls := getattr(target, "__orig_class__", None)
    ):
        visit(orig_cls)

    for klass in target_cls.__mro__:
        for base in getattr(klass, "__orig_bases__", ()):
            visit(base)

    return env


def resolve_type_args(
    target: object, *, origin: May[type] = None
) -> dict[_T.TypeParam, Any]:
    """Resolve type params declared on `origin` (or `target`'s class)."""
    target_cls = target if isinstance(target, type) else type(target)
    wanted = origin or target_cls
    env = resolve_type_env(target)
    return {
        param: env[param] for param in get_type_params(wanted) if param in env
    }


def resolve_type_hints(cls: type, /) -> _T.StrDict:
    """Collect type hints on `cls` with inherited generic bases substituted."""
    hints = safe_type_hints(cls)
    if not (env := resolve_type_env(cls)):
        return hints
    return {key: substitute_type_args(hint, env) for key, hint in hints.items()}


def substitute_type_args(arg: Any, env: Mapping[Any, Any], /) -> Any:
    """Recursively substitute bound TypeParams inside a type expression."""
    if not env:
        return arg
    if is_.type_param(arg):
        return env.get(arg, arg)
    if isinstance(arg, (tuple, list)):
        return type(arg)(substitute_type_args(item, env) for item in arg)

    owner, raw = _t.get_origin(arg), _t.get_args(arg)
    if owner is None or not raw:
        return arg

    updated = tuple(substitute_type_args(item, env) for item in raw)
    if updated == raw:
        return arg

    if owner is types.UnionType:
        return functools.reduce(operator.or_, updated)
    try:
        return owner[updated[0]] if len(updated) == 1 else owner[updated]
    except TypeError:
        return arg


def _align_args(
    params: tuple[Any, ...], args: tuple[Any, ...]
) -> tuple[Any, ...]:
    """Pack variadic args when a single ParamSpec or TypeVarTuple exists."""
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


#  LINE: -- Signature Extraction -- -- - -- -- - -- -- - -- -- - -- -- - --


def inspect_callable_types(
    func: Callable[..., Any], /
) -> tuple[MayBe[tuple[Any, ...]], Any]:
    """Extract (param_types, return_type), leaving missing annotations VOID."""
    if (sig := safe_sig(func)) is VOID:
        return VOID, VOID

    hints: _T.StrDict = safe_type_hints(func)
    raw_ret: Any = hints.get("return", sig.return_annotation)
    returned: Any = VOID if raw_ret is Signature.empty else raw_ret
    params: tuple[Any, ...] = tuple(
        VOID
        if (ann := hints.get(name, param.annotation)) is Signature.empty
        else ann
        for name, param in sig.parameters.items()
    )
    return params, returned
