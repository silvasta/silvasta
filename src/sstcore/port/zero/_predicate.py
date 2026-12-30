"""
Pure, Zero-Dependency Predicates and Type Guards

                           DependencyLevel.sstcore.port.zero[0.0:1]
"""

__all__: list[str] = [
    "is_void",
    "is_absent",
    "is_given",
    "is_private",
    "is_dunder",
    "is_definition",
    "TypeParamTypes",
    "is_type_param",
    "is_concrete_type",
]

import inspect
from typing import Any, ParamSpec, TypeIs, TypeVar, TypeVarTuple

from .empty import VOID

#  LINE: -- Sentinel / Presence -- -- - -- -- - -- -- - -- -- - -- --


def is_void(target: object, /) -> TypeIs[VOID]:
    """Is the Target the VOID sentinel?"""
    return target is VOID


def is_absent(target: object, /) -> TypeIs[VOID | None]:
    """Is the Target either VOID or None?"""  # LATER: Ellipsis...?
    return target is VOID or target is None


def is_given[T](target: T | VOID, default: T, /) -> T:  # RENAME: unvoid?
    """Resolve VOID to a concrete fallback without truthiness traps."""
    return default if target is VOID else target


#  LINE: -- Identifiers & Definitions -- -- - -- -- - -- -- - -- --


def is_private(attr: str, /) -> bool:
    return attr.startswith("_")


def is_dunder(attr: str, /) -> bool:
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def is_definition(target: Any, /) -> bool:
    return (
        inspect.isclass(target)
        or inspect.isfunction(target)
        or inspect.ismethod(target)
        or inspect.isbuiltin(target)
    )


#  LINE: -- Type Syntax Inspection -- -- - -- -- - -- -- - -- --

type TypeParamTypes = TypeVar | ParamSpec | TypeVarTuple


def is_type_param(target: object, /) -> TypeIs[TypeParamTypes]:
    return isinstance(target, TypeParamTypes.__value__)


def is_concrete_type(target: object, /) -> bool:
    if target is VOID or target is Ellipsis or is_type_param(target):
        return False
    if isinstance(target, (tuple, list)):
        return all(is_concrete_type(item) for item in target)
    return True
