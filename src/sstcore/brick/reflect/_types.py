"""
Type Detection

-
"""

__all__: list[str] = [
    # LATER: check if they should be exposed here as well
    "is_type",
    "is_metaclass",
    "is_tuple",
    "is_untyped",
    "is_subtype",
    # unwrapping / flattening
    "unwrap",
    "split",
    "resolve",
    "normalize",
    # relations
    "overlap",
]


import inspect as _inspect
import typing as _typing
from functools import cache as _cache
from types import UnionType as _UnionType
from typing import Any as _Any

from ...port import empty as _e
from ...port._types import Types as _T  # noqa:N814


def is_type(target: object, /) -> _typing.TypeIs[type]:
    """Is the Target a Type / Class?"""
    return isinstance(target, type)


def is_metaclass(target: object, /) -> _typing.TypeIs[type[type]]:
    """Is the Target a MetaClass?"""
    return isinstance(target, type) and issubclass(target, type)


def is_tuple(  # LATER: namedtuple (already exists, find)
    target: object, length: _e.MayNot[int] = None, /
) -> _typing.TypeGuard[tuple]:
    """Is the Target (derived from) Tuple? Ensure Runtime Length!"""
    return isinstance(target, tuple) and (
        length is None or len(target) == length
    )


def is_untyped(target: object, /) -> bool:
    """Is the Target not Typed at all? (Any,VOID,_empty)"""
    return target is _Any or target is _e.VOID or target is _inspect._empty


def is_subtype(sub: object, sup: object, /) -> bool:
    """Best-effort runtime subtype check supporting unions, None, and generics."""
    _sub: object = unwrap(sub, none=True)
    _sup: object = unwrap(sup, none=True)
    return (
        result
        if (result := _simple_check(_sub, _sup)) is not None
        else member_match
        if (member_match := _member_check(_sub, _sup)) is not None
        else origin_match
        if (origin_match := _origin_check(_sub, _sup)) is not None
        else False
    )


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def unwrap(
    tp: object,
    /,
    *,
    aliases: bool = True,
    annotated: bool = True,
    origin: bool = False,
    none: bool = False,
) -> object:
    """Peel TypeAliasType and Annotated wrappers from a type expression."""
    while True:
        if aliases and isinstance(tp, _typing.TypeAliasType):
            tp = tp.__value__
        elif annotated and _typing.get_origin(tp) is _typing.Annotated:
            tp = _typing.get_args(tp)[0]
        else:
            break
    if origin:
        tp = _typing.get_origin(tp) or tp
    if none and tp is None:
        return type(None)
    return tp


def split(
    tp: object, /, *, recursive: bool = True, raw: bool = False
) -> _T.Tuple:
    """Split a union expression into a tuple of its member types."""
    target: object = tp if raw else unwrap(tp)
    origin: object = _typing.get_origin(target)
    if origin is _typing.Union or origin is _UnionType:
        args: _T.Tuple = _typing.get_args(target)
        if not recursive:
            return args
        return tuple(
            member
            for arg in args
            for member in split(arg, recursive=True, raw=raw)
        )
    return (target,)


def resolve(tp: object, /) -> _T.Tuple[type]:
    """Flatten a type expression into runtime-checkable classes (for isinstance)."""
    cleaned: object = unwrap(tp)
    try:
        hash(cleaned)
    except TypeError:
        return _resolve(cleaned)
    return _resolve_cached(cleaned)


@_cache
def _resolve_cached(tp: object, /) -> _T.Tuple[type]:
    return _resolve(tp)


def _resolve(tp: object, /) -> _T.Tuple[type]:
    results: list[type] = []
    for member in split(tp):
        member = unwrap(member, none=True)
        if isinstance(member, _typing.TypeVar):
            if member.__default__ is not _typing.NoDefault:
                results.extend(_resolve(member.__default__))
            elif member.__bound__ is not None:
                results.extend(_resolve(member.__bound__))
            elif member.__constraints__:
                for constraint in member.__constraints__:
                    results.extend(_resolve(constraint))
            else:
                raise TypeError(
                    f"Cannot resolve runtime type from unconstrained TypeVar {member!r}"
                )
        elif is_type(
            resolved := unwrap(
                member, aliases=False, annotated=False, origin=True
            )
        ):
            results.append(resolved)
        else:
            raise TypeError(f"Cannot resolve runtime type from {member!r}")
    return tuple(results)


def normalize(tp: object, /) -> object:
    """Normalize generic/ParamSpec annotations for signature comparison."""
    if isinstance(tp, (_typing.ParamSpecArgs, _typing.ParamSpecKwargs)):
        return _e.VOID
    if isinstance(tp, _typing.TypeVar):
        if tp.__bound__ is None and not tp.__constraints__:
            return _e.VOID
        return tp.__bound__ or tp
    origin: object = _typing.get_origin(tp)
    if origin is _typing.Union or origin is _UnionType:
        args: _T.Tuple = tuple(normalize(a) for a in _typing.get_args(tp))
        if _e.VOID in args:
            return _e.VOID
    return tp


def overlap(target1: object, target2: object, /) -> bool:
    """Is at least one target untyped or overlapping by subtype with the other?"""
    return (is_untyped(target1) or is_untyped(target2)) or any(
        is_subtype(a, b) or is_subtype(b, a)
        for a in split(target1)
        for b in split(target2)
    )


def _simple_check(sub, sup) -> _e.MayNot:
    return (
        True
        if sub == sup or is_untyped(sup)
        else False
        if is_untyped(sub)
        else None
    )


def _member_check(sub_type: object, sup_type: object, /) -> _e.MayNot[bool]:
    subs: _T.Tuple = split(sub_type)
    sups: _T.Tuple = split(sup_type)
    return (
        all(any(is_subtype(sub, sup) for sup in sups) for sub in subs)
        if (len(subs) > 1 or len(sups) > 1)
        else None
    )


def _origin_check(sub: object, sup: object) -> _e.MayNot[bool]:
    sub_origin: object = _typing.get_origin(sub) or sub
    sup_origin: object = _typing.get_origin(sup) or sup

    if not (is_type(sub_origin) and is_type(sup_origin)):
        return None

    if (_cls_result := _match_subclass(sub_origin, sup_origin)) is not None:
        return _cls_result

    if not (sup_args := _typing.get_args(sup)):
        return True

    if not (sub_args := _typing.get_args(sub)):
        return False

    if (_tuple_result := _match_tuple(sup_args, sub_args)) is not None:
        return _tuple_result

    if len(sub_args) != len(sup_args):
        return False

    return all(
        is_subtype(sub_arg, sup_arg)
        for sub_arg, sup_arg in zip(sub_args, sup_args, strict=True)
    )


def _match_subclass(sub_origin: type, sup_origin: type) -> _e.MayNot[bool]:
    """Never True: verify subclass relation before inspecting generic args"""
    try:
        return None if issubclass(sub_origin, sup_origin) else False
    except TypeError:
        return False


def _match_tuple(sup_args: object, sub_args: object) -> _e.MayNot[bool]:
    """Check if T_sub and T_sup for tuple[T_*, ...] match"""
    if is_tuple(sub_args) and is_tuple(sup_args, 2) and sup_args[1] is Ellipsis:
        if len(sub_args) == 2 and sub_args[1] is Ellipsis:
            return is_subtype(sub_args[0], sup_args[0])
        return all(is_subtype(sub_arg, sup_args[0]) for sub_arg in sub_args)
    return None
