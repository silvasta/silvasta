"""
The fmt mini-toolbox

            DependencyLevel.sstcore.port.primitives.format[0.1.0:0]
"""

__all__: list[str] = [
    "is_notext_iter",
    "stringed",
    "uniqued",
    "lines",
    "indent",
    "params",
    "types",
    "rich_colorize",
]

import typing as _t
from collections.abc import Iterable, Iterator, Mapping

from ..._types import Types as _T  # noqa:N814
from ...empty import _VOID
from ...raising import SstPortError

_TEXT_OR_MAP = (str, bytes, bytearray, memoryview, Mapping)
_TYPE_PARAMS_TYPES = (_t.TypeVar, _t.ParamSpec, _t.TypeVarTuple)


class FormatError(SstPortError):
    """Provide FormatFail NameSpace"""


class FormatValueError(FormatError):  # IDEAS: for attrs: gate,parser,..?
    """Provide FormatFail NameSpace"""


def is_notext_iter(target: object, /) -> _t.TypeGuard[Iterable]:
    """True for non-text, non-mapping iterables (lists, tuples, sets, generators)."""
    return isinstance(target, Iterable) and not isinstance(target, _TEXT_OR_MAP)


def stringed(val: object, /, *, verbose: bool = False) -> str:
    """Format values cleanly (types and functions by name unless verbose)"""
    # LATER: compare with ._name and brick.reflect
    if verbose:
        return repr(val)
    if isinstance(val, type):
        return val.__name__
    if callable(val) and hasattr(val, "__name__"):
        return getattr(val, "__qualname__", getattr(val, "__name__", repr(val)))
    return f"{val}"


def uniqued(name: str, out: _T.StrDict | _T.StrSet):
    """Increment Dict Key Suffix until it is Unique"""
    key: str = name
    counter = 1
    while key in out:
        key = f"{name}_{counter}"
        counter += 1
    return key


def lines(text: str, /) -> Iterator[str]:
    for line in text.splitlines():
        if line.strip():
            yield line


def indent(text: str, /) -> Iterator[str]:
    """Apply Ident to all lines in Text"""
    for line in lines(text):
        yield indented(line)


def indented(line: str, val: int = 2, /) -> str:
    """Just apply Ident to whatever Text"""
    return f"{' ' * val}{line}" if line else ""


def params(arg: _t.Any, /) -> str:
    """Format Params of Type-Parametrization"""
    if arg is _VOID or arg is Ellipsis:
        return "(...)"
    return types(arg)


def types(arg: object, /) -> str:
    """Format Types of Type-Parametrization"""
    if arg is _VOID:
        return "VOID"
    if arg is Ellipsis:
        return "..."
    if arg is None:
        return "None"
    if isinstance(arg, type):
        return arg.__qualname__
    if isinstance(arg, (tuple, list)):
        return "(" + ", ".join(types(item) for item in arg) + ")"
    if isinstance(arg, _TYPE_PARAMS_TYPES):
        return arg.__name__
    if isinstance(name := getattr(arg, "__name__", None), str):
        return name
    return str(arg).removeprefix("typing.")


def rich_colorize(target, color="bold cyan", /):
    return f"[{color}]{target}[/]" if color else target
