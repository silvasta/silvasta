import time

import pytest

from sstcore.port.primitives.flow._stop import (
    Bucket,
    Collector,
    StopBase,
    StopGuard,
    StopWalker,
    Timeout,
    _make_until,
)
from sstcore.port.primitives.flow._walk import Walker


class _DummyWalker(Walker[int]):
    items_col: Collector[int] = Collector(limit=2)
    deadline: Timeout = Timeout(5.0)

    def stream(self):
        yield from range(5)


# ---------------------------------------------------------------------------
# StopWalker & _make_until
# ---------------------------------------------------------------------------


class TestStopWalker:
    def test_message_with_reason(self):
        err = StopWalker("items", "Full at len=2")
        assert err.source == "items"
        assert err.reason == "Full at len=2"
        assert str(err) == "items: Full at len=2"

    def test_message_without_reason(self):
        err = StopWalker("timeout")
        assert err.source == "timeout"
        assert err.reason == ""
        assert str(err) == "timeout"


class TestMakeUntil:
    def test_empty_returns_none(self):
        assert _make_until() is None

    def test_both_limit_and_until_raises(self):
        with pytest.raises(TypeError, match="either 'limit' or 'until'"):
            _make_until(limit=3, until=lambda xs: bool(xs))

    def test_limit_none_never_trips(self):
        pred = _make_until(limit=None)
        assert pred is not None
        assert pred([]) is False
        assert pred(list(range(100))) is False

    def test_limit_int(self):
        pred = _make_until(limit=2)
        assert pred is not None
        assert pred([]) is False
        assert pred([1]) is False
        assert pred([1, 2]) is True
        assert pred([1, 2, 3]) is True

    def test_limit_zero_trips_immediately(self):
        pred = _make_until(limit=0)
        assert pred is not None
        assert pred([]) is True

    def test_custom_until(self):
        pred = _make_until(until=lambda xs: sum(xs) >= 10)
        assert pred is not None
        assert pred([4, 5]) is False
        assert pred([4, 6]) is True


# ---------------------------------------------------------------------------
# Bucket
# ---------------------------------------------------------------------------


class TestBucket:
    def test_add_len_is_full_and_clear(self):
        owner = _DummyWalker()
        bucket: Bucket[int] = Bucket(owner, "nums", lambda xs: len(xs) >= 2)

        assert len(bucket) == 0
        assert bucket.is_full is False

        bucket.add(10)
        assert len(bucket) == 1
        assert bucket.is_full is False

        bucket.add(20)
        assert len(bucket) == 2
        assert bucket.is_full is True
        assert bucket.items == [10, 20]

        bucket.clear()
        assert len(bucket) == 0
        assert bucket.is_full is False

    def test_immediate_raises_stop_walker_on_full(self):
        owner = _DummyWalker()
        bucket: Bucket[int] = Bucket(
            owner, "nums", lambda xs: len(xs) >= 2, immediate=True
        )
        bucket.add(1)
        with pytest.raises(StopWalker) as exc_info:
            bucket.add(2)

        assert exc_info.value.source == "nums"
        assert "2" in exc_info.value.reason
        assert bucket.items == [1, 2]

    def test_configure_overrides_and_survives_clear(self):
        owner = _DummyWalker()
        bucket: Bucket[int] = Bucket(owner, "nums", lambda xs: len(xs) >= 5)

        bucket.configure(limit=1, immediate=True)
        with pytest.raises(StopWalker):
            bucket.add(99)

        bucket.clear()
        # Instance overrides must survive clear()
        with pytest.raises(StopWalker):
            bucket.add(100)

        # Override to unbounded and non-immediate
        bucket.clear()
        bucket.configure(limit=None, immediate=False)
        for i in range(10):
            bucket.add(i)
        assert bucket.is_full is False

    def test_configure_with_until(self):
        owner = _DummyWalker()
        bucket: Bucket[str] = Bucket(owner, "tags", lambda _: False)
        bucket.configure(until=lambda xs: "STOP" in xs)

        bucket.add("a")
        assert bucket.is_full is False
        bucket.add("STOP")
        assert bucket.is_full is True

    def test_configure_rejects_limit_and_until(self):
        owner = _DummyWalker()
        bucket: Bucket[int] = Bucket(owner, "nums", lambda _: False)
        with pytest.raises(TypeError):
            bucket.configure(limit=1, until=lambda xs: True)

    def test_formatting_str_and_repr(self):
        owner = _DummyWalker()
        bucket: Bucket[int] = Bucket(owner, "nums", lambda xs: len(xs) >= 1)

        assert "nums(0)" in str(bucket)
        assert "immediate=False" in repr(bucket)

        bucket.add(42)
        assert "nums(FULL)" in str(bucket)
        assert "[42]" in repr(bucket)


# ---------------------------------------------------------------------------
# Collector
# ---------------------------------------------------------------------------


class TestCollector:
    def test_implements_stop_guard_protocol(self):
        assert isinstance(_DummyWalker.items_col, StopGuard)

    def test_descriptor_class_vs_instance_isolation(self):
        assert isinstance(_DummyWalker.items_col, Collector)

        w1, w2 = _DummyWalker(), _DummyWalker()
        b1, b2 = w1.items_col, w2.items_col

        assert isinstance(b1, Bucket)
        assert b1 is not b2
        assert w1.items_col is b1  # cached on instance

        b1.add(1)
        assert b1.items == [1]
        assert b2.items == []

    def test_is_tripped_and_reset_without_eager_bucket_creation(self):
        w = _DummyWalker()
        desc = _DummyWalker.items_col

        # Accessing descriptor methods before bucket access should not fail or trip
        assert desc.is_tripped(w) is False
        assert desc.describe(w) is desc
        desc.reset(w)
        assert not hasattr(w, desc._slot)

        w.items_col.add(1)
        w.items_col.add(2)
        assert desc.is_tripped(w) is True
        assert isinstance(desc.describe(w), Bucket)

        desc.reset(w)
        assert desc.is_tripped(w) is False
        assert w.items_col.items == []

    def test_unbound_formatting(self):
        col = Collector(limit=3, immediate=True)
        assert "<unbound>" in str(col)
        assert "immediate=True" in repr(col)


# ---------------------------------------------------------------------------
# Timeout
# ---------------------------------------------------------------------------


class TestTimeout:
    def test_implements_stop_guard_protocol(self):
        assert isinstance(_DummyWalker.deadline, StopGuard)

    def test_not_tripped_before_reset(self):
        w = _DummyWalker()
        desc = _DummyWalker.deadline
        assert desc.is_tripped(w) is False
        assert desc.describe(w) is desc

    def test_deterministic_expiration(self, monkeypatch):
        now = [100.0]
        monkeypatch.setattr(time, "monotonic", lambda: now[0])

        w = _DummyWalker()
        desc = _DummyWalker.deadline

        desc.reset(w)
        assert desc.is_tripped(w) is False
        assert "deadline(5.00s/5s)" == desc.describe(w)

        now[0] = 104.99
        assert desc.is_tripped(w) is False

        now[0] = 105.0
        assert desc.is_tripped(w) is True
        assert "deadline(0.00s/5s)" == desc.describe(w)

    def test_unbound_formatting(self):
        t = Timeout(2.5)
        assert "<unbound>=2.5s" in str(t)

    def test_stop_base_default_describe(self):
        base = StopBase()
        assert base.describe(_DummyWalker()) is base
