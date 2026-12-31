"""
Define private Protocols before they are officially declared

- use the __all__ as brief table of contents
- nothing here is publically exposed in port.zero

                           DependencyLevel.sstcore.port.zero[0.0:1]
"""

__all__: list[str] = [
    "ArgCasting",
    "_DataClass",
    "_Stringable",
    "_CliSerial",
    "_LogStringable",
    "_RichView",
    "_RichConsolable",
]

import typing as _typing
from collections.abc import Iterable
from typing import Any

from ._empty import VOID, MayBe


@_typing.runtime_checkable
class ArgCasting[T = Any](_typing.Protocol):  # TODO: place in casting?
    """Cast, Coerce, Resolve and/or Validate Function Input"""

    def __call__(self, target: Any, /, *, default: MayBe[T] = VOID) -> T:
        """Validate Target in ArgCast-Pipeline"""


@_typing.runtime_checkable  # CHECK:
class _DataClass(_typing.Protocol):
    """Define the minimal Shape for typing a DataClass"""

    __dataclass_fields__: _typing.ClassVar[dict[str, Any]]


#  LINE: -- Port.Represent Pre-Definitions -- -- - -- -- - -- -- - -- -- - -- --


@_typing.runtime_checkable
class _Stringable(_typing.Protocol):
    def __str__(self) -> str: ...


type _Stringables = Iterable[_Stringable]  # CHECK: Iterable?


class _CliSerial(_typing.Protocol):
    def __cabcli__(self):
        """Ignore the CliDTO_cabcovariant return value"""


@_typing.runtime_checkable
class _LogStringable(_typing.Protocol):
    def __repr__(self) -> str:
        """Concate the Event info directly into a (usually very) long String"""


@_typing.runtime_checkable
class _RichView(_typing.Protocol):
    def __rich__(self): ...


@_typing.runtime_checkable
class _RichConsolable(_typing.Protocol):
    def __rich_console__(self, console, options):
        """Just extend the Renderable type"""
