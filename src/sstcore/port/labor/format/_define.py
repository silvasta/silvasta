"""
Basic Definititons

            DependencyLevel.sstcore.port.primitives.format[0.1.0:0]
"""

__all__: list[str] = [
    "Formattable",
    "FormatBase",
    "is_formattable",
    "Flags",
    #
    "FrameRule",
    "FormatFrame",
]

import typing as _t
from collections.abc import Iterator
from enum import StrEnum, auto
from typing import Any, ClassVar, Protocol

type FrameRule = tuple[str, FormatFrame]
type Flags = frozenset[str] | str


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_formattable(target: object, /) -> _t.TypeGuard[Formattable | FormatBase]:
    return not isinstance(target, type) and (
        bool(getattr(target, "_is_formattable_", False))
        or hasattr(target, "format_body")
        or (hasattr(target, "joins") and hasattr(target, "sep"))
    )


# TASK: sqash this together if possible, why proto and base?


@_t.runtime_checkable
class Formattable(Protocol):
    """Structural protocol for join-based formattable objects."""

    icon: str
    sep: str

    def joins(self) -> Iterator[Any]: ...


class FormatBase:
    """Metaclass-free marker for O(1) recursive child formatting detection"""

    __slots__ = ()
    _is_formattable_: ClassVar[bool] = True


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# MOVE: _flag?
class FormatFrame(StrEnum):
    """
    Envelope Modes for Formatted Objects

    - BOX   -> ClassName[icon | body]
    - ICON  -> [icon | body]
    - BADGE -> icon body
    - BARE  -> body
    """

    BOX = auto()
    ICON = auto()
    BADGE = auto()
    BARE = auto()
