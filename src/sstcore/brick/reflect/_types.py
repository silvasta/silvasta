"""
Type Detection

-
"""

__all__: list[str] = [
    "overlap",
    "is_untyped",
    "is_subtype",
]

import inspect as _inspect
import typing as _typing
from typing import Any as _Any

from ...port import empty as _e
from ...port._types import Types as _T  # noqa:N814
from . import _typehint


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


def overlap(target1: object, target2: object, /) -> bool:
    """Is at least one target untyped or subtype of the other?"""
    return (is_untyped(target1) or is_untyped(target2)) or any(
        is_subtype(a, b) or is_subtype(b, a)
        for a in _typehint.unpack_union(target1)
        for b in _typehint.unpack_union(target2)
    )


# NEXT: compare with _typehint.unpack_union, remove redundancies
def strip(tp: object, /) -> object:
    """Extract the pure Type from TypeAliasTypes and Annotated"""
    while isinstance(tp, _typing.TypeAliasType):
        tp: _Any = tp.__value__
    if _typing.get_origin(tp) is _typing.Annotated:
        tp: _Any = _typing.get_args(tp)[0]
    return tp


@_typing.overload
def _normalize_none[T: object](target: None, /) -> type[None]: ...
@_typing.overload
def _normalize_none[T: object](target: T, /) -> T: ...
def _normalize_none[T: object](target: _e.MayNot[T], /) -> T | type[None]:
    """Normalize None Target Type"""
    return type(None) if target is None else target


def is_subtype(sub: object, sup: object, /) -> bool:
    """Best-effort runtime subtype check supporting unions, None, and generics."""
    _sub, _sup = _normalize_none(strip(sub)), _normalize_none(strip(sup))
    return (
        result
        if (result := _simple_check(_sub, _sup)) is not None
        else member_match
        if (member_match := _member_check(_sub, _sup)) is not None
        else origin_match
        if (origin_match := _origin_check(_sub, _sup)) is not None
        else False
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
    subs: _T.Tuple = _typehint.unpack_union(sub_type)  # LATER: _typehint.unwrap
    sups: _T.Tuple = _typehint.unpack_union(sup_type)  # LATER: _typehint.unwrap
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


def _decide_later_origin_check(sub: object, sup: object) -> _e.MayNot[bool]:
    sub_origin: object = _typing.get_origin(sub) or sub
    sup_origin: object = _typing.get_origin(sup) or sup
    return (
        None
        if not (is_type(sub_origin) and is_type(sup_origin))
        else _cls_result
        if (_cls_result := _match_subclass(sub_origin, sup_origin)) is not None
        else True
        if not (sup_args := _typing.get_args(sup))
        else False
        if not (sub_args := _typing.get_args(sub))
        else _tuple_result
        if (_tuple_result := _match_tuple(sup_args, sub_args)) is not None
        else False
        if len(sub_args) != len(sup_args)
        else all(
            is_subtype(sub_arg, sup_arg)
            for sub_arg, sup_arg in zip(sub_args, sup_args, strict=True)
        )
    )


def _match_subclass(sub_origin: type, sup_origin: type) -> _e.MayNot[bool]:
    """Never True: check if subclass inspection can go on"""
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
