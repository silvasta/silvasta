"""
Iterate over the Target and Collect the Data

- Walker: Iterate precisily
- StopGuard: Interrupt as Field on Walker
  - Collector
     - Bucket: Walker Data
  - Timeout
- StopWalker: Exception

              DependencyLevel.sstcore.port.primitives.flow[0.1.1:1]
"""

__all__: list[str] = [
    "Walker",
]

from collections.abc import Generator, Iterator
from enum import Enum, auto
from typing import Any, ClassVar, Never, Self

from ...walking import _WT
from ...zero import _T, May
from ..format import FormatSpec, addfmt
from ._collect import StopGuard, StopWalker


@addfmt(sep=" | ", str_spec="", repr_spec="v")
class Walker[Y]:  # IMPORTANT: use this for port.link._operate.Reflect.Collector
    _guards: ClassVar[_WT.StopGuards] = ()

    def __init_subclass__(cls, **kwargs) -> None:
        """Collect most recent StopGuards from MRO"""
        super().__init_subclass__(**kwargs)  # TODO: **ckw:ClsInputOpen|Closed
        guards: _T.StrDict[StopGuard] = {
            name: attr
            for base in reversed(cls.__mro__)
            for name, attr in vars(base).items()
            if isinstance(attr, StopGuard)
        }
        cls._guards: _WT.StopGuards = tuple(guards.values())

    def __init__(self) -> None:
        self._running: bool = False
        self._gen: May[Generator[Y]] = None
        self.stopped_by: str = ""

    def stream(self) -> Iterator[Y]:
        raise NotImplementedError(f"{self} has nothing to Walk...")

    def open(self) -> None: ...

    def close(self) -> None: ...

    def _start(self) -> None:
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

    def _format_details(self, _spec: FormatSpec, /) -> Iterator[str]:
        """Subclass hook: yield extra fields for verbose rendering."""
        return iter(())

    @property
    def icon(self) -> str:
        if self._running:
            return "▶"
        return "■" if self.stopped_by else "○"

    def format_body(self, spec: FormatSpec) -> Iterator[Any]:
        if self._running:
            yield "running"
        elif self.stopped_by:
            yield f"stopped({self.stopped_by})"
        else:
            yield "idle"

        if spec.verbose:
            yield from self._format_details(spec)
            for guard in self._guards:
                if hasattr(guard, "describe"):
                    yield guard.describe(self)  # ty:ignore
                else:
                    yield guard.name

    def __enter__(self) -> Self:
        self._start()
        return self

    def __exit__(self, _type, error: May[BaseException], _tb) -> bool:
        self._finish()
        if isinstance(error, StopWalker):
            self.stopped_by: str = error.source
            return True  # clean policy interrupt
        return False

    def __iter__(self) -> Iterator[Y]:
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
