"""
Callable Signature Inspection

-
"""

__all__: list[str] = [
    "find",
    "params",
    "returns",
    "types",
    # binding
    "unwrap",
    "binding",
    "bind",
    # __signature__ transform
    "project",
]


# NOTE: _private imports due to export as entire module
import functools as _functools
import inspect as _i
import typing as _t
from collections.abc import Callable as _Callable
from types import MethodType as _MethodType
from typing import Any as _Any

from ...port._types import Types as _T  # noqa:N814
from ...port.color import Color as Color
from ...port.empty import VOID as _VOID
from ...port.empty import MayNot as _MayNot
from ...port.inspecting import Binding as _Binding
from ...port.inspecting import InspectParams as _IP  # noqa:N814
from ...port.solid import EnumError as _EnumError
from ...port.structures import TypedKwargs as _TypedKwargs
from . import _typehint

#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_async(call: _Any, /, *, unwrap_target: bool = False) -> bool:
    if unwrap_target:
        call: _Any = unwrap(call, descriptors=True, wrappers=True)
    return _i.iscoroutinefunction(call) or _i.isasyncgenfunction(call)


def is_generator(call: _Any, /, *, unwrap_target: bool = False) -> bool:
    if unwrap_target:
        call: _Any = unwrap(call, descriptors=True, wrappers=True)
    return _i.isgeneratorfunction(call) or _i.isasyncgenfunction(call)


def find(
    func: _Callable, /, *, follow_wrapped: bool = True
) -> _MayNot[_i.Signature]:
    try:
        return _i.signature(func, follow_wrapped=follow_wrapped)
    except TypeError, ValueError:
        return None


def params(
    hints: _MayNot[_T.StrDict], sig: _i.Signature, /, *, default: _Any = _Any
) -> list[_Any]:
    return [
        hints[name]
        if hints is not None and name in hints
        else param.annotation
        if param.annotation is not _i.Signature.empty
        else default
        for name, param in sig.parameters.items()
    ]


def returns(
    hints: _MayNot[_T.StrDict], sig: _i.Signature, /, *, default: _Any = _VOID
) -> _Any:
    return (
        hints["return"]
        if hints is not None and "return" in hints
        else (
            default
            if (returned := sig.return_annotation) is _i.Signature.empty
            else returned
        )
    )


def types(func: _T.Call, /, *, include_extras=True) -> tuple[_Any, _Any]:
    """Extract `(param_types_tuple, return_type)` of `Callable[**P, R]`."""
    if (sig := find(func)) is None:
        return _VOID, _VOID
    hints: _T.StrDict = _typehint.find(func, include_extras=include_extras)
    return tuple(params(hints, sig)), returns(hints, sig)


#  LINE: -- Binding -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def unwrap(
    target: _Any,
    /,
    *,
    descriptors: bool = True,
    bound: bool = False,
    wrappers: bool = False,
) -> _Any:
    """Unwrap (classmethod/staticmethod/property) or __wrapped__"""
    if descriptors:
        match target:
            case staticmethod() | classmethod():
                target: _IP.Bindable = target.__func__
            case property():
                if target.fget is None:
                    raise ValueError(f"Property {target!r} has no getter")
                target: _IP.Bindable = target.fget
    if bound and isinstance(target, _MethodType):
        target: _IP.Bindable = target.__func__
    if wrappers and callable(target):
        target: _IP.Bindable = _i.unwrap(target)
    return target


def bind(
    target: _IP.Bindable,
    owner: object,
    /,
    *,
    kind: _MayNot[_Binding] = None,
) -> _Callable:
    """Bind a callable or descriptor to an owner (instance or class)."""
    resolved: _Binding = kind or binding(target, strict=True)
    match resolved:
        case _Binding.FUNC | _Binding.STATIC:
            return unwrap(target)
        case _Binding.CLASS:
            cls: type = owner if isinstance(owner, type) else type(owner)
            return unwrap(target).__get__(cls, type(cls))
        case _Binding.METHOD:
            if getattr(target, "__self__", None) is not None:
                return target  # ty: ignore
            return target.__get__(owner, type(owner))  # ty: ignore
        case _Binding.PROP:
            return unwrap(target).__get__(owner, type(owner))
    raise _EnumError(resolved, "Failed Dispatch in Match")


@_t.overload
def binding(
    target: object, /, *, in_class: bool = False, strict: _t.Literal[True]
) -> _Binding: ...
@_t.overload
def binding(
    target: object,
    /,
    *,
    in_class: bool = False,
    strict: _t.Literal[False] = False,
) -> _MayNot[_Binding]: ...
def binding(
    target: object, /, *, in_class: bool = False, strict: bool = False
) -> _MayNot[_Binding]:
    """Classify a callable or descriptor into its Binding kind."""
    match target:
        case staticmethod():
            return _Binding.STATIC
        case classmethod():
            return _Binding.CLASS
        case property():
            return _Binding.PROP
        case _ if getattr(target, "__self__", None) is not None:
            return _Binding.METHOD
        case _ if callable(target) and not isinstance(target, type):
            return _Binding.METHOD if in_class else _Binding.FUNC
        case _:
            if not strict:
                return None
            raise _EnumError(_Binding, f"Failed Binding Detection: {target!r}")


#  LINE: -- Unpack -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _wrap_unpacked(
    func: _Callable,
    sig: _i.Signature,
    optional: frozenset[str],
    params: list[_i.Parameter],
    annotations: _T.StrDict,
    /,
) -> _Callable:
    @_functools.wraps(wrapped=func)
    def wrapper(*args: _Any, **kwargs: _Any) -> _Any:
        """Drop synthesized optional TKW keys left at default None"""
        return func(
            *args,
            **{
                name: value
                for name, value in kwargs.items()
                if not (name in optional and value is None)
            },
        )

    wrapper.__signature__ = _i.Signature(  # ty: ignore
        parameters=params,
        return_annotation=sig.return_annotation,
    )
    wrapper.__annotations__ = annotations
    return wrapper


def _kw_param(name: str, default: _Any, annotation: _Any, /) -> _i.Parameter:
    return _i.Parameter(
        name,
        kind=_i.Parameter.KEYWORD_ONLY,
        default=default,
        annotation=annotation,
    )


@_t.overload
def project[F: _Callable[..., _Any]](
    target: F,
    /,
    *,
    include_extras: bool = True,
    defaults: _MayNot[_T.StrMap] = None,
) -> F: ...
@_t.overload
def project[B: _IP.Bindable](
    target: B,
    /,
    *,
    include_extras: bool = True,
    defaults: _MayNot[_T.StrMap] = None,
) -> B: ...
def project(
    target: _IP.Bindable,
    /,
    *,
    include_extras: bool = True,
    defaults: _MayNot[_T.StrMap] = None,
) -> _IP.Bindable:
    """Expand **tkw: Unpack[TypedDict] into __signature__ and __annotations__"""
    match target:
        case staticmethod():
            projected: _T.Call = project(
                target.__func__,
                include_extras=include_extras,
                defaults=defaults,
            )
            return (
                target
                if projected is target.__func__
                else staticmethod(projected)
            )
        # TODO: collaps this a bit
        case classmethod():
            projected: _T.Call = project(
                target.__func__,
                include_extras=include_extras,
                defaults=defaults,
            )
            return (
                target
                if projected is target.__func__
                else classmethod(projected)
            )
        case property():
            return target

    if (sig := find(target())) is None:
        return target

    hints: _T.StrDict = _typehint.find(target, include_extras=include_extras)
    defs: _T.StrMap = defaults or {}
    existing: set[str] = {
        p.name
        for p in sig.parameters.values()
        if p.kind is not _i.Parameter.VAR_KEYWORD
    }
    new_params: list[_i.Parameter] = []
    new_annotations: _T.StrDict = (
        {"return": hints["return"]} if "return" in hints else {}
    )
    optional_none: set[str] = set()
    changed = False

    for param in sig.parameters.values():
        annot: _Any = hints.get(param.name, param.annotation)
        if _typehint.is_tkw(param, annot):
            changed = True
            tkw: _TypedKwargs[_Any] = _TypedKwargs(_t.get_args(annot)[0])
            for expanded in tkw.parameters(defaults=defs, exclude=existing):
                existing.add(expanded.name)
                new_params.append(expanded)
                new_annotations[expanded.name] = expanded.annotation
                if expanded.name in tkw.optional and expanded.name not in defs:
                    optional_none.add(expanded.name)
        else:
            new_params.append(param)
            if param.name in hints:
                new_annotations[param.name] = hints[param.name]

    return (
        _wrap_unpacked(
            target,
            sig,
            frozenset(optional_none),
            new_params,
            new_annotations,
        )
        if changed
        else target
    )
