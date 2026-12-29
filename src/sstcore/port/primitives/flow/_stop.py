"""
Iterate over the Target and Collect the Data

- Walker: Iterate precisily
- StopGuard: Interrupt as Field on Walker
  - Collector
     - Bucket: Walker Data
  - Timeout
- StopWalker: Exception

              DependencyLevel.sstcore.port.primitives.flow[0.1.1:0]
"""

__all__: list[str] = [
    "StopGuard",
    "StopGuards",
    "StopWalker",
    "Walking",
    "Bucket",
    "UntilInput",
    "StopBase",
    "Collector",
    "Timeout",
]

import time
import typing as _typing
from typing import Never, Self
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ..._types import _T
from ..._zero import portlink1
from ...empty import MayNot
from ..format import FormatSpec, addfmt

type StopGuards = tuple[StopGuard, ...]


@_typing.runtime_checkable
class StopGuard(_typing.Protocol):
    """Define the minimal Requirements for Fields on Walkers"""

    name: str

    def is_tripped(self, owner: Walking) -> bool:
        """Trigger Signal to abort the Iteration (e.g. bucket full,..)"""

    def reset(self, owner: Walking, /) -> None:
        """Flush the Bucket and any other accumulated Data"""


class StopWalker(Exception):  # noqa:N818
    """Immediately interrupt the iteration (caught by Walker.__exit__)"""

    def __init__(self, source: str, reason: str = ""):
        self.source: str = source
        self.reason: str = reason
        super().__init__(f"{source}: {reason}" if reason else source)


class Walking[Y](_typing.Protocol):  # TODO: @fmt, add __str__,__repr__
    """Iterate over the Target and Collect the Data"""

    def stream(self) -> _T.Yield[Y]:
        """Subclass Hook: Define the Iteration Target"""

    def open(self) -> None:
        """Subclass Hook: Prepare resources on __enter__"""

    def close(self) -> None:
        """Subclass Hook: Tear-down resources on __exit__"""

    def __enter__(self) -> Self:
        """Prepare internal State and all Guards"""

    def __exit__(self, _type, error: MayNot[BaseException], _tb) -> bool:
        """Handle StopWalker(StopIteration) and tear-down"""

    def __iter__(self) -> _T.Yield[Y]:
        """
        Yield items from stream() until exhausted or StopGuard trips

        - auto-manage open/close lifecycle even outside 'with' blocks
        """


#  LINE: -- Data -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class UntilInput[T](TypedDict, total=False, closed=True):
    limit: MayNot[int]
    until: _T.Bool[list[T]]


@addfmt(icon="🪣", sep=", ", str_spec="", repr_spec="v")
class Bucket[T]:
    """Handle per-instance data for Collectors"""

    def __init__(
        self,
        owner: Walking,
        name: str,
        until: _T.Bool[list[T]],
        /,
        *,
        immediate: bool = False,
    ):
        self._owner: Walking = owner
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

    def format_body(self, spec: FormatSpec) -> _T.Yield:
        state: str = "FULL" if self.is_full else f"{len(self)}"
        yield f"{self._name}({state})"
        if spec.verbose:
            yield f"immediate={self._immediate}"
            yield f"items={self.items!r}"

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


#  LINE: -- Guards -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@addfmt(sep=", ", str_spec="", repr_spec="v")
class StopBase:
    SET_NAME_PREFIX = "_timeout_"

    def __set_name__(self, _owner: type, name: str):
        self.name: str = name
        self._slot = f"{self.SET_NAME_PREFIX}{name}"

    def describe(self, owner: Walking) -> _typing.Any:
        """Return a formattable snapshot for `owner` without mutating state."""
        return self


@portlink1(StopGuard)
class Collector[T](StopBase):
    """Bind Data Bucket with Stop Rule to Walkers"""

    icon = "🧲"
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

    def is_tripped(self, owner: Walking) -> bool:
        return (bucket := self._getbucket(owner)) is not None and bucket.is_full

    def reset(self, owner: Walking) -> None:
        if (bucket := self._getbucket(owner)) is not None:
            bucket.clear()

    def _getbucket(self, unit: Walking, /) -> MayNot[Bucket[T]]:
        return getattr(unit, self._slot, None)

    def _makebucket(self, unit: Walking, /) -> Bucket[T]:
        return Bucket(unit, self.name, self._until, immediate=self._immediate)

    def describe(self, owner: Walking) -> _typing.Any:
        return (
            bucket if (bucket := self._getbucket(owner)) is not None else self
        )

    def format_body(self, spec: FormatSpec) -> _T.Yield[str]:
        yield self.name or "<unbound>"
        if spec.verbose:
            yield f"immediate={self._immediate}"

    @_typing.overload
    def __get__(self, unit: None, host: type) -> Self:
        """Provide Field on Cls access"""

    @_typing.overload
    def __get__(self, unit: Walking, host: type) -> Bucket[T]:
        """Provide Bucket on Instance access"""

    def __get__(self, unit: MayNot[Walking], _host: type) -> Self | Bucket[T]:
        """Provide or install Bucket on Instance"""
        if unit is None:
            return self
        if not hasattr(unit, self._slot):
            setattr(unit, self._slot, self._makebucket(unit))
        return getattr(unit, self._slot)


@portlink1(StopGuard)
class Timeout(StopBase):
    """Event guard that stops the Walker after Seconds"""

    icon = "⏱"
    SET_NAME_PREFIX = "_timeout_"

    def __init__(self, seconds: float) -> None:
        self._seconds: float = seconds
        self.name: str = ""
        self._slot: str = ""

    def is_tripped(self, owner: Walking) -> bool:
        deadline: float | None = getattr(owner, self._slot, None)
        return deadline is not None and time.monotonic() >= deadline

    def reset(self, owner: Walking) -> None:
        setattr(owner, self._slot, time.monotonic() + self._seconds)

    def describe(self, owner: Walking) -> _typing.Any:
        if (deadline := getattr(owner, self._slot, None)) is None:
            return self
        remaining = max(0.0, deadline - time.monotonic())
        return f"{self.name}({remaining:.2f}s/{self._seconds:g}s)"

    def format_body(self, _spec: FormatSpec) -> _T.Yield[str]:
        name: str = self.name or "<unbound>"
        yield f"{name}={self._seconds:g}s"
