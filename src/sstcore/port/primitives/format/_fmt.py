"""
The fmt mini-toolbox

            DependencyLevel.sstcore.port.primitives.format[0.1.0:0]
"""

__all__: list[str] = [
    "rich_colorize",
    "string_ok",
    "is_dotted",
    "lines",
    "indent",
    "stringed",
    "uniqued",
    "types",
    "params",
    "qualname",
    "modulename",
    "clsname",
    "funcname",
    "objname",
]

import collections.abc as _cabc
import typing as _typing
from keyword import iskeyword as _iskeyword
from typing import Any as _Any
from types import ModuleType as _ModuleType
from ..._types import Types as _T  # noqa:N814
from ...empty import _VOID
from ...empty import MayBe as _MayBe
from .. import _zero

_is = isinstance


def rich_colorize(target, color="bold cyan", /):
    return f"[{color}]{target}[/]" if color else target


def string_ok(part: str) -> bool:
    """Is the String a valid Python Identifier but not a reserved Keyword?"""
    return part.isidentifier() and not _iskeyword(part)


def is_dotted(target: str, /, *, allow_relative: bool = False) -> bool:
    """Is the Target a legal dotted Python identifier Path?"""
    if path := target.lstrip(".") if allow_relative else target:
        return all(string_ok(part) for part in path.split("."))
    return False


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def lines(text: str, /) -> _cabc.Iterator[str]:
    for line in text.splitlines():
        if line.strip():
            yield line


def indent(text: str, /) -> _cabc.Iterator[str]:
    """Apply Ident to all lines in Text (Filters Empty!)"""
    for line in lines(text):
        yield indented(line)


def indented(line: str, val: int = 2, /) -> str:
    """Just apply Ident to whatever Text"""
    return f"{' ' * val}{line}" if line else ""


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def params(arg: object, /) -> str:
    """Format Params of Type-Parametrization"""
    return "(...)" if _zero._is_empty(arg) else types(arg)


def types(arg: object, /) -> str:
    """Format Types of Type-Parametrization"""
    if arg is _VOID:
        return "VOID"
    if arg is Ellipsis:
        return "..."
    if arg is None:
        return "None"
    if _is(arg, type):
        return arg.__qualname__
    if _is(arg, (tuple, list)):
        return "(" + ", ".join(types(item) for item in arg) + ")"
    if _zero.is_type_param(arg):
        return arg.__name__
    if _is(name := getattr(arg, "__name__", None), str):
        return name
    return f"{arg}".removeprefix("typing.")


def uniqued(name: str, out: _T.StrDict | _T.StrSet):
    """Increment Dict Key Suffix until it is Unique"""
    key: str = name
    counter = 1
    while key in out:
        key = f"{name}_{counter}"
        counter += 1
    return key


def stringed(val: object, /, *, verbose: bool = False) -> str:
    """Format values cleanly without noisy class/function/object wrappers."""
    if verbose:
        return repr(val)
    if val is _VOID:
        return "VOID"
    if val is Ellipsis:
        return "..."
    if _is(val, type):
        return qualname(val) or val.__name__
    if _is(val, _ModuleType):
        return val.__name__
    if _zero.is_type_param(val) or _typing.get_origin(val) is not None:
        return types(val)
    if callable(val) and _is(getattr(val, "__name__", None), str):
        return qualname(val) or funcname(val)
    return f"{val}"


def clsname(target: object, /, default: str = "") -> str:
    """Extract class name from a class or an instance (safe on functions/modules)."""
    if _is(target, type):
        return target.__name__ or default
    return default or type(target).__name__


# TODO: compare with stringed
def clsname(target: object, /, default="") -> str:
    """Extract name from instance or class"""
    default: str = default or type(target).__name__
    return digattr(target, ("__name__",), default)


# TODO: compare with stringed
def funcname(target: object, /, default="Func") -> str:
    """Check attribute list, provide match or default"""
    attrs: _T.StrSeq = ("__name__", "__qualname__")
    return digattr(target, attrs, default)


# TODO: compare with stringed
def objname(target: object, default: str = "", /) -> str:
    """Resolves the best identifying name for ANY object"""
    if name := digattr(target, attrs := ("__qualname__", "__name__"), ""):
        return name
    if type_name := digattr(type(target), attrs, ""):
        return type_name
    return default or type(target).__name__


@_typing.overload  # MOVE: maybe close to safe_sig?
def digattr(target, attrs: _T.StrIter, /) -> _MayBe[_Any]: ...
@_typing.overload
def digattr[T](target, attrs: _T.StrIter, default: T, /) -> _Any | T: ...
def digattr[T](
    target: object, attrs: _T.StrIter, default: _MayBe[T] = _VOID, /
) -> _MayBe:
    for attr in _norm(attrs):
        if (detected := getattr(target, attr, _VOID)) is not _VOID:
            return detected
    else:
        return default


def _norm(attrs: _T.StrIter) -> _T.StrIter:
    return (attrs,) if isinstance(attrs, str) else attrs


def modulename(target: object, /, default: str = "builtins") -> str:
    if _is(mod := getattr(target, "__module__", None), str) and mod:
        return mod
    return default


def qualname(target: object, /, default: str = "") -> str:
    for attr in ("__qualname__", "__name__"):
        if _is(val := getattr(target, attr, None), str) and val:
            if "<locals>." in val:
                val = val.rpartition("<locals>.")[2]
            if is_dotted(val, allow_relative=False):
                return val
    return default
