"""
Install the Cached Mixing Setup for the SstError

- SstError: root of all Errors
- SstPortError: root of all Errors launched inside the port

                                  DependencyLevel.sstcore.port[0:0]
"""

from src.sstcore.port.zero._typecheck import closed_tkw

__all__: list[str] = [
    "SstError",
    "mix_and_cache_error",
    "is_ssterror",
    "is_ssterror_cls",
    "is_porterror",
    "SstPortError",
    "FailedHackError",
    "ErrorParams",
    "set_template_renderer",
]

import copyreg
import functools as _functools
import typing as _typing
import typing_extensions as _te
from string.templatelib import Template as _Template
from typing import Any as _Any, Self as _Self
from typing import Unpack as _U  # noqa:N814

from ..zero import _T, LockedClsMeta, May
from .core._frozen import frozendict


class SstError(Exception):
    """
    The Root of all sst Exceptions

    - Weave any Error dynamically and cache composed Exceptions
    - Render T-String Message into flat Text (throw away template)
    - Avoid 'KeyError.__str__ brackets' with Exception.__str__
    """

    def __init__(self, text: _EP.Message = "", /, *args, **kwargs):
        """Store all Inputs and forward only evaluated Message"""
        self._args: _T.Tuple = args
        # TODO: check types, easy later on conversion to Args/Kwargs desired
        self._kwargs: _T.StrMap = frozendict(kwargs)
        super().__init__(self.read(text))

    __str__ = Exception.__str__

    def __repr__(self) -> str:  # TODO: format_spec!
        return f"{type(self).__name__}[({self._args}){{{self._kwargs}}}]"

    @classmethod
    def read(cls, text: _EP.Message, /) -> str:
        """Transform incoming Message into flat Text"""
        return text if isinstance(text, str) else _template_renderer(text)

    @_typing.overload
    @classmethod
    def weave[BuiltinError: Exception](
        cls, builtin: type[BuiltinError], /, **tkw: _U[_EP.Weave]
    ) -> type[_EP.Woven[_Self, BuiltinError]]:
        """Mix the SstError[MRO left] with a Builtin Exception"""

    @_typing.overload
    @classmethod
    def weave(cls, builtin: None, /, **tkw: _U[_EP.Weave]) -> type[_Self]:
        """Change SstError name with Prefix or just no-op"""

    @classmethod
    def weave[BuiltinError: Exception](
        cls, builtin: May[type[BuiltinError]] = None, /, **tkw: _U[_EP.Weave]
    ) -> type[_EP.Mixed[_Self, BuiltinError]]:
        """Format name, Mix (cached) and ensure is Picklable"""

        if builtin is None and not tkw.get("prefix"):
            return cls

        name: str = _error_name(cls, builtin, **tkw)
        bases: tuple[type, ...] = (cls, builtin) if builtin else (cls,)
        module: str = tkw.get("module", cls.__module__)

        return mix_and_cache_error(name, bases, module)  # ty:ignore


class _ErrorWeaverMeta(type):
    """Give dynamically woven classes a tiny metaclass to register a reducer"""

    _weave_spec: tuple[str, _EP.Errors, str]


def _reduce_woven_cls(cls: _ErrorWeaverMeta) -> tuple[_Any, ...]:
    return (mix_and_cache_error, cls._weave_spec)


copyreg.pickle(_ErrorWeaverMeta, _reduce_woven_cls)


@_functools.cache
def mix_and_cache_error(
    name: str, bases: _EP.Errors, module: str = "", /
) -> type[SstError]:
    """Dynamically create and cache picklable Exception Class"""

    def _reduce(self: Exception) -> tuple[_Any, ...]:
        state: dict[str, _Any] | None = self.__dict__ or None
        return (_rebuild, (name, bases, module, self.args), state)

    namespace: dict[str, _Any] = {
        "__module__": module or __name__,
        "__qualname__": name,
        "__reduce__": _reduce,
        "_weave_spec": (name, bases, module),
    }
    return _ErrorWeaverMeta(name, bases, namespace)  # ty:ignore


def _rebuild(name: str, bases: _EP.Errors, module: str, args) -> SstError:
    """Top-level pickle hook to rebuild a dynamically mixed exception"""
    cls: type[SstError] = mix_and_cache_error(name, bases, module)
    error: SstError = cls.__new__(cls)
    error.args = args
    return error


#  LINE: -- Implementations -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_ssterror_cls(target: object, /) -> _typing.TypeIs[type[SstError]]:
    """Is the Target a Subclass of the SstError?"""
    return isinstance(target, type) and issubclass(target, SstError)


def is_ssterror(target: object, /) -> _typing.TypeIs[SstError]:
    """Is the Target an Instance of the SstError?"""
    return isinstance(target, SstError)


def is_porterror(target: object, /) -> _typing.TypeIs[SstPortError]:
    """Is the Target an Instance of the SstError?"""
    return isinstance(target, SstPortError)


class SstPortError(SstError):  # TODO: where add tupled.Params?
    """Match and Catch all Errors in the lowest Port Layers"""


class FailedHackError(SstError):  # TODO: maybe resolve
    """
    It was a nice try, but...

    (I hope I don't have to  explain that this is mostly for internal tests...)
    """

    def __init__(self, *args) -> None:
        """Forward Args to Exception"""
        super().__init__("...I told you it will fail!", *args)


class ErrorParams(metaclass=LockedClsMeta):
    """Collect the Error Type Definitions and Inputs"""

    type Errors[E: BaseException = Exception] = tuple[type[E], ...]
    type Woven[SE: SstError, BE: Exception] = SE & BE  # ty:ignore
    type Mixed[SE: SstError, BE: Exception] = SE | Woven[SE, BE]
    type Weaver[SE: SstError, BE: Exception] = _T.Call[
        [May[type[BE]]], type[Mixed[SE, BE]]
    ]

    type Message = _Template | str
    type MessageReader = _T.Call[[_Template], str]

    class Name(_te.TypedDict, total=False):
        prefix: str
        middle: str

    class Weave(Name, total=False):
        module: str

    #  LINE: -- Raiser -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class _ErrorCls[SE](_te.TypedDict, total=False):
        sst_error: SE

    class _Processor[**P](_te.TypedDict, total=False):
        processor: _T.Call[P, _Any]

    #  LINE: -- close -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class ErrorCls[SE](_ErrorCls, total=False, closed=True): ...

    class Extras[**P, SE](_Processor, _ErrorCls, total=False, closed=True): ...


_EP = ErrorParams


#  LINE: -- FORMAT: to resolve -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# REMOVE:
# NEXT:
def _bootstrap_render_template(template: _Template, /) -> str:
    """Level-0 stdlib fallback before primitives.format registers ERROR_POLICY."""
    parts: list[str] = []
    for item in template:
        if isinstance(item, str):
            parts.append(item)
            continue
        val: _Any = item.value
        if item.conversion == "r":
            val = repr(val)
        elif item.conversion == "s":
            val = str(val)
        elif item.conversion == "a":
            val = ascii(val)
        try:
            parts.append(
                format(val, item.format_spec) if item.format_spec else str(val)
            )
        except TypeError, ValueError:
            parts.append(str(val))
    return "".join(parts)


# REMOVE:
_template_renderer: _EP.MessageReader = _bootstrap_render_template


# REMOVE:
# NEXT:
def set_template_renderer(renderer: _EP.MessageReader, /) -> None:
    """Upgrade SstError t-string renderer from higher formatting layers."""
    global _template_renderer
    _template_renderer = renderer


# NEXT:
def _error_name(  # MOVE: format?
    custom: type[SstError],
    root: May[type[Exception]] = None,
    /,
    **tkw: _U[_EP.Name],
) -> str:
    """Create target Error Name out of 2 Exception Names"""
    _prefix, _middle = tkw.get("prefix", ""), tkw.get("middle", "")
    return (
        f"{_prefix}{_error_stem(custom)}{_middle}{root.__name__}"
        if root
        else f"{_prefix}{custom.__name__}{_middle}"
    )


# NEXT: move to format, maybe _name
def _error_stem(cls: type[Exception], /) -> str:
    """Extract Error Name Part"""
    return cls.__name__[:-5] if cls.__name__.endswith("Error") else cls.__name__
