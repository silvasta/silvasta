"""Tests for composable formatting primitives (`_formatting` & `_format`)."""

import pickle
from enum import IntFlag
from typing import NamedTuple

import pytest

from sstcore.port.primitives._explained import ExplainedTuple
from sstcore.port.primitives._format import FormatMixin, fmt, named_value
from sstcore.port.primitives._formatting import (
    EXPLAIN_GATE,
    FORMAT_GATE,
    INT_FLAG_GATE,
    FlagStr,
    FormatFrame,
    FormatSpec,
    StrFlag,
)
from sstcore.port.primitives._tuplebase import TupleBase, TupleField

#  LINE: -- StrFlag & FlagStr Tests -- -- - -- -- - -- -- - -- -- - -- --


class TestStrFlag:
    def test_class_body_compound_declarations(self) -> None:
        assert StrFlag.BI == "bi"
        assert StrFlag.VN == "vn"
        assert StrFlag.BQ == "bq"
        assert isinstance(StrFlag.BI, StrFlag)
        assert isinstance(StrFlag.BI, str)
        assert "badge" in StrFlag.BI.doc
        assert "multiline" in StrFlag.VN.doc

    def test_runtime_or_commutativity_and_algebra(self) -> None:
        # Order-independent resolution to canonical StrFlag members
        assert (StrFlag.BARE | StrFlag.ICON) is StrFlag.BI
        assert (StrFlag.ICON | StrFlag.BARE) is StrFlag.BI
        assert (StrFlag.VERBOSE | StrFlag.NEWLINE) is StrFlag.VN
        assert (StrFlag.NEWLINE | StrFlag.VERBOSE) is StrFlag.VN

        # Identity & idempotence
        assert (StrFlag.BARE | StrFlag.ZERO) is StrFlag.BARE
        assert (StrFlag.ZERO | StrFlag.BARE) is StrFlag.BARE
        assert (StrFlag.BARE | StrFlag.BARE) is StrFlag.BARE

        # String & FlagStr interop
        assert (StrFlag.BARE | "i") is StrFlag.BI
        assert ("i" | StrFlag.BARE) is StrFlag.BI
        assert (FlagStr("b") | StrFlag.ICON) is StrFlag.BI

        # Unmapped combinations are commutative FlagStr instances
        ad_hoc_1 = StrFlag.EXTEND | StrFlag.BARE
        ad_hoc_2 = StrFlag.BARE | StrFlag.EXTEND
        assert isinstance(ad_hoc_1, FlagStr)
        assert ad_hoc_1 == ad_hoc_2 == "be"

    def test_missing_lookup_is_order_independent(self) -> None:
        assert StrFlag("bi") is StrFlag.BI
        assert StrFlag("ib") is StrFlag.BI
        assert StrFlag("nv") is StrFlag.VN
        with pytest.raises(ValueError):
            StrFlag("xyz")

    def test_invalid_or_operand_raises_type_error(self) -> None:
        with pytest.raises(TypeError):
            _ = StrFlag.BARE | 42  # type: ignore[operator]
        with pytest.raises(TypeError):
            _ = 42 | StrFlag.BARE  # type: ignore[operator]

    def test_atomic_flags_and_reference(self) -> None:
        assert StrFlag.atomic_flags() == frozenset("bceinqtv")
        ref = StrFlag.reference()
        assert ";" in ref
        assert "" in ref
        assert ref["bi"] == StrFlag.BI.doc


#  LINE: -- FormatGate & FormatSpec Tests -- -- - -- -- - -- -- - -- --


class TestFormatGateAndSpec:
    def test_memoization_and_fast_passthrough(self) -> None:
        spec1 = FORMAT_GATE("bi")
        spec2 = FormatSpec("bi")
        assert spec1 is spec2
        assert FORMAT_GATE(spec1) is spec1
        assert repr(spec1) == "FormatSpec['bi' frame='badge']"

    def test_hash_equality_invariant_against_frozenset(self) -> None:
        raw_set = frozenset(FORMAT_GATE)
        assert FORMAT_GATE != raw_set
        assert raw_set != FORMAT_GATE
        derived_same = FORMAT_GATE.derive()
        assert FORMAT_GATE == derived_same
        assert hash(FORMAT_GATE) == hash(derived_same)
        assert FORMAT_GATE != EXPLAIN_GATE

    def test_conversion_lookalike_and_unknown_errors(self) -> None:
        with pytest.raises(ValueError, match="!r"):
            FORMAT_GATE("r")
        with pytest.raises(ValueError, match="Unknown Flags: 'z'"):
            FORMAT_GATE("bz")
        no_sep = FORMAT_GATE.derive(allow_sep=False)
        with pytest.raises(ValueError, match="Separator ';' not allowed"):
            no_sep("b; | ")

    def test_intflag_gate_accepts_safety(self) -> None:
        assert not INT_FLAG_GATE.accepts("")
        assert FORMAT_GATE.accepts("", allow_empty=True)
        assert not INT_FLAG_GATE.accepts("b")  # binary reserved
        assert not INT_FLAG_GATE.accepts("c")  # char reserved
        assert not INT_FLAG_GATE.accepts("08x")  # hex reserved
        assert not INT_FLAG_GATE.accepts(";")  # empty sep without flags
        assert INT_FLAG_GATE.accepts("vn")
        assert INT_FLAG_GATE.accepts("e; | ")

    def test_spec_contains_algebra_and_dynamic_attrs(self) -> None:
        spec = FORMAT_GATE("ib; | ")
        assert "b" in spec
        assert "bi" in spec
        assert StrFlag.BI in spec
        assert "" not in spec
        assert spec.bare and spec.icon and spec.bi and not spec.verbose
        assert not spec.zero
        assert FORMAT_GATE("").zero

        # Deterministic algebra & separator preservation
        added = spec | "v"
        assert str(added) == "ibv; | "
        dropped = added - "i"
        assert str(dropped) == "bv; | "
        projected = added & "vb"
        assert str(projected) == "vb"
        assert projected.sep is None

        with pytest.raises(AttributeError):
            _ = spec.nonexistent_flag

    def test_separator_none_vs_empty_string(self) -> None:
        default_sep = FORMAT_GATE("b")
        empty_sep = FORMAT_GATE("b;")
        custom_sep = FORMAT_GATE("b; | ")
        assert default_sep.sep is None
        assert default_sep.join_sep(", ") == ", "
        assert empty_sep.sep == ""
        assert empty_sep.join_sep(", ") == ""
        assert custom_sep.join_sep(", ") == " | "

    def test_pickle_preserves_gate_and_cache(self) -> None:
        spec = EXPLAIN_GATE("vn")
        restored = pickle.loads(pickle.dumps(spec))
        assert restored is spec
        assert restored.gate == EXPLAIN_GATE

    def test_title_property_and_gate_projection_identity(self) -> None:
        spec_t = EXPLAIN_GATE("t")
        spec_e = EXPLAIN_GATE("e")
        assert spec_t.title is True
        assert spec_e.title is False
        assert (FORMAT_GATE("qb") & EXPLAIN_GATE).gate == EXPLAIN_GATE

    def test_class_objects_as_child_values_do_not_hijack_format(self) -> None:
        p = Pair(Pair, "ok")
        assert "Pair" in f"{p}"
        assert "ok" in f"{p}"

    def test_slotted_format_mixin_has_no_dict(self) -> None:
        class SlottedItem(FormatMixin):
            __slots__ = ("x",)

            def __init__(self, x: int) -> None:
                self.x = x

            def joins(self):
                yield self.x

        item = SlottedItem(7)
        assert not hasattr(item, "__dict__")
        assert f"{item}" == "SlottedItem[◈ | 7]"


#  LINE: -- TupleBase, ExplainedTuple, Mixin & @fmt Tests -- -- - -- --


class _PairBase(NamedTuple):
    left: object
    right: object


class Pair(_PairBase, TupleBase):
    icon = TupleField[str]("◈")
    sep = TupleField[str](", ")


class Perm(IntFlag):
    READ = 1
    WRITE = 2

    def __format__(self, spec: str, /) -> str:
        if INT_FLAG_GATE.accepts(spec):
            return format(_PERM_DOCS[self], spec)
        return super().__format__(spec)


_PERM_DOCS: dict[Perm, ExplainedTuple[Perm]] = ExplainedTuple.table(
    ExplainedTuple(Perm.READ, "Read Access", "Allow reading payload\nSafe op"),
    ExplainedTuple(Perm.WRITE, "Write Access", "Allow mutating state"),
)


class TestRenderingPipeline:
    def test_tuple_frames_and_custom_separators(self) -> None:
        p = Pair("a", 2)
        assert f"{p}" == "Pair[◈ | a, 2]"
        assert f"{p:i}" == "[◈ | a, 2]"
        assert f"{p:bi}" == "◈ a, 2"
        assert f"{p:b}" == "a, 2"
        assert p.joined == "a, 2"
        assert f"{p:b;}" == "a2"
        assert f"{p:b; :: }" == "a :: 2"
        assert f"{p:n}" == "Pair[◈ | \n  a\n  2\n]"

    def test_nested_tuples_and_verbose_propagation(self) -> None:
        nested = Pair(Pair("x", "y"), "z")
        assert f"{nested}" == "Pair[◈ | x, y, z]"
        assert f"{nested:v}" == "Pair[◈ | Pair[◈ | 'x', 'y'], 'z']"
        assert (
            f"{nested:vn}"
            == "Pair[◈ | \n  Pair[◈ | \n    'x'\n    'y'\n  ]\n  'z'\n]"
        )

    def test_explained_tuple_modes_and_heterogeneous_nesting(self) -> None:
        ex = _PERM_DOCS[Perm.READ]
        assert str(ex) == "Read Access"
        assert f"{ex:t}" == "Read Access"
        assert f"{ex:e}" == "Allow reading payload | Safe op"
        assert f"{ex:v}" == "Read Access — Allow reading payload | Safe op"
        assert f"{ex:bi}" == "ⓘ Read Access"
        assert f"{ex:i}" == "[ⓘ | Read Access]"
        assert ex() == "Read Access\n  Allow reading payload\n  Safe op"
        assert ex(brief=True) == "Read Access"

        with pytest.raises(ValueError, match="Unknown Flags: 'c'"):
            _ = f"{ex:c}"

        # Quiet (:q) on parent container projects safely onto EXPLAIN_GATE!
        holder = Pair("perm", ex)
        assert f"{holder}" == "Pair[◈ | perm, Read Access]"
        assert f"{holder:q}" == "Pair[◈ | perm, Read Access]"
        assert (
            f"{holder:v}"
            == "Pair[◈ | 'perm', Read Access — Allow reading payload | Safe op]"
        )

    def test_intflag_hybrid_gate_integration(self) -> None:
        assert f"{Perm.READ:b}" == "1"
        assert f"{Perm.WRITE:04b}" == "0010"
        assert f"{Perm.READ:t}" == "Read Access"
        assert (
            f"{Perm.READ:v}" == "Read Access — Allow reading payload | Safe op"
        )

    def test_fmt_decorator_and_mixin_and_named_value(self) -> None:
        @fmt(icon="★", sep=" | ", frame=FormatFrame.BADGE)
        class TagList:
            def __init__(self, *tags: str) -> None:
                self.tags = tags

            def joins(self):
                return iter(self.tags)

        tags = TagList("core", "port")
        assert str(tags) == "★ core | port"
        assert f"{tags:c}" == "TagList[★ | core | port]"
        assert f"{tags:b}" == "core | port"

        class CustomBox(FormatMixin):
            icon = "⚡"

            def format_body(self, spec: FormatSpec) -> list[object]:
                return ["ok", tags]

        box = CustomBox()
        assert f"{box}" == "CustomBox[⚡ | ok, core | port]"

        class DummyVar:
            icon = "•"
            sep = "="
            name = "cfg"
            value = Pair(1, 2)

            def __format__(self, spec: str, /) -> str:
                return named_value(self, spec)

        v = DummyVar()
        assert f"{v:b}" == "cfg=1, 2"
        assert f"{v:v}" == "DummyVar[• | cfg=Pair[◈ | 1, 2]]"
