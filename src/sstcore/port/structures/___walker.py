"""
Generator Experiments

...
"""

from collections.abc import Generator
from contextlib import closing
from enum import Enum, auto
from typing import Never, Self

from ..empty import MayNot

#  LINE: -- Theory -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _should_stop(_feedback): ...
def _build_summary(_state, _feedback): ...
def _advance(_state, _feedback): ...
def producer_template[YieldT, SendT, ReturnT](
    initial_state: YieldT, /
) -> Generator[YieldT, SendT, ReturnT]:
    """Generic bidirectional generator template (Python 3.14)."""
    state: YieldT = initial_state
    try:
        while True:
            feedback: SendT = yield state
            if _should_stop(feedback):  # IDEA: compose here
                return _build_summary(state, feedback)  # StopIteration.value
            state: YieldT = _advance(state, feedback)
    finally:
        del state


def _process(_item): ...
def drive_generator[YieldT, SendT, ReturnT](
    gen: Generator[YieldT, SendT, ReturnT],
) -> ReturnT | None:
    """Consumer loop that primes, sends feedback, and ensures cleanup."""
    with closing(gen):
        try:
            item: YieldT = next(gen)
            while True:
                feedback: SendT = _process(item)
                item: YieldT = gen.send(feedback)
        except StopIteration as done:
            return done.value


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class StopWalkerIteration(StopIteration):
    """NameSpace for custom stops"""


class Counter:
    def __init__(self, limit: MayNot[int], min: int = 0):
        self._limit: int | None = limit
        self._count: int = 0
        self._min: int = min

    @property
    def is_full(self) -> bool:
        return self._limit is not None and self._count >= self._limit

    @property
    def is_ok(self) -> bool:
        return self._count >= self._min

    def reset(self) -> int:
        count: int = self._count
        self._count = 0
        return count

    def __call__(self) -> int:
        return self.__next__()

    def __next__(self) -> int:
        if self.is_full:
            raise StopIteration
        self._count += 1
        return self._count

    def __iter__(self) -> Self:
        return self

    def __bool__(self):
        return bool(self._count)

    @property
    def num(self) -> str:  # LATER: format_spec:q
        return f"{self._count}{f'/{self._limit}' if self._limit is not None else ''}"

    def __str__(self):
        return f"{type(self).__name__}[{self.num}]"

    def __repr__(self):
        return f"{self}({vars(self)})"


class WalkerState(Enum):
    # EXTRACT: especially useful when it grows more complex!
    """Govern the Walker Transition and States"""

    INIT = auto()
    RUN = auto()
    END = auto()

    def start(self, count: Counter) -> WalkerState:
        if self is self.RUN and bool(count):
            raise RuntimeError("Walker has already started")
        if self is self.INIT and (counter := count.reset()):
            raise RuntimeError(f"Bad Enter state: {counter}")
        return self.RUN

    def end(self) -> WalkerState:
        if self is self.RUN:
            return self.END
        raise RuntimeError(f"Bad Exit state: {self}")

    def finish(self, count: Counter) -> None | Never:
        if not (self == self.END and count.is_ok):
            raise RuntimeError(f"{self} Not already finished! {count}")


class Walker[Y, S]:
    """Define the Frame for walking and collecting Data"""

    def __init__(self, limit: MayNot[int] = None) -> None:
        self._count = Counter(limit)
        self._data: list[S] = []
        self._state: WalkerState = WalkerState.INIT

    @property
    def count(self) -> Counter:
        return self._count

    def __enter__(self) -> Self:
        self._state: WalkerState = self._state.start(self._count)
        self.open()
        return self

    def __exit__(self, _type, error: MayNot[Exception], _tb) -> bool:
        self._state: WalkerState = self._state.end()
        self.close()
        if isinstance(error, StopWalkerIteration):
            pass
        if isinstance(error, StopIteration):
            pass
        return False if error is None else self.catch(error)

    def __str__(self):
        return f"{type(self).__name__}[{len(self._data)}|{self.count.num}]->{self._state}"

    def __repr__(self):
        return f"{self}({vars(self)})"

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> Y:
        return self.send(None)

    def step(self) -> Y:
        """Execute the next Iteration"""
        raise NotImplementedError

    def open(self) -> None:
        """Prepare the Setup on Enter"""

    def close(self) -> None:
        """Terminate the Setup on Exit"""

    def catch(self, error: Exception) -> bool:
        """Define the behaviour on Error"""
        raise NotImplementedError(error)

    def send(self, value: S | None) -> Y:
        """Record an accepted item; next iteration stops once limit is hit."""
        if value is not None:
            self.count()
            self._data.append(value)
        return self.step()

    def _format(self) -> str:
        """Provide the Text representation of the Data"""
        return "\n".join(f"{line}" for line in self._data)

    def result(self):
        """Assemble the Final Result when the State allows"""
        self._state.finish(self.count)
        return self._format()
