import pytest

from sstcore.port.primitives.flow._iter import (
    FrameWalker,
    SlotWalker,
    TemplateStep,
    TemplateWalker,
)

# ---------------------------------------------------------------------------
# FrameWalker
# ---------------------------------------------------------------------------


class TestFrameWalker:
    def test_depth_zero_starts_at_caller(self):
        fw = FrameWalker(depth=0)
        frames = list(fw)
        assert len(frames) > 0
        top_frame, top_mod = frames[0]
        assert top_frame.f_code.co_name == "test_depth_zero_starts_at_caller"
        assert top_mod == __name__

    def test_depth_skips_frames(self):
        def level_two():
            return list(FrameWalker(depth=2))

        def level_one():
            return level_two()

        frames = level_one()
        assert frames[0][0].f_code.co_name == "test_depth_skips_frames"

    def test_collector_limit_stops_frame_walk(self):
        fw = FrameWalker(depth=0, limit=2)
        seen_names = []
        for frame, mod in fw:
            fw.frames.add(mod)
            seen_names.append(frame.f_code.co_name)

        assert len(seen_names) == 2
        assert len(fw.frames) == 2
        assert fw.stopped_by == "frames"

    def test_collector_until_predicate(self):
        fw = FrameWalker(depth=0, until=lambda xs: len(xs) >= 1)
        count = 0
        for _, mod in fw:
            fw.frames.add(mod)
            count += 1
        assert count == 1
        assert fw.stopped_by == "frames"

    def test_repr_includes_depth(self):
        fw = FrameWalker(depth=1)
        assert "depth=1" in repr(fw)


# ---------------------------------------------------------------------------
# SlotWalker
# ---------------------------------------------------------------------------


class _SlotBase:
    __slots__ = ("a", "__secret", "__dict__", "__weakref__")

    def __init__(self):
        self.a = 1
        self.__secret = "base"


class _SlotChild(_SlotBase):
    __slots__ = ("a", "b", "unset_slot")

    def __init__(self):
        super().__init__()
        self.b = 2


class _SingleStrSlot:
    __slots__ = "only"

    def __init__(self):
        self.only = 42


class _NoSlots:
    def __init__(self):
        self.x = 1


class TestSlotWalker:
    def test_walks_mro_dedups_mangles_and_skips_specials(self):
        obj = _SlotChild()
        pairs = list(SlotWalker(obj))

        # 'a' owned by _SlotChild (deduplicated over _SlotBase)
        # '__secret' mangled using _SlotBase.lstrip('_') -> '_SlotBase__secret'
        # '__dict__', '__weakref__', and 'unset_slot' excluded
        assert pairs == [
            (_SlotChild, "a"),
            (_SlotChild, "b"),
            (_SlotBase, "_SlotBase__secret"),
        ]

    def test_include_unset(self):
        obj = _SlotChild()
        names = list(SlotWalker(obj, include_unset=True).names())
        assert names == ["a", "b", "unset_slot", "_SlotBase__secret"]

    def test_single_string_slots(self):
        obj = _SingleStrSlot()
        assert list(SlotWalker(obj).items()) == [("only", 42)]

    def test_no_slots_yields_nothing(self):
        assert list(SlotWalker(_NoSlots())) == []

    def test_names_and_items_helpers(self):
        obj = _SlotChild()
        assert list(SlotWalker(obj).names()) == ["a", "b", "_SlotBase__secret"]
        assert list(SlotWalker(obj).items()) == [
            ("a", 1),
            ("b", 2),
            ("_SlotBase__secret", "base"),
        ]

    def test_items_with_include_unset_raises_attribute_error(self):
        obj = _SlotChild()
        with pytest.raises(AttributeError):
            list(SlotWalker(obj, include_unset=True).items())

    def test_repr_details(self):
        obj = _SingleStrSlot()
        assert "include_unset=True" not in repr(SlotWalker(obj))
        assert "include_unset=True" in repr(SlotWalker(obj, include_unset=True))


# ---------------------------------------------------------------------------
# TemplateStep & TemplateWalker (PEP 750)
# ---------------------------------------------------------------------------


class TestTemplateWalker:
    def test_render_and_collects_interpolations(self):
        name = "world"
        count = 3
        tpl = t"Hello {name}, count={count:02d}!"

        tw = TemplateWalker(tpl)
        rendered = tw.render()

        assert rendered == "Hello world, count=03!"
        assert len(tw.interpolations) == 2
        assert [i.value for i in tw.interpolations.items] == ["world", 3]

    def test_stream_steps_and_formatting(self):
        x = 7
        tpl = t"val={x}"
        steps = list(TemplateWalker(tpl))

        assert len(steps) == 2
        text_step, expr_step = steps
        assert isinstance(text_step, TemplateStep)
        assert text_step.is_interpolated is False
        assert text_step.rendered == "val="
        assert "TEXT('val=')" in str(text_step)

        assert expr_step.is_interpolated is True
        assert expr_step.rendered == "7"
        assert "EXPR('7')" in str(expr_step)
        assert "expr='x'" in repr(expr_step)

    def test_limit_interrupts_template_walk(self):
        a, b = 1, 2
        tpl = t"{a}-{b}"
        tw = TemplateWalker(tpl, limit=1)

        steps = list(tw)
        assert [s.rendered for s in steps] == ["1"]
        assert tw.stopped_by == "interpolations"
        assert len(tw.interpolations) == 1

    def test_repr_shows_values_and_policy(self):
        x = 1
        tw = TemplateWalker(t"{x}")
        text = repr(tw)
        assert "values=1" in text
        assert "policy=" in text
