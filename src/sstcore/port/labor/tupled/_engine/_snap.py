"""
Snapshot Data from Objects

- AttrView: Base that keeps some Rules and Utils
- SlotView: Capture __slots__  as Dict or Frozen
- VarsView: Capture __dict__ Live as Dict or Frozen

  DependencyLevel.sstcore.port.primitives.tupled._engine[0.1.3.1:0]
"""

__all__: list[str] = [
    "AttrView",
    "SlotView",
    "VarsView",
]

import typing as _typing
from enum import StrEnum, auto
from typing import Any, Literal, Self

from ....zero import _T
from ...essentials._frozen import frozendict
from ...walker import SlotWalker
from .._zero import TupleViewError


class AttrView(StrEnum):
    """Shared memberless StrEnum base for attribute capture views."""

    if _typing.TYPE_CHECKING:
        type Vars = Literal["dict", "frozen", "live"]
        type Slot = Literal["dict", "frozen"]

    def apply(self, data: _T.StrMap, /) -> _T.StrMap:
        """Bring the extrated Data into the Member View form"""
        match self.value:
            case "live":
                return data
            case "dict":
                return dict(data)
            case "frozen":
                return frozendict(data)
            case _:
                raise TupleViewError.invalid_view(self, type(self))

    @staticmethod
    def project(view: AttrView.Vars) -> AttrView.Slot:
        """Reduce Dimensionality from Vars Members to Slot Members"""
        return "dict" if view == "live" else view

    @classmethod
    def coerce(cls, view: Any, /) -> Self:
        """Validate and Transform Value into Valid AttrView (Subclass)"""
        try:
            return cls(view)
        except ValueError as error:
            raise TupleViewError.invalid_view(view, cls) from error

    @classmethod
    def snap(cls, data: _T.Map, /, *, view: Any) -> _T.StrMap:
        """Transform the Captured Data into the corresponding View form"""
        mode: Self = cls.coerce(view)
        return mode.apply(data)


class SlotView(AttrView):
    """Capture modes valid for synthesized __slots__ mappings (no live __dict__)"""

    DICT = auto()
    FROZEN = auto()

    if _typing.TYPE_CHECKING:
        type Id = SlotView | AttrView.Slot

    @classmethod
    def coerce(cls, view: Id, /) -> Self:
        return super().coerce(view)

    @classmethod
    def snap(cls, target: object, /, *, view: Id = "dict") -> _T.StrMap:
        """Extract initialized __slots__ across MRO via SlotWalker"""
        data: dict[str, Any] = dict(SlotWalker(target).items())
        return super().snap(data, view=view)


class VarsView(AttrView):
    """Capture modes valid for __dict__ mappings (including live alias)"""

    LIVE = auto()
    DICT = auto()
    FROZEN = auto()

    if _typing.TYPE_CHECKING:
        type Id = VarsView | AttrView.Vars

    @classmethod
    def coerce(cls, view: Id, /) -> Self:
        return super().coerce(view)

    @classmethod
    def snap(cls, target: object, /, *, view: Id = "dict") -> _T.StrMap:
        """Extract __dict__ from target if available (or {})"""
        data: dict[str, Any] = getattr(target, "__dict__", {})
        return super().snap(data, view=view)
