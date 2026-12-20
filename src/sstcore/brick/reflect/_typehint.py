"""
Type Hint Detection

-
"""
# RENAME: reflect.hint?

__all__: list[str] = [
    "find",
    "iter",
    "unpack",
]

import inspect as _inspect
import typing as _t

import typing_extensions as _te

from ...port._types import Types as _T  # noqa:N814
from ...port.structures import is_typed_dict
from . import _types

_UNPACKS = (_t.Unpack, _te.Unpack)
_REQ_QUALIFIERS = (_t.Required, _t.NotRequired, _te.Required, _te.NotRequired)


def is_tkw(param: _inspect.Parameter, hint: _t.Any, /) -> bool:
    """Is the Parameter **tkw: Unpack[TypedKwarg] ?"""
    return (
        param.kind is _inspect.Parameter.VAR_KEYWORD
        and _t.get_origin(hint) in _UNPACKS
        and bool(args := _t.get_args(hint))
        and is_typed_dict(args[0])
    )


def is_caller(target: object, /) -> bool:
    """Is it a Callable (non-type) object?"""
    return (
        callable(target)
        and not isinstance(target, type)
        and not _inspect.isroutine(target)
    )


def find(target: object, /, *, include_extras: bool) -> _T.StrDict:
    """Safely get the Type Hints from the Target"""
    try:
        return _t.get_type_hints(target, include_extras=include_extras)
    except NameError, TypeError, ValueError:
        return dict(getattr(target, "__annotations__", {}))


def extract(
    target: object,
    /,
    *,
    include_extras: bool = True,
    unwrap_aliases: bool = False,
    include_return: bool = True,
) -> _T.StrDict:
    """Extract type hints from a callable, class, or generic alias."""

    resolved: _t.Any = _t.get_origin(target) or target
    if is_caller(resolved):
        resolved: _T.Call = resolved.__call__

    hints: _T.StrDict = find(resolved, include_extras=include_extras)
    if not include_return:
        hints.pop("return", None)

    if unwrap_aliases:
        hints: _T.StrDict = {
            name: _types.unwrap(hint, annotated=False)
            for name, hint in hints.items()
        }
    return hints


def unpack(
    td: type, /, *, include_extras: bool = True, unwrap_required: bool = True
) -> _t.Iterator[tuple[str, _t.Any, bool]]:
    """Yield `(name, hint, is_required)` for each field of a TypedDict."""
    required: frozenset[str] = getattr(td, "__required_keys__", frozenset())
    hints: _T.StrDict = extract(
        td, include_extras=include_extras, include_return=False
    )
    for name, hint in hints.items():
        if unwrap_required and _t.get_origin(hint) in _REQ_QUALIFIERS:
            hint = _t.get_args(hint)[0]
        yield name, hint, name in required


def iter(
    target: object,
    /,
    *,
    unpack: bool = True,
    include_return: bool = False,
    unwrap_aliases: bool = True,
    yield_container: bool = True,
) -> _t.Iterator[tuple[str, _t.Any]]:
    """Iterate `(name, hint)` pairs, recursively unpacking `Unpack[TypedDict]`."""
    for name, hint in extract(
        target,
        include_extras=True,
        unwrap_aliases=unwrap_aliases,
        include_return=include_return,
    ).items():
        if unpack and _t.get_origin(hint) in _UNPACKS:
            td = _t.get_args(hint)[0]
            if yield_container:
                yield name, td
            yield from iter(
                td,
                unpack=True,
                include_return=False,
                unwrap_aliases=unwrap_aliases,
                yield_container=yield_container,
            )
        else:
            yield name, hint
