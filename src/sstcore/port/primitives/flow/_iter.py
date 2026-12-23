"""
Utils

- Use Ghost to type LoaderView

                     DependencyLevel.sstcore.port.structures[0.3:0]
"""

__all__: list[str] = [
    "iter_slotnames",
    "get_slots",
    "FrameWalker",
]


import sys
import typing as _typing
from types import FrameType
from typing import Any
from typing import Unpack as _U  # noqa:N814

from ..._types import Types as _T  # noqa:N814
from ...empty import MayNot
from ._walk import Collector, Timeout, UntilInput, Walker

# NEXT: ask as well for type arg


class FrameWalker(Walker[tuple[FrameType, str]]):  # MOVE: ?
    """Provide and Collect System Frames"""

    OFF_SET = 2  # mark hidden transformations clearly
    frames: Collector[str] = Collector[str](limit=8)
    markers: Collector[str] = Collector[str](
        until=lambda mods: bool(mods and mods[-1].startswith("pytest")),
        immediate=True,
    )
    budget = Timeout(seconds=0.05)

    @_typing.overload
    def __init__(self, depth: int = 2, *, limit: MayNot[int]):
        """Interrupt by number of collected Items"""

    @_typing.overload
    def __init__(self, depth: int = 2, *, until: _T.Bool[list[str]]):
        """Interrupt with custom Predicate acting on Bucket Items"""

    @_typing.overload
    def __init__(self, depth: int = 2):
        """Use only the Flag for Immediate Interrupt"""

    def __init__(self, depth: int = 2, **tkw: _U[UntilInput]):
        """Set Frame Limit by Number, None for unbound or use default on Cls"""
        super().__init__()
        self._depth: int = depth
        self.frames.configure(**tkw)

    def stream(self) -> _T.Yield[tuple[FrameType, str]]:
        """Iterate upwards in call stack and provide (frame, module_name)"""
        frame: FrameType = sys._getframe(self._depth + self.OFF_SET)
        try:
            while frame is not None:
                yield frame, frame.f_globals.get("__name__", "<unknown>")
                frame: MayNot[FrameType] = frame.f_back
        finally:
            del frame


class SlotWalker(Walker[tuple[type, str]]):
    seen: Collector[str] = Collector[str]()

    def __init__(self, target: object, *, include_unset: bool = False) -> None:
        super().__init__()
        self._target = target
        self._include_unset = include_unset

    def stream(self) -> _T.Yield[tuple[type, str]]:
        seen: set[str] = set()
        for cls in type(self._target).__mro__:
            for slot in get_slots(cls):
                if slot in ("__dict__", "__weakref__"):
                    continue
                if slot.startswith("__") and not slot.endswith("__"):
                    slot = f"_{cls.__name__.lstrip('_')}{slot}"
                if slot not in seen and (
                    self._include_unset or hasattr(self._target, slot)
                ):
                    seen.add(slot)
                    yield cls, slot

    def names(self) -> _T.Yield[str]:
        for _, name in self:
            yield name

    def items(self) -> _T.Yield[tuple[str, Any]]:
        for _, name in self:
            yield name, getattr(self._target, name)


# TODO: replace in tupled._parts by SlotWalker setup
def iter_slotnames(target: object) -> _T.StrIter:
    seen: set[str] = set()
    for cls in type(target).__mro__:
        for slot in get_slots(cls):
            if slot in ("__dict__", "__weakref__"):
                continue
            if slot.startswith("__") and not slot.endswith("__"):
                slot = f"_{cls.__name__.lstrip('_')}{slot}"
            if slot not in seen and hasattr(target, slot):
                seen.add(slot)
                yield slot


def get_slots(cls: type) -> _T.StrIter:
    _slots = cls.__dict__.get("__slots__", ())
    return _slots if not isinstance(_slots, str) else (_slots,)
