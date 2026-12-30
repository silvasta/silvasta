from __future__ import annotations

from enum import auto

import pytest

from sstcore.port.primitives._frozen import frozendict
from sstcore.port.primitives.tupled._engine._snap import (
    AttrView,
    SlotView,
    VarsView,
)
from sstcore.port.primitives.tupled._zero import TupleViewError


class _SlotParent:
    __slots__ = ("a", "unset")

    def __init__(self, a: int) -> None:
        self.a = a


class _SlotChild(_SlotParent):
    __slots__ = ("b",)

    def __init__(self, a: int, b: str) -> None:
        super().__init__(a)
        self.b = b


class _RegularObj:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


class TestAttrView:
    @pytest.mark.parametrize(
        ("src", "expected"),
        [
            ("live", "dict"),
            ("dict", "dict"),
            ("frozen", "frozen"),
            (VarsView.LIVE, "dict"),
            (VarsView.DICT, "dict"),
            (VarsView.FROZEN, "frozen"),
        ],
    )
    def test_project(self, src: AttrView.Vars, expected: str) -> None:
        assert AttrView.project(src) == expected

    def test_apply_rejects_unknown_subclass_member(self) -> None:
        class _BrokenView(AttrView):
            BOGUS = auto()

        with pytest.raises(TupleViewError):
            _BrokenView.BOGUS.apply({"a": 1})


class TestSlotView:
    def test_coerce_valid_and_invalid(self) -> None:
        assert SlotView.coerce("dict") is SlotView.DICT
        assert SlotView.coerce("frozen") is SlotView.FROZEN
        assert SlotView.coerce(SlotView.DICT) is SlotView.DICT

        with pytest.raises(TupleViewError):
            SlotView.coerce("live")  # type: ignore[arg-type]

        with pytest.raises(TupleViewError):
            SlotView.coerce("unknown")  # type: ignore[arg-type]

    def test_snap_collects_initialized_slots_across_mro(self) -> None:
        obj = _SlotChild(10, "hi")
        snapped = SlotView.snap(obj)
        assert type(snapped) is dict
        assert snapped == {"a": 10, "b": "hi"}

        # Mutating dict snapshot must not mutate target
        snapped["a"] = 999
        assert obj.a == 10

    def test_snap_frozen(self) -> None:
        obj = _SlotChild(10, "hi")
        snapped = SlotView.snap(obj, view="frozen")
        assert isinstance(snapped, frozendict)
        assert dict(snapped) == {"a": 10, "b": "hi"}

    def test_snap_regular_object_without_slots_is_empty(self) -> None:
        obj = _RegularObj(1, 2)
        assert SlotView.snap(obj) == {}


class TestVarsView:
    def test_coerce_valid_and_invalid(self) -> None:
        assert VarsView.coerce("live") is VarsView.LIVE
        assert VarsView.coerce("dict") is VarsView.DICT
        assert VarsView.coerce("frozen") is VarsView.FROZEN
        assert VarsView.coerce(VarsView.LIVE) is VarsView.LIVE

        with pytest.raises(TupleViewError):
            VarsView.coerce("invalid")  # type: ignore[arg-type]

    def test_snap_dict_returns_isolated_copy(self) -> None:
        obj = _RegularObj(1, 2)
        snapped = VarsView.snap(obj, view="dict")
        assert type(snapped) is dict
        assert snapped == {"x": 1, "y": 2}
        assert snapped is not obj.__dict__

        snapped["x"] = 99
        assert obj.x == 1

    def test_snap_live_returns_underlying_dict_alias(self) -> None:
        obj = _RegularObj(1, 2)
        live = VarsView.snap(obj, view="live")
        assert live is obj.__dict__

        live["x"] = 42
        assert obj.x == 42

    def test_snap_frozen_returns_frozendict(self) -> None:
        obj = _RegularObj(1, 2)
        frozen = VarsView.snap(obj, view="frozen")
        assert isinstance(frozen, frozendict)
        assert dict(frozen) == {"x": 1, "y": 2}

    def test_snap_slots_only_object_returns_empty_mapping(self) -> None:
        obj = _SlotParent(5)
        assert VarsView.snap(obj, view="dict") == {}
        assert VarsView.snap(obj, view="live") == {}
        assert isinstance(VarsView.snap(obj, view="frozen"), frozendict)
