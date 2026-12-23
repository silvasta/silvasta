"""
Install the Cached Mixing Setup for the SstError

- SstError: root of all Errors
- SstPortError: root of all Errors launched inside the port

- Raiser: MetaClass with Fields to collect and distribute Error Definitions

                                  DependencyLevel.sstcore.port[0:2]

"""

__all__: list[str] = [
    "SstError",
    "mix_cached_error",
    "is_ssterror",
    "is_ssterror_cls",
    "is_porterror",
    #
    "SstPortError",
    "FailedHackError",
]

import copyreg
import typing as _typing
from collections.abc import Callable
from functools import cache
from typing import Any, Self, Unpack

from ._types import Types as _T  # noqa:N814 # AI: ok to drop for SstError
from .empty import MayNotCls


# TASK: ErrorTypes (as well for Raiser)
class _ErrorNameInput(_typing.TypedDict, total=False):
    prefix: str
    middle: str


class _WeaveInput(_ErrorNameInput, total=False):
    module: str


# TASK: ErrorTypes (as well for Raiser)
type _ErrorWeaver[
    SE: SstError,
    BE: Exception,
] = Callable[[MayNotCls[BE]], type[_MixedError[SE, BE]]]
type _WovenError[SE: SstError, BE: Exception] = SE & BE  # ty:ignore
type _MixedError[SE: SstError, BE: Exception] = SE | _WovenError[SE, BE]


def is_ssterror_cls(target: object, /) -> _typing.TypeIs[type[SstError]]:
    """Is the Target a Subclass of the SstError?"""
    return isinstance(target, type) and issubclass(target, SstError)


def is_ssterror(target: object, /) -> _typing.TypeIs[SstError]:
    """Is the Target an Instance of the SstError?"""
    return isinstance(target, SstError)


def is_porterror(target: object, /) -> _typing.TypeIs[SstPortError]:
    """Is the Target an Instance of the SstError?"""
    return isinstance(target, SstPortError)


class SstError(Exception):
    """The Root of all sst Exceptions"""

    def __init__(self, text: str = "", /, *args, **kwargs) -> None:
        """Text the final Message and Capture all Arg/Kwargs"""
        self._text: str = text  # TODO: check str??
        self._args: tuple[Any, ...] = args
        self._kwargs: dict[str, Any] = kwargs
        # CHECK: what if first arg is no text(str)?
        # CHECK: why forward at all?
        super().__init__(text, *args) if text else super().__init__(*args)

    @property
    def name(self) -> str:
        return type(self).__name__

    __str__ = Exception.__str__  # avoid 'KeyError.__str__ brackets'

    def __repr__(self) -> str:  # CHECK:
        return f"{self.name}[({*self._args}){{{*self._kwargs}}}]"

    @_typing.overload
    @classmethod
    def weave[BuiltinError: Exception](
        cls, builtin: type[BuiltinError], **tkw: Unpack[_WeaveInput]
    ) -> type[_WovenError[Self, BuiltinError]]: ...
    @_typing.overload
    @classmethod
    def weave(cls, builtin: None, **tkw: Unpack[_WeaveInput]) -> type[Self]: ...

    @classmethod
    def weave[BuiltinError: Exception](
        cls, builtin: MayNotCls[BuiltinError] = None, **tkw: Unpack[_WeaveInput]
    ) -> type[_MixedError[Self, BuiltinError]]:
        """Mix the Error with a builtin Exception (cached and picklable)"""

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


@cache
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


def _error_name(  # TODO: improve
    custom: type[SstError],
    root: MayNotCls[Exception] = None,
    /,
    **tkw: Unpack[_ErrorNameInput],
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
