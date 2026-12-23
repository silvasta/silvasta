"""
The fmt mini-toolbox

            DependencyLevel.sstcore.port.primitives.format[0.1.0:0]
"""

__all__: list[str] = [
    "is_notext_iter",
    "is_notext_seq",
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
]

import collections.abc as _cabc
import typing as _t
from keyword import iskeyword as _iskeyword

from ..._types import Types as _T  # noqa:N814
from ...empty import _VOID
from ...raising import SstPortError as _SstPortError

_TEXT_OR_MAP = (str, bytes, bytearray, memoryview, _cabc.Mapping)
_TYPE_PARAMS_TYPES = (_t.TypeVar, _t.ParamSpec, _t.TypeVarTuple)
_is = isinstance


class FormatError(_SstPortError):
    """Provide FormatFail NameSpace"""


class FormatValueError(FormatError):  # IDEAS: for attrs: gate,parser,..?
    """Provide FormatFail NameSpace"""


def rich_colorize(target, color="bold cyan", /):
    return f"[{color}]{target}[/]" if color else target


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_notext_iter(target: object, /) -> _t.TypeGuard[_cabc.Iterable]:
    """True for non-text, non-mapping iterables (lists, tuples, sets, generators)."""
    return _is(target, _cabc.Iterable) and not _is(target, _TEXT_OR_MAP)


def is_notext_seq(target: object, /) -> _t.TypeGuard[_cabc.Sequence]:
    """True for non-text, non-mapping iterables (lists, tuples, sets, generators)."""
    return _is(target, _cabc.Sequence) and not _is(target, _TEXT_OR_MAP)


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


def stringed(val: object, /, *, verbose: bool = False) -> str:
    """Format values cleanly (types and functions by name unless verbose)"""
    # LATER: compare with ._name and brick.reflect
    if verbose:
        return repr(val)
    if _is(val, type):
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


def params(arg: object, /) -> str:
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
    if _is(arg, type):
        return arg.__qualname__
    if _is(arg, (tuple, list)):
        return "(" + ", ".join(types(item) for item in arg) + ")"
    if _is(arg, _TYPE_PARAMS_TYPES):
        return arg.__name__
    if _is(name := getattr(arg, "__name__", None), str):
        return name
    return str(arg).removeprefix("typing.")
