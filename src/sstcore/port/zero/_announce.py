"""
Define private Protocols before they are officially declared

- use the __all__ as brief table of contents
- nothing here is publically exposed in port.zero

                           DependencyLevel.sstcore.port.zero[0.0:1]
"""

__all__: list[str] = [
    "NamedDict",
    "TypedTuple",
    "DataClass",
    "PydanticModel",
    #
    "Stringable",
    "Stringables",
    "Reprable",
    "RichView",
    "Richable",
    "RichConsolable",
]

import collections.abc as _cabc
import typing as _typing
from typing import Any as _Any


class NamedDict(_typing.Protocol):
    """Define TypedDict detecting attributes"""

    __required_keys__: frozenset[str]
    __optional_keys__: frozenset[str]
    __readonly_keys__: frozenset[str]
    __mutable_keys__: frozenset[str]


class TypedTuple(_typing.Protocol):
    """Define NamedTuple detecting attributes"""

    _fields: _typing.ClassVar[tuple[str, ...]]

    def _asdict(self) -> dict[str, _Any]: ...


@_typing.runtime_checkable
class DataClass(_typing.Protocol):
    """Static or Runtime Check for dataclass"""

    __dataclass_fields__: _typing.ClassVar[dict[str, _Any]]


@_typing.runtime_checkable
class PydanticModel(_typing.Protocol):
    """Find BaseModels without importing them"""

    def __pydantic_validator__(self):  # CHECK: callable or not?
        """Identifier"""

    def model_dump(self, *, exclude: set) -> dict[str, _Any]:
        """Identifier"""

    model_fields: _typing.ClassVar[dict[str, _Any]]


#  LINE: -- View and Render Definitions -- -- - -- -- - -- -- -


class Stringable(_typing.Protocol):
    def __str__(self) -> str:
        """Inform that __str__ will be called"""


type Stringables = _cabc.Iterable[Stringable]


class Reprable(_typing.Protocol):
    def __repr__(self) -> str:
        """Inform that __repr__ will be called"""


@_typing.runtime_checkable
class RichView(_typing.Protocol):
    def __rich__(self):
        """Static or Runtime Check for Rich"""


type Richable = RichView | RichConsolable | str


@_typing.runtime_checkable
class RichConsolable(_typing.Protocol):
    def __rich_console__(self, console, options):
        """Static or Runtime Check for Console"""
