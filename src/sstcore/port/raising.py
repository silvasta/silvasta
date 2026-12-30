"""
Install the Cached Mixing Setup for the SstError

- SstError: root of all Errors
- SstPortError: root of all Errors launched inside the port

                                  DependencyLevel.sstcore.port[0:0]
"""

__all__: list[str] = [
    "SstError",
    "mix_cached_error",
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
from collections.abc import Callable as _Callable
from string.templatelib import Template
from typing import Any, ClassVar, Self
from typing import Unpack as _U  # noqa:N814

from ._types import Types as _T  # noqa:N814
from ._types import _LockedClsMeta
from .empty import MayNotCls

type TemplateRenderer = _T.Call[[Template], str]


class SstError(Exception):
    """The Root of all sst Exceptions"""

    # LATER: decide on that
    # Opt-in per subclass if raw Template retention is desired for inspection;
    # False by default to keep exceptions picklable and release frame/buffer refs.
    keep_template: ClassVar[bool] = False
    _template: Template | None

    def __init__(self, text: str | Template = "", /, *args, **kwargs) -> None:
        """Text the final Message and Capture all Arg/Kwargs"""
        # NEXT: check and slightly improve
        # - what if subclasses only want accept str?
        if isinstance(text, Template):
            self._template = text if self.keep_template else None
            rendered: str = self._render_template(text)
        else:
            self._template = None
            rendered = text
        self._text: str = rendered
        self._args: tuple[Any, ...] = args
        self._kwargs: dict[str, Any] = kwargs
        super().__init__(rendered) if rendered else super().__init__(*args)

    @classmethod
    def _render_template(cls, template: Template, /) -> str:
        """Subclass hook for domain-specific TemplatePolicy overrides."""
        return _template_renderer(template)

    @property
    def name(self) -> str:
        return type(self).__name__

    __str__ = Exception.__str__  # avoid 'KeyError.__str__ brackets'

    def __repr__(self) -> str:  # CHECK: output
        return f"{self.name}[({self._args}){{{self._kwargs}}}]"

    @_typing.overload
    @classmethod
    def weave[BuiltinError: Exception](
        cls, builtin: type[BuiltinError], /, **tkw: _U[_EP.Weave]
    ) -> type[_EP.Woven[Self, BuiltinError]]:
        """Mix the SstError[MRO left] with a Builtin Exception"""

    @_typing.overload
    @classmethod
    def weave(cls, builtin: None, /, **tkw: _U[_EP.Weave]) -> type[Self]:
        """Change SstError name with Prefix or just no-op"""

    @classmethod
    def weave[BuiltinError: Exception](
        cls, builtin: MayNotCls[BuiltinError] = None, /, **tkw: _U[_EP.Weave]
    ) -> type[_EP.Mixed[Self, BuiltinError]]:
        """Format name, Mix (cached) and ensure is Picklable"""

        if builtin is None and not tkw.get("prefix"):
            return cls

        name: str = _error_name(cls, builtin, **tkw)
        bases: tuple[type, ...] = (cls, builtin) if builtin else (cls,)
        module: str = tkw.get("module", cls.__module__)

        return mix_cached_error(name, bases, module)  # ty:ignore


class _ErrorWeaverMeta(type):
    """Give dynamically woven classes a tiny metaclass to register a reducer"""

    _weave_spec: tuple[str, _T.Errors, str]


def _reduce_woven_cls(cls: _ErrorWeaverMeta) -> tuple[Any, ...]:
    return (mix_cached_error, cls._weave_spec)


copyreg.pickle(_ErrorWeaverMeta, _reduce_woven_cls)


@_functools.cache
def mix_cached_error(
    name: str, bases: _T.Errors, module: str = "", /
) -> type[SstError]:
    """Dynamically create and cache a picklable Exception Class"""

    def _reduce(self: Exception) -> tuple[Any, ...]:
        state: dict[str, Any] | None = self.__dict__ or None
        return (_rebuild, (name, bases, module, self.args), state)

    namespace: dict[str, Any] = {
        "__module__": module or __name__,
        "__qualname__": name,
        "__reduce__": _reduce,
        "_weave_spec": (name, bases, module),
    }
    return _ErrorWeaverMeta(name, bases, namespace)  # ty:ignore


def _rebuild(name: str, bases: _T.Errors, module: str, args: tuple) -> SstError:
    """Top-level pickle hook to rebuild a dynamically mixed exception"""
    cls: type[SstError] = mix_cached_error(name, bases, module)
    error: SstError = cls.__new__(cls)
    error.args = args
    return error


def _bootstrap_render_template(template: Template, /) -> str:
    """Level-0 stdlib fallback before primitives.format registers ERROR_POLICY."""
    parts: list[str] = []
    for item in template:
        if isinstance(item, str):
            parts.append(item)
            continue
        val: Any = item.value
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


_template_renderer: TemplateRenderer = _bootstrap_render_template


def set_template_renderer(renderer: TemplateRenderer, /) -> None:
    """Upgrade SstError t-string renderer from higher formatting layers."""
    global _template_renderer
    _template_renderer = renderer


def _error_name(
    custom: type[SstError],
    root: MayNotCls[Exception] = None,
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


def _error_stem(cls: type[Exception], /) -> str:
    """Extract Error Name Part"""
    return cls.__name__[:-5] if cls.__name__.endswith("Error") else cls.__name__


#  LINE: -- Implementations -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SstPortError(SstError):
    """Match and Catch all Errors in the lowest Port Layers"""


class FailedHackError(SstError):
    """
    It was a nice try, but...

    (I hope I don't have to  explain that this is mostly for internal tests...)
    """

    def __init__(self, *args) -> None:
        """Forward Args to Exception"""
        super().__init__("...I told you it will fail!", *args)


def is_ssterror_cls(target: object, /) -> _typing.TypeIs[type[SstError]]:
    """Is the Target a Subclass of the SstError?"""
    return isinstance(target, type) and issubclass(target, SstError)


def is_ssterror(target: object, /) -> _typing.TypeIs[SstError]:
    """Is the Target an Instance of the SstError?"""
    return isinstance(target, SstError)


def is_porterror(target: object, /) -> _typing.TypeIs[SstPortError]:
    """Is the Target an Instance of the SstError?"""
    return isinstance(target, SstPortError)


class ErrorParams(metaclass=_LockedClsMeta):
    """Collect the Error Type Definitions and Inputs"""

    type Woven[SE: SstError, BE: Exception] = SE & BE  # ty:ignore
    type Mixed[SE: SstError, BE: Exception] = SE | Woven[SE, BE]
    type Weaver[SE: SstError, BE: Exception] = _Callable[
        [MayNotCls[BE]], type[Mixed[SE, BE]]
    ]

    class Name(_typing.TypedDict, total=False):
        prefix: str
        middle: str

    class Weave(Name, total=False):
        module: str


_EP = ErrorParams
