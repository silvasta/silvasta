"""
Collect TypeArgs Helper for tupled and flow

- Extend below with SigParam utils
"""

__all__: list[str] = [
    "resolve_type_args",
    "resolve_type_hints",
    "resolve_type_env",
    "substitute_type_args",
    "safe_type_hints",
    #
    "safe_sig",
]


import functools
import operator
import types
import typing as _t
from collections.abc import Mapping
from inspect import Signature, signature
from typing import Any, Generic, ParamSpec

from ..zero import _T, VOID, May, MayBe, is_


def _is_empty(target: object, /) -> bool:
    # MOVE: port.zero, resolve none,empty,ellipsis,void,missing first
    return target is VOID or target is Ellipsis


#  LINE: -- SigParam -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@_t.overload
def safe_sig(func: _T.Call | object) -> MayBe[Signature]: ...
@_t.overload
def safe_sig[T](func: _T.Call | object, default: T) -> Signature | T: ...
def safe_sig(func: _T.Call | object, default: MayBe = VOID) -> MayBe[Signature]:
    """Safely extract Signature or provide VOID or custom default"""
    try:
        if callable(func):
            return signature(func)
    except TypeError, ValueError:
        ...
    return default


#  LINE: -- TypeParam -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def safe_type_hints(func: _T.Call | object) -> _T.StrDict:
    """Safely extract TypeHints or provide {empty dict}"""
    try:
        return _t.get_type_hints(func)
    except NameError, TypeError, ValueError:
        return {}


# AI_QUESTION: Difference of Type/Sig
# - both have a lot of similarities and even similar pipelines, still they differ
# - most simple: typing.get_type_hints|* -> TypeParam, inspect.Parameter|* -> Sig
# - is there any smart smart separation of both?


def resolve_type_args(
    target: object, *, origin: May[type] = None
) -> dict[_T.TypeParam, Any]:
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


def resolve_type_env(target: object, /) -> dict[_T.TypeParam, Any]:
    """Walk __orig_class__ and __orig_bases__ across MRO to build the full TypeParam -> arg env."""
    target_cls = target if isinstance(target, type) else type(target)
    env: dict[_T.TypeParam, Any] = {}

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
    # AI_QUESTION: how long is __parameters__ outdated / legacy?
    # - I use Py3.15 and the library is >= Py3.14
    return tuple(
        getattr(owner, "__type_params__", ())
        or getattr(owner, "__parameters__", ())
    )


def substitute_type_args(arg: Any, env: Mapping[Any, Any], /) -> Any:
    if not env:
        return arg
    if is_.type_param(arg):
        return env.get(arg, arg)
    if isinstance(arg, (tuple, list)):
        return type(arg)(substitute_type_args(item, env) for item in arg)

    # TODO: better chain, like more readable, maybe split
    _owner, _raw = _t.get_origin(arg), _t.get_args(arg)
    if _owner is None or not _raw:
        return arg

    _updated = tuple(substitute_type_args(item, env) for item in _raw)
    if _updated == _raw:
        return arg

    if _owner is types.UnionType:
        return functools.reduce(operator.or_, _updated)
    try:
        return _owner[_updated[0]] if len(_updated) == 1 else _owner[_updated]
    except TypeError:
        return arg
