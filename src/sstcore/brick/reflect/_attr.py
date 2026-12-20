"""
Inspect arbitrary objects and safely pull out specific attributes

                             DependencyLevel.sstcore.brick.labor[0]
"""

__all__: list[str] = [
    "find",
    "doc",
    "name",
    "text",
    "module",
]


import typing as _typing
from typing import Any as _Any

from ...port import empty as _empty
from ...port._types import Types as _T  # noqa:N814


@_typing.overload
def find(target: object, attrs: _T.StrIter, /) -> _empty.MayBe[_Any]: ...
@_typing.overload
def find[T](target: object, attrs: _T.StrIter, default: T, /) -> _Any | T: ...
def find[T](
    target: object, attrs: _T.StrIter, default: _empty.MayBe[T] = _empty.VOID, /
) -> _Any:
    """
    Launch getattr Series until first Hit

    - VOID sentinel as default's default because None is likely an attr-value
    """
    for attr in _norm(attrs):
        if (detected := getattr(target, attr, _empty.VOID)) is not _empty.VOID:
            return detected
    else:
        return default


def _norm(attrs: _T.StrIter) -> _T.StrIter:
    return (attrs,) if isinstance(attrs, str) else attrs


NAME_DEFAULTS = ("_inside_brackets", "_name", "name")
TEXT_DEFAULTS = ("_text", "text")


def doc(target: _Any, /, default: str = "") -> str:
    """Extract __doc__ or default to empty string"""
    return find(target, "__doc__", default) or default


def module(target: _Any, /, default: str = "NoModule") -> str:
    """Extract __module__ from functions, classes, or instances"""
    return (
        module_name
        if (module_name := find(target, "__module__", ""))
        else find(type(target), "__module__", default)
    )


def name(target: _Any, /, attrs: _T.StrIter = (), default: str = " 󰂒 ") -> str:
    # LATER: extend with pre/post fix, eg: BaseName or NameDefault etc.
    """Check attribute list, provide match or default"""
    return find(target, (*_norm(attrs), *NAME_DEFAULTS), default)


def text(target: _Any, /, attrs: _T.StrIter = ()) -> _empty.MayNot[str]:
    """Check if text in attribute list, provide match or None"""
    # TODO: figure out why None here was needed/desired/required
    return find(target, (*_norm(attrs), *TEXT_DEFAULTS), None)
