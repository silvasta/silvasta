"""
Generator Experiments

...
"""

import sys
from abc import ABC, abstractmethod
from collections.abc import Generator
from contextlib import closing
from itertools import islice
from types import FrameType
from typing import Literal, Self
from typing import Unpack as _U  # noqa:N814

from .._types import Types as _T  # noqa:N814
from ..empty import MayNot
from ._define import LinkInput as _LI  # noqa:N814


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
            # EXTRACT: advance pattern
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
    with closing(gen):  # EXTRACT: closing
        try:
            item: YieldT = next(gen)
            while True:
                feedback: SendT = _process(item)
                item: YieldT = gen.send(feedback)
        except StopIteration as done:
            return done.value  # EXTRACT: return value!


def _skip_internal(skip: bool, package: str = "", /) -> _T.Bool[str]:
    if skip or not (pkg := package or __package__ or ""):
        return lambda _: False
    prefixed: str = f"{pkg}." if pkg else ""
    return lambda mod: mod == pkg or bool(mod.startswith(prefixed))


def _compose_frames(
    frames: list[str],
    reverse: bool = True,
    **_,  # IDEA: tkw drop
) -> str:
    return "\n".join(
        f"  {i}. {step}"
        for i, step in enumerate(reversed(frames) if reverse else frames, 1)
    )


def _render_frame(mod: str, frame: FrameType, /) -> str:
    return f"{mod}.{frame.f_code.co_name}:{frame.f_lineno}"


def _skip_frozen(skip: bool, /) -> _T.Bool[FrameType]:
    if skip:
        return lambda _: False
    return lambda frame: frame.f_code.co_filename.startswith("<frozen ")


def _get_frame_mod(limit: int, depth: int, /) -> _T.Yield2[FrameType, str]:
    frame: FrameType = sys._getframe(depth)
    frames: int = 0
    while frame is not None and frames < limit:
        yield frame, frame.f_globals.get("__name__", "<unknown>")
        frame: MayNot[FrameType] = frame.f_back
        frames += 1


def format_frames(
    limit: int = 8, *, compose: bool = True, **tkw: _U[_LI.FormatFrame]
) -> str | list[str]:
    """Walk the call stack and return a numbered multi-line trace."""

    skip_internal: _T.Bool[str] = _skip_internal(tkw.get("skip_internal", True))
    skip_frozen: _T.Bool[FrameType] = _skip_frozen(tkw.get("skip_frozen", True))
    frames: list[str] = [
        _render_frame(mod, frame)
        for frame, mod in _get_frame_mod(limit, tkw.get("depth", 2))
        if not skip_internal(mod) and not skip_frozen(frame)
    ]
    return _compose_frames(frames, **tkw) if compose else frames


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class WalkerStopIteration(StopIteration): ...


class Walker[T](ABC):
    """Reusable context-managed iterator with comprehension-friendly feedback."""

    def __init__(self, limit: int | None = None) -> None:
        self._limit: int | None = limit
        self._accepted: int = 0
        self._running: bool = False
        self._data: list[T] = []

    def _open(self) -> None:  # noqa: B027
        """Acquire resources or initialize cursors."""

    def _close(self) -> None:  # noqa: B027
        """Release resources cleanly."""

    @abstractmethod
    def _step(self) -> T:
        """Return the next item, or raise StopIteration when exhausted."""

    def __enter__(
        self,
        # AI: is a value here ever reasonable/possible?
    ) -> Self:
        if bool(self):
            raise RuntimeError("Walker has already started")
        self._accepted = 0
        self._running = True
        self._open()
        return self

    def __exit__(self, _type, error: MayNot[Exception], _tb) -> bool:
        self._close()
        # AI: can the StopIteration be derived like any other Exception?
        return isinstance(error, WalkerStopIteration)

    def __iter__(self) -> Self:
        return self

    def send(self): ...  # noqa:B027 # NEXT:

    @property
    def limit_ok(self) -> bool:
        return self._limit is None or self._limit <= self._accepted

    def __bool__(self):  # AI: any traps or hidden issues with using that?
        """Still in Walking Mode?"""
        return self._running and self.limit_ok

    def __next__(self) -> T:
        if not bool(self):
            # AI: how does it work with the StopIteration.value?
            raise StopIteration("\n".join(f"{line}" for line in self._data))
        self._data.append(step := self._step())
        return step

    def report(self):
        # AI:the other idea is something like this, but when to call?
        "\n".join(f"{line}" for line in self._data)

    def take(self) -> Literal[True]:
        """Record an accepted item; next iteration stops once limit is hit."""
        self._accepted += 1
        return True

    def stop(self, *, keep: bool = False) -> bool:
        """Stop walking after this item (works for non-countable conditions)."""
        self._running = False
        return keep


class FrameWalkerABC(Walker[tuple[FrameType, str]]):
    def __init__(self, limit: int | None = None, depth: int = 2, /) -> None:
        super().__init__(limit)
        self._depth: int = depth
        self._frame: FrameType | None = None

    def _open(self) -> None:
        # +2 accounts for __enter__ -> _open on the call stack
        self._frame = sys._getframe(self._depth + 2)

    def _close(self) -> None:
        self._frame = None

    def _step(self) -> tuple[FrameType, str]:
        if self._frame is None:
            raise StopIteration
        frame = self._frame
        self._frame = frame.f_back
        return frame, frame.f_globals.get("__name__", "<unknown>")


def format_frames_abc(
    limit: int = 8, *, compose: bool = True, **tkw: _U[_LI.FormatFrame]
) -> str | list[str]:
    skip_internal: _T.Bool = _skip_internal(tkw.get("skip_internal", True))
    skip_frozen: _T.Bool = _skip_frozen(tkw.get("skip_frozen", True))

    with FrameWalkerABC(limit, tkw.get("depth", 2)) as walk:
        frames: list[str] = [
            _render_frame(mod, frame)
            for frame, mod in walk
            if not skip_internal(mod) and not skip_frozen(frame) and walk.take()
        ]
    return _compose_frames(frames, **tkw) if compose else frames


def _format_frames(
    limit: int = 8, *, compose: bool = True, **tkw: _U[_LI.FormatFrame]
) -> str | list[str]:
    skip_internal: _T.Bool = _skip_internal(tkw.get("skip_internal", True))
    skip_frozen: _T.Bool = _skip_frozen(tkw.get("skip_frozen", True))

    with closing(thing=_iter_frame_mods(tkw.get("depth", 2))) as stream:
        rendered: Generator[str] = (
            _render_frame(mod, frame)
            for frame, mod in stream
            if not skip_internal(mod) and not skip_frozen(frame)
        )
        frames: list[str] = list(islice(rendered, limit))

    return _compose_frames(frames, **tkw) if compose else frames


def _iter_frame_mods(depth: int, /) -> Generator[tuple[FrameType, str]]:
    """Yield (frame, module_name) pairs up the call stack, releasing frames on exit."""
    frame: MayNot[FrameType] = sys._getframe(depth)
    try:
        while frame is not None:
            mod: str = frame.f_globals.get("__name__", "<unknown>")
            yield frame, mod
            frame = frame.f_back
    finally:
        del frame
