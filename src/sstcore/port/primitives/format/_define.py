"""
Basic Definititons

            DependencyLevel.sstcore.port.primitives.format[0.1.0:0]
"""

__all__: list[str] = [
    "is_notext_iter",
    "is_notext_seq",
    "Formattable",
    "FormatBase",
    "is_formattable",
    "Flags",
    #
    "FrameRule",
    "FormatFrame",
]

import collections.abc as _cabc
import typing as _t
from collections.abc import Iterator
from enum import StrEnum, auto
from typing import Any, ClassVar, Protocol

from ...raising import SstPortError as _SstPortError

_is = isinstance

type FrameRule = tuple[str, FormatFrame]
type Flags = frozenset[str] | str


# MOVE: .._zero, unite overlapping is_* with ..tupled
def is_notext_iter(target: object, /) -> _t.TypeGuard[_cabc.Iterable]:
    """True for non-text, non-mapping iterables (lists, tuples, sets, generators)."""
    return _is(target, _cabc.Iterable) and not _is(target, _TEXT_OR_MAP)


# MOVE: .._zero, unite overlapping is_* with ..tupled
_TEXT_OR_MAP = (str, bytes, bytearray, memoryview, _cabc.Mapping)


# MOVE: .._zero, unite overlapping is_* with ..tupled
def is_notext_seq(target: object, /) -> _t.TypeGuard[_cabc.Sequence]:
    """True for non-text, non-mapping iterables (lists, tuples, sets, generators)."""
    return _is(target, _cabc.Sequence) and not _is(target, _TEXT_OR_MAP)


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


# -- # TASK: prepare Error setup
class FormatError(_SstPortError):
    """Provide FormatFail NameSpace"""


class FormatValueError(FormatError, ValueError):
    """Provide FormatFail NameSpace"""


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
