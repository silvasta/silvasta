from typing import Self

from ..empty import MayNot
from ._walker import WalkerState


class StopWalkerIteration(StopIteration):
    """Raised when a Walker policy (limit, predicate) halts iteration."""


class Counter:
    def __init__(self, limit: MayNot[int], min: int = 0) -> None:
        self._limit: int | None = limit
        self._count: int = 0
        self._min: int = min

    @property
    def is_full(self) -> bool:
        return self._limit is not None and self._count >= self._limit

    @property
    def is_ok(self) -> bool:
        return self._count >= self._min

    def __call__(self) -> int:
        if self.is_full:
            raise StopWalkerIteration(self)
        self._count += 1
        return self._count


class Walker[Y, S]:
    def __init__(self, limit: MayNot[int] = None) -> None:
        self._count = Counter(limit)
        self._data: list[S] = []
        self._state: WalkerState = WalkerState.INIT

    def __enter__(self) -> Self:
        next_state = self._state.start(self._count)
        try:
            self.open()
        except BaseException:
            self.close()
            raise
        self._state = next_state
        return self

    def __exit__(
        self,
        _type: type[BaseException] | None,
        error: BaseException | None,
        _tb: object,
    ) -> bool:
        try:
            self.close()
        finally:
            self._state = self._state.end()

        if isinstance(error, StopWalkerIteration):
            return True  # policy stop: suppress cleanly
        if error is None:
            return False
        return self.catch(error)

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> Y:
        if self._state is not WalkerState.RUN:
            raise RuntimeError(f"Cannot iterate Walker in state {self._state}")
        if self._count.is_full:
            raise StopWalkerIteration(self._count)
        return self.step()

    def collect(self, value: S) -> None:
        """Accept an item inside a `for` loop without pulling an extra step."""
        self._count()
        self._data.append(value)

    def send(self, value: S | None) -> Y:
        """Accept an item and immediately pull the next step."""
        if value is not None:
            self.collect(value)
        return self.__next__()

    def catch(self, error: BaseException) -> bool:
        """Override to suppress specific errors; propagates by default."""
        return False

    def open(self) -> None:
        """Prepare the Setup on Enter"""

    def close(self) -> None:
        """Terminate the Setup on Exit"""

    def step(self) -> Y:
        """Execute the next Iteration"""
        raise NotImplementedError
