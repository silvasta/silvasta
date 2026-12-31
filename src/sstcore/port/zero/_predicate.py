"""
Pure, Zero-Dependency Predicates and Type Guards

                           DependencyLevel.sstcore.port.zero[0.0:1]
"""

__all__: list[str] = [
    "void",
    "absent",
    "private",
    "dunder",
    "definition",
    # "TypeParamTypes",#CHECK:
    "type_param",
    "concrete_type",
]

import inspect as _i
import typing as _t
from typing import Any, TypeGuard, TypeIs

from ._empty import VOID, May
from ._types import Types

#  LINE: -- Sentinel / Presence -- -- - -- -- - -- -- - -- -- - -- --


def void(target: object, /) -> TypeIs[VOID]:
    """Is the Target the VOID sentinel?"""
    return target is VOID


def absent(target: object, /) -> TypeIs[VOID | None]:
    """Is the Target either VOID or None?"""  # LATER: Ellipsis...?
    return target is VOID or target is None


#  LINE: -- collections and Types -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def mutable_map(data: object, /) -> TypeGuard[_t.MutableMapping]:
    return isinstance(data, _t.MutableMapping)


#  LINE: -- Identifiers & Definitions -- -- - -- -- - -- -- - -- --


def private(attr: str, /) -> bool:
    return attr.startswith("_")


def dunder(attr: str, /) -> bool:
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def definition(target: Any, /) -> bool:
    # AI: proper short doc?
    return (
        _i.isclass(target)
        or _i.isfunction(target)
        or _i.ismethod(target)
        or _i.isbuiltin(target)
    )


def nullary(func: May[Types.Call], /) -> bool:
    """Is this Function callable without any Input?"""
    if func is None:
        return False
    try:
        _params = _i.signature(func).parameters.values()
    except TypeError, ValueError:
        return False
    return not any(
        param.kind
        in (_i.Parameter.POSITIONAL_ONLY, _i.Parameter.POSITIONAL_OR_KEYWORD)
        and param.default is _i.Parameter.empty
        for param in _params
    )


#  LINE: -- Type Syntax Inspection -- -- - -- -- - -- -- - -- --

# REMOVE: when mount on LockedCls works
type _TypeParamTypes = _t.TypeVar | _t.ParamSpec | _t.TypeVarTuple


def type_param(target: object, /) -> TypeIs[Types.TypeParam]:
    # AI_QUESTION: does this unwrapping work well? any issues for aliases mounted on classes?
    return isinstance(target, Types.TypeParam.__value__)


def concrete_type(target: object, /) -> bool:
    if target is VOID or target is Ellipsis or type_param(target):
        return False
    if isinstance(target, (tuple, list)):
        return all(concrete_type(item) for item in target)
    return True
