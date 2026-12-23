"""
Generator Experiments

...
"""

from collections.abc import Generator
from contextlib import closing
from enum import Enum, auto
from typing import Any, Never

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


class _WalkerState(Enum):  # EXTRACT: when it grows more complex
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
