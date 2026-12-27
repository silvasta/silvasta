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
    "StopGuard",
    "StopGuards",
    "StopWalker",
    "Bucket",
    "UntilInput",
    "StopBase",
    "Collector",
    "Timeout",
]

import time
import typing as _typing
from collections.abc import Generator, Iterator
from enum import Enum, auto
from typing import Any, ClassVar, Never, Self
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ..._types import Types as _T  # noqa:N814
from ..._zero import portlink1
from ...empty import MayNot

type StopGuards = tuple[StopGuard, ...]


@_typing.runtime_checkable
class StopGuard(_typing.Protocol):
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


class UntilInput[T](TypedDict, total=False, closed=True):
    limit: MayNot[int]
    until: _T.Bool[list[T]]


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

    @_typing.overload
    def configure(
        self, *, limit: MayNot[int], immediate: MayNot[bool] = None
    ) -> None:
        """Interrupt by number of collected Items"""

    @_typing.overload
    def configure(
        self, *, until: _T.Bool[list[T]], immediate: MayNot[bool] = None
    ) -> None:
        """Interrupt with custom Predicate acting on Bucket Items"""

    @_typing.overload
    def configure(self, *, immediate: bool) -> None:
        """Use only the Flag for Immediate Interrupt"""

    @_typing.overload
    def configure(
        self, *, immediate: MayNot[bool] = None, **tkw: _U[UntilInput[T]]
    ) -> Never: ...
    def configure(
        self, *, immediate: MayNot[bool] = None, **tkw: _U[UntilInput[T]]
    ) -> None:
        """Override the descriptor's class defaults for this instance only"""
        if (until := _make_until(**tkw)) is not None:
            self._until: _T.Bool = until
        if immediate is not None:
            self._immediate: bool = immediate


def _make_until[T](**tkw: _U[UntilInput[T]]) -> MayNot[_T.Bool[list[T]]]:
    if "limit" in tkw and "until" in tkw:
        raise TypeError("Specify either 'limit' or 'until', not both")
    if "until" in tkw:
        return tkw["until"]
    if "limit" in tkw:
        return (
            (lambda _: False)
            if (limit := tkw["limit"]) is None
            else (lambda xs: len(xs) >= limit)
        )


class _WalkerState(Enum):  # TODO: when it grows more complex
    """Govern the Walker Transition and States"""

    INIT = auto()
    RUN = auto()
    END = auto()

    def start(self, count: Any) -> _WalkerState:
        if self is self.RUN and bool(count):
            raise RuntimeError("Walker has already started")
        if self is self.INIT and (counter := count.reset()):
            raise RuntimeError(f"Bad Enter state: {counter}")
        return self.RUN

    def end(self) -> _WalkerState:
        if self is self.RUN:
            return self.END
        raise RuntimeError(f"Bad Exit state: {self}")

    def finish(self, count: Any) -> None | Never:
        if not (self == self.END and count.is_ok):
            raise RuntimeError(f"{self} Not already finished! {count}")


#  LINE: -- Guards -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class StopBase:  # TODO: @fmt, add __str__,__repr__
    SET_NAME_PREFIX = "_timeout_"

    def __set_name__(self, _owner: type, name: str):
        self.name: str = name
        self._slot = f"{self.SET_NAME_PREFIX}{name}"


@portlink1(StopGuard)
class Collector[T](StopBase):
    """Bind Data Bucket with Stop Rule to Walkers"""

    SET_NAME_PREFIX = "_collector_"

    @_typing.overload
    def __init__(self, *, limit: MayNot[int], immediate: bool = False):
        """Interrupt by number of collected Items"""

    @_typing.overload
    def __init__(self, *, until: _T.Bool[list[T]], immediate: bool = False):
        """Interrupt with custom Predicate acting on Bucket Items"""

    @_typing.overload
    def __init__(self, *, immediate: bool = False):
        """Use only the Flag for Immediate Interrupt"""

    def __init__(self, *, immediate: bool = False, **tkw: _U[UntilInput]):
        """Prepare the predicate for is_tripped and install empty names"""
        self._until: _T.Bool[list[T]] = _make_until(**tkw) or (lambda _: False)
        self._immediate: bool = immediate
        self.name: str = ""
        self._slot: str = ""

    def is_tripped(self, owner: Walker[Any]) -> bool:
        return (bucket := self._getbucket(owner)) is not None and bucket.is_full

    def reset(self, owner: Walker[Any]) -> None:
        if (bucket := self._getbucket(owner)) is not None:
            bucket.clear()

    def _getbucket(self, unit: Walker, /) -> MayNot[Bucket[T]]:
        return getattr(unit, self._slot, None)

    def _makebucket(self, unit: Walker, /) -> Bucket[T]:
        return Bucket(unit, self.name, self._until, immediate=self._immediate)

    @_typing.overload
    def __get__(self, unit: None, host: type) -> Self:
        """Provide Field on Cls access"""

    @_typing.overload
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
class Timeout(StopBase):
    """Event guard that stops the Walker after Seconds"""

    SET_NAME_PREFIX = "_timeout_"

    def __init__(self, seconds: float) -> None:
        self._seconds: float = seconds
        self.name: str = ""
        self._slot: str = ""

    def is_tripped(self, owner: Walker[Any]) -> bool:
        deadline: float | None = getattr(owner, self._slot, None)
        return deadline is not None and time.monotonic() >= deadline

    def reset(self, owner: Walker[Any]) -> None:
        setattr(owner, self._slot, time.monotonic() + self._seconds)


#  LINE: -- main -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class Walker[Y]:  # TODO: @fmt, add __str__,__repr__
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
