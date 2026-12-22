"""
Iterate over the Target and Collect the Data

- Walker: Iterate precisily
- StopGuard: Interrupt as Field on Walker
  - Collector
     - Bucket: Walker Data
  - Timeout
- StopWalker: Exception

                     DependencyLevel.sstcore.port.structures[0.3:0]
"""

__all__: list[str] = [
    "Walker",
    "FrameWalker",
    # guards
    "StopGuard",
    "StopGuards",
    "Collector",
    "Timeout",
    #
    "StopWalker",
    "Bucket",
    "UntilInput",
]

import sys
import time
from collections.abc import Generator, Iterator
from types import FrameType
from typing import Any, ClassVar, Protocol, Self, overload, runtime_checkable
from typing import Unpack as _U  # noqa:N814  # noqa:N814

from typing_extensions import TypedDict

from .._types import (
    Types as _T,  # noqa:N814  # noqa:N814  # noqa:N814  # noqa:N814
)
from .._zero import portlink1
from ..empty import MayNot

type StopGuards = tuple[StopGuard, ...]


@runtime_checkable
class StopGuard(Protocol):
    """Define the minimal Requirements for Fields on Walkers"""

    name: str

    def is_tripped(self, owner: Walker) -> bool:
        """Trigger Signal to abort the Iteration (e.g. bucket full,..)"""

    def reset(self, owner: Walker, /) -> None:
        """Flush the Bucket and any other accumulated Data"""


class StopWalker(Exception):  # noqa:N818
    """Immediately interrupt the iteration (caught by Walker.__exit__)"""

    def __init__(self, source: str, reason: str = ""):
        self.source: str = source
        self.reason: str = reason
        super().__init__(f"{source}: {reason}" if reason else source)


#  LINE: -- Data -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class Bucket[T]:  # TODO: @fmt, add __str__,__repr__
    """Handle per-instance data for Collectors"""

    def __init__(
        self,
        owner: Walker[Any],
        name: str,
        until: _T.Bool[list[T]],
        /,
        *,
        immediate: bool = False,
    ):
        self._owner: Walker[Any] = owner
        self._name: str = name
        self._until: _T.Bool[list[T]] = until
        self._immediate: bool = immediate
        self.items: list[T] = []

    @property
    def is_full(self) -> bool:
        """Is the predicate fulfilled?"""
        return self._until(self.items)

    def add(self, item: T, /) -> None:
        """Append new Item and Stop on condition"""
        self.items.append(item)
        if self._immediate and self.is_full:
            raise StopWalker(self._name, f"Full at {len(self)=}")

    def clear(self) -> None:
        """Reset collected items while keeping instance overrides intact"""
        self.items.clear()

    def __len__(self) -> int:
        return len(self.items)

    @overload
    def configure(
        self, *, limit: MayNot[int], immediate: MayNot[bool] = None
    ) -> None:
        """Interrupt by number of collected Items"""

    @overload
    def configure(
        self, *, until: _T.Bool[list[T]], immediate: MayNot[bool] = None
    ) -> None:
        """Interrupt with custom Predicate acting on Bucket Items"""

    @overload
    def configure(self, *, immediate: bool) -> None:
        """Use only the Flag for Immediate Interrupt"""

    def configure(
        self, *, immediate: MayNot[bool] = None, **tkw: _U[UntilInput[T]]
    ) -> None:
        """Override the descriptor's class defaults for this instance only"""
        if (until := _make_until(**tkw)) is not None:
            self._until: _T.Bool = until
        if immediate is not None:
            self._immediate: bool = immediate


class UntilInput[T](TypedDict, total=False, closed=True):
    limit: MayNot[int]
    until: MayNot[_T.Bool[list[T]]]


def _make_until[T](**tkw: _U[UntilInput[T]]) -> MayNot[_T.Bool[list[T]]]:
    # LATER: compare with ._loader.Loader, maybe replace
    if "limit" in tkw and "until" in tkw:
        raise TypeError("Specify either 'limit' or 'until', not both")
    if "until" in tkw:
        return tkw["until"]
    if "limit" in tkw:
        if (limit := tkw["limit"]) is not None and limit > 0:
            return lambda xs: len(xs) >= limit


#  LINE: -- Guards -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# IDEA: class NamedGuard as base with @fmt, SET_NAME_PREFIX,__set_name__?
# - no is_tripped or reset, for that is the protocol


@portlink1(StopGuard)  # TODO: @fmt, add __str__,__repr__
class Collector[T]:
    """Bind Data Bucket with Stop Rule to Walkers"""

    SET_NAME_PREFIX = "_collector_"

    @overload
    def __init__(self, *, limit: int, immediate: bool = False):
        """Interrupt by number of collected Items"""

    @overload
    def __init__(self, *, until: _T.Bool[list[T]], immediate: bool = False):
        """Interrupt with custom Predicate acting on Bucket Items"""

    @overload
    def __init__(self, *, immediate: bool = False):
        """Use only the Flag for Immediate Interrupt"""

    def __init__(self, *, immediate: bool = False, **tkw: _U[UntilInput]):
        """Prepare the predicate for is_tripped and install empty names"""
        self._until: _T.Bool[list[T]] = _make_until(**tkw) or (lambda _: False)
        self._immediate: bool = immediate
        self.name: str = ""
        self._slot: str = ""

    def __set_name__(self, _owner: type, name: str):
        self.name: str = name
        self._slot = f"{self.SET_NAME_PREFIX}{name}"

    def is_tripped(self, owner: Walker[Any]) -> bool:
        return (bucket := self._getbucket(owner)) is not None and bucket.is_full

    def reset(self, owner: Walker[Any]) -> None:
        if (bucket := self._getbucket(owner)) is not None:
            bucket.clear()

    def _getbucket(self, unit: Walker, /) -> MayNot[Bucket[T]]:
        return getattr(unit, self._slot, None)

    def _makebucket(self, unit: Walker, /) -> Bucket[T]:
        return Bucket(unit, self.name, self._until, immediate=self._immediate)

    @overload
    def __get__(self, unit: None, host: type) -> Self:
        """Provide Field on Cls access"""

    @overload
    def __get__(self, unit: Walker, host: type) -> Bucket[T]:
        """Provide Bucket on Instance access"""

    def __get__(self, unit: MayNot[Walker], _host: type) -> Self | Bucket[T]:
        """Provide or install Bucket on Instance"""
        if unit is None:
            return self
        if not hasattr(unit, self._slot):
            setattr(unit, self._slot, self._makebucket(unit))
        return getattr(unit, self._slot)


@portlink1(StopGuard)
class Timeout:
    """Event guard that stops the Walker after Seconds"""

    SET_NAME_PREFIX = "_timeout_"

    def __init__(self, seconds: float) -> None:
        self._seconds: float = seconds
        self.name: str = ""
        self._slot: str = ""

    def __set_name__(self, _owner: type, name: str):
        self.name: str = name
        self._slot = f"{self.SET_NAME_PREFIX}{name}"

    def is_tripped(self, owner: Walker[Any]) -> bool:
        deadline: float | None = getattr(owner, self._slot, None)
        return deadline is not None and time.monotonic() >= deadline

    def reset(self, owner: Walker[Any]) -> None:
        setattr(owner, self._slot, time.monotonic() + self._seconds)


#  LINE: -- main -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# TODO: @fmt, add __str__,__repr__
class Walker[Y]:
    """Iterate over the Target and Collect the Data"""

    _guards: ClassVar[StopGuards] = ()

    def __init_subclass__(cls, **kwargs) -> None:
        """Collect most recent StopGuards from MRO"""
        super().__init_subclass__(**kwargs)  # CHECK:
        guards: _T.StrDict[StopGuard] = {
            name: attr
            for base in reversed(cls.__mro__)
            for name, attr in vars(base).items()
            if isinstance(attr, StopGuard)
        }
        cls._guards: StopGuards = tuple(guards.values())

    def __init__(self) -> None:
        self._running: bool = False
        self._gen: MayNot[Generator[Y]] = None
        self.stopped_by: str = ""

    def stream(self) -> Iterator[Y]:
        """Subclass Hook: Define the Iteration Target"""
        raise NotImplementedError(f"{self} has nothing to Walk...")

    def open(self) -> None:
        """Subclass Hook: Prepare resources on __enter__"""

    def close(self) -> None:
        """Subclass Hook: Tear-down resources on __exit__"""

    def _start(self) -> None:
        """Flush State and Open the Session"""
        for guard in self._guards:
            guard.reset(self)
        self.stopped_by = ""
        self.open()
        self._running = True

    def _finish(self) -> None:
        """Deterministically run 'finally' in stream() and __exit__"""
        if self._gen is not None:
            self._gen.close()
            self._gen = None
        if self._running:
            self._running = False
            self.close()

    def _is_any_guard_tripped(self) -> bool:
        for guard in self._guards:
            if guard.is_tripped(self):
                self.stopped_by = guard.name
                return True
        return False

    def __enter__(self) -> Self:
        """Prepare internal State and all Guards"""
        self._start()
        return self

    def __exit__(self, _type, error: MayNot[BaseException], _tb) -> bool:
        """Handle StopWalker(StopIteration) and tear-down"""
        self._finish()
        if isinstance(error, StopWalker):
            self.stopped_by: str = error.source
            return True  # clean policy interrupt
        return False

    def __iter__(self) -> Iterator[Y]:
        """
        Yield items from stream() until exhausted or StopGuard trips

        - auto-manage open/close lifecycle even outside 'with' blocks
        """
        managed: bool = self._running

        def _run() -> Generator[Y]:
            if not managed:
                self._start()
            try:
                if not self._guards:
                    yield from self.stream()
                    return
                if self._is_any_guard_tripped():
                    return
                for item in self.stream():
                    yield item
                    if self._is_any_guard_tripped():
                        return
            except StopWalker as stop:
                self.stopped_by: str = stop.source
                return
            finally:
                if not managed:
                    self._finish()

        self._gen: Generator[Y] = _run()
        return self._gen


#  LINE: -- Implementation -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class FrameWalker(Walker[tuple[FrameType, str]]):  # MOVE:?
    """Provide and Collect System Frames"""

    OFF_SET = 2  # mark hidden transformations clearly
    frames: Collector[str] = Collector[str](limit=8)
    markers: Collector[str] = Collector[str](
        until=lambda mods: bool(mods and mods[-1].startswith("pytest")),
        immediate=True,
    )
    budget = Timeout(seconds=0.05)

    # FIX: still warning with this:
    # @overload
    # def __init__(self, depth: int = 2, *, limit: int):
    #     """Interrupt by number of collected Items"""
    # @overload
    # def __init__(self, depth: int = 2, *, until: _T.Bool[list[str]]):
    #     """Interrupt with custom Predicate acting on Bucket Items"""
    # @overload
    # def __init__(self, depth: int = 2):
    #     """Use only the Flag for Immediate Interrupt"""
    def __init__(self, depth: int = 2, **tkw: _U[UntilInput]):
        """Set Frame Limit by Number, None for unbound or use default on Cls"""
        super().__init__()
        self._depth: int = depth
        self.frames.configure(**tkw)  # ty:ignore FIX: adapt overload from Collector

    def stream(self) -> Iterator[tuple[FrameType, str]]:
        """Iterate upwards in call stack and provide (frame, module_name)"""
        frame: FrameType = sys._getframe(self._depth + self.OFF_SET)
        try:
            while frame is not None:
                yield frame, frame.f_globals.get("__name__", "<unknown>")
                frame: MayNot[FrameType] = frame.f_back
        finally:
            del frame
