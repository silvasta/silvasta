"""
Apply Simple and Safe Type Operations

-

"""

__all__: list[str] = [
    # Predicates, protocols & qualifiers
    "NO_EXTRA_ITEMS",
    "typeddict_extra_items",
    "safe_type_repr",
    # Annotation & generic resolution
    "read_annotations",
    "safe_type_hints",
    "get_type_params",
    #
    "safe_sig",
]
import inspect as _inspect
import typing as _t
from annotationlib import Format, ForwardRef, get_annotations, type_repr
from inspect import Parameter, Signature
from typing import Any

import typing_extensions as _te

from . import _announce as def_
from ._nonething import VOID, MayBe
from ._typecheck import (
    _noextra,  # NEXT: dependency direction
    without_extra_items,
)
from ._types import Types

_NEXT = _noextra  # NEXT: this might be typeddict_extra_items


# NEXT: compare with _typecheck, most likely: delete this here
_NO_EXTRA_FALLBACK: object = object()
NO_EXTRA_ITEMS: Any = getattr(
    _t, "NoExtraItems", getattr(_te, "NoExtraItems", _NO_EXTRA_FALLBACK)
)


# NEXT: compare with _typecheck, most likely: delete this here
def typeddict_extra_items(tdcls: def_.NamedDict, /) -> Any:
    """Safely read PEP 728 __extra_items__ (NO_EXTRA_ITEMS if unset)."""
    raw: Any = getattr(tdcls, "__extra_items__", NO_EXTRA_ITEMS)
    return NO_EXTRA_ITEMS if without_extra_items(raw) else raw


def safe_type_repr(annot: Any, /) -> str:
    """Render any type expression or ForwardRef safely for formatters."""
    if annot is VOID or annot is Parameter.empty:
        return "?"
    if annot is Ellipsis:
        return "..."
    if isinstance(annot, ForwardRef):
        return annot.__forward_arg__
    return type_repr(annot)


def _raw_annotations(target: object, fmt: Format, /) -> Types.StrDict:
    try:
        return dict(get_annotations(target, format=fmt))
    except AttributeError, TypeError, ValueError:
        return {}


def safe_type_hints(
    target: object,
    /,
    *,
    include_extras: bool = False,
) -> Types.StrDict:
    """Resolve type hints, falling back to FORWARDREF on unresolved names."""
    try:
        return _t.get_type_hints(target, include_extras=include_extras)
    except NameError, TypeError, ValueError:
        return read_annotations(
            target,
            fmt=Format.FORWARDREF,
            mro=isinstance(target, type),
        )


# CHECK: decide zero|labor
def read_annotations(
    target: object,
    /,
    *,
    fmt: Format = Format.FORWARDREF,
    mro: bool = False,
) -> Types.StrDict:
    """Read annotations via annotationlib without failing on ForwardRefs."""
    if mro and isinstance(target, type):
        merged: Types.StrDict = {}
        for base in reversed(target.__mro__):
            merged.update(_raw_annotations(base, fmt))
        return merged
    return _raw_annotations(target, fmt)


def get_type_params(owner: type, /) -> tuple[Any, ...]:
    """Return PEP 695 __type_params__ with legacy Generic __parameters__."""
    return tuple(
        getattr(owner, "__type_params__", ())
        or getattr(owner, "__parameters__", ())
    )


#  LINE: -- Signature -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@_t.overload
def safe_sig(func: Types.Call | object) -> MayBe[Signature]: ...
@_t.overload
def safe_sig[T](func: Types.Call | object, default: T) -> Signature | T: ...
def safe_sig(
    func: Types.Call | object, default: MayBe = VOID
) -> MayBe[Signature]:
    """Extract Signature with FORWARDREF annotations or return default."""
    try:
        if callable(func):
            return _inspect.signature(func, annotation_format=Format.FORWARDREF)
    except TypeError, ValueError:
        ...
    return default
