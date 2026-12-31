"""
Iterate over the Target and Collect the Data

- NO INTERNAL IMPORTS HERE EXCEPT ZERO THIS IS USED IN LABOR

- Walker: Iterate precisily
- StopGuard: Interrupt as Field on Walker
  - Collector
     - Bucket: Walker Data
  - Timeout
- StopWalker: Exception

                  DependencyLevel.sstcore.port.primitives.flow[0.0]
"""

__all__: list[str] = [
    "Walking",
    "StopGuard",
    "StopWalker",
    "WalkerTypes",
]
import typing as _typing
from typing import Self

from typing_extensions import TypedDict

from .zero import _T, LockedClsMeta, May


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


class Walking[Y](_typing.Protocol):
    """Iterate over the Target and Collect the Data"""

    def stream(self) -> _T.Yield[Y]:
        """Subclass Hook: Define the Iteration Target"""

    def open(self) -> None:
        """Subclass Hook: Prepare resources on __enter__"""

    def close(self) -> None:
        """Subclass Hook: Tear-down resources on __exit__"""

    def __enter__(self) -> Self:
        """Prepare internal State and all Guards"""

    def __exit__(self, _type, error: May[BaseException], _tb) -> bool:
        """Handle StopWalker(StopIteration) and tear-down"""

    def __iter__(self) -> _T.Yield[Y]:
        """
        Yield items from stream() until exhausted or StopGuard trips

        - auto-manage open/close lifecycle even outside 'with' blocks
        """


class WalkerTypes(metaclass=LockedClsMeta):
    # NOTE: high probability to grow soon by many typed kwargs
    """Collect the Walker Type Definitions, Inputs and Params"""

    type StopGuards = tuple[StopGuard, ...]

    class Until[T](TypedDict, total=False, closed=True):
        # TODO: improve
        limit: May[int]
        until: _T.Bool[list[T]]


_WT = WalkerTypes
