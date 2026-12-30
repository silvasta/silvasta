import time
from types import SimpleNamespace

import pytest

from sstcore.port.primitives.flow._stop import Collector, StopWalker, Timeout
from sstcore.port.primitives.flow._walk import Walker, _WalkerState


class _CountingWalker(Walker[int]):
    def __init__(self, count: int = 5):
        super().__init__()
        self.count = count
        self.events: list[str] = []

    def open(self) -> None:
        self.events.append("open")

    def close(self) -> None:
        self.events.append("close")

    def stream(self):
        try:
            for i in range(self.count):
                yield i
        finally:
            self.events.append("stream_finally")


class _CollectedWalker(_CountingWalker):
    seen: Collector[int] = Collector(limit=2)

    def stream(self):
        try:
            for i in range(self.count):
                self.seen.add(i)
                yield i
        finally:
            self.events.append("stream_finally")


class TestWalkerBasics:
    def test_base_stream_raises_not_implemented(self):
        w = Walker()
        with pytest.raises(NotImplementedError):
            list(w)

    def test_unmanaged_iteration_lifecycle(self):
        w = _CountingWalker(3)
        assert w.icon == "○"
        assert "idle" in str(w)

        result = list(w)
        assert result == [0, 1, 2]
        assert w.events == ["open", "stream_finally", "close"]
        assert w.stopped_by == ""
        assert w.icon == "○"

    def test_managed_with_block_lifecycle_and_early_break(self):
        w = _CountingWalker(10)
        collected = []
        with w:
            assert w.icon == "▶"
            assert "running" in str(w)
            for item in w:
                collected.append(item)
                if item == 2:
                    break
            # Still running until __exit__
            assert "close" not in w.events

        assert collected == [0, 1, 2]
        assert w.events == ["open", "stream_finally", "close"]
        assert w.icon == "○"

    def test_non_stopwalker_exception_propagates_and_closes(self):
        w = _CountingWalker(5)
        with pytest.raises(ValueError, match="boom"):
            with w:
                for _ in w:
                    raise ValueError("boom")

        assert "stream_finally" in w.events
        assert "close" in w.events
        assert w.stopped_by == ""


class TestWalkerGuards:
    def test_collector_guard_stops_after_limit(self):
        w = _CollectedWalker(10)
        result = list(w)
        assert result == [0, 1]
        assert w.seen.items == [0, 1]
        assert w.stopped_by == "seen"
        assert w.icon == "■"
        assert "stopped(seen)" in str(w)

    def test_guard_tripped_before_first_item(self):
        w = _CollectedWalker(10)
        w.seen.configure(limit=0)
        result = list(w)
        assert result == []
        assert w.stopped_by == "seen"

    def test_immediate_stopwalker_inside_stream(self):
        w = _CollectedWalker(10)
        w.seen.configure(limit=2, immediate=True)
        # On i=1, seen.add(1) immediately raises StopWalker before yielding 1
        result = list(w)
        assert result == [0]
        assert w.seen.items == [0, 1]
        assert w.stopped_by == "seen"

    def test_immediate_stopwalker_in_consumer_caught_by_with_block(self):
        class _ManualWalker(Walker[int]):
            seen: Collector[int] = Collector(limit=2, immediate=True)

            def stream(self):
                yield from range(5)

        w = _ManualWalker()
        out = []
        with w:
            for item in w:
                w.seen.add(item)
                out.append(item)

        assert out == [0]
        assert w.seen.items == [0, 1]
        assert w.stopped_by == "seen"

    def test_reiteration_resets_guards_and_stopped_by(self):
        w = _CollectedWalker(10)
        assert list(w) == [0, 1]
        assert w.stopped_by == "seen"

        w.seen.configure(limit=None)
        assert list(w) == list(range(10))
        assert w.stopped_by == ""

    def test_mro_guard_inheritance_and_override(self):
        class Base(Walker[int]):
            a: Collector[int] = Collector(limit=1)
            b: Collector[int] = Collector(limit=2)

        class Child(Base):
            a: Collector[int] = Collector(limit=5)
            c: Timeout = Timeout(10.0)

        names = [g.name for g in Child._guards]
        assert names == ["a", "b", "c"]
        # Child's 'a' must override Base's 'a'
        assert Child._guards[0] is Child.a
        assert Child._guards[0] is not Base.a

    def test_timeout_guard_interrupts_walk(self, monkeypatch):
        now = [0.0]
        monkeypatch.setattr(time, "monotonic", lambda: now[0])

        class _TimedWalker(Walker[int]):
            limit_t: Timeout = Timeout(2.0)

            def stream(self):
                for i in range(10):
                    now[0] += 1.0
                    yield i

        w = _TimedWalker()
        assert list(w) == [0, 1]
        assert w.stopped_by == "limit_t"

    def test_custom_guard_without_describe_formats_in_repr(self):
        class _MinimalGuard:
            name = "custom"

            def is_tripped(self, owner) -> bool:
                return False

            def reset(self, owner, /) -> None:
                pass

        class _W(Walker[int]):
            g = _MinimalGuard()

            def stream(self):
                yield 1

        w = _W()
        assert "custom" in repr(w)


class TestWalkerStateEnum:
    def test_valid_transitions(self):
        count = SimpleNamespace(
            reset=lambda: 0,
            is_ok=True,
            __bool__=lambda self: False,
        )
        s = _WalkerState.INIT.start(count)
        assert s is _WalkerState.RUN
        s = s.end()
        assert s is _WalkerState.END
        assert s.finish(count) is None

    def test_invalid_transitions_raise(self):
        with pytest.raises(RuntimeError, match="already started"):
            _WalkerState.RUN.start(1)

        bad_count = SimpleNamespace(reset=lambda: 3, is_ok=False)
        with pytest.raises(RuntimeError, match="Bad Enter state"):
            _WalkerState.INIT.start(bad_count)

        with pytest.raises(RuntimeError, match="Bad Exit state"):
            _WalkerState.INIT.end()

        with pytest.raises(RuntimeError, match="Not already finished"):
            _WalkerState.RUN.finish(SimpleNamespace(is_ok=True))

        with pytest.raises(RuntimeError, match="Not already finished"):
            _WalkerState.END.finish(bad_count)
