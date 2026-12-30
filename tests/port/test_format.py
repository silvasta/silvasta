"""Tests for `sstcore.port.primitives.format`."""

from __future__ import annotations

import pickle
import sys
from datetime import datetime
from enum import IntFlag
from pathlib import Path
from typing import NamedTuple, TypeVar

import pytest

from sstcore.port.empty import VOID
from sstcore.port.primitives import (
    EXPLAIN_GATE,
    FORMAT_GATE,
    INT_FLAG_GATE,
    ExplainedTuple,
    FlagStr,
    FormatFrame,
    FormatMixin,
    FormatSpec,
    StrFlag,
    TupleBase,
    UnitField,
    addfmt,
    format_named_value,
)
from sstcore.port.primitives.format import (
    DEFAULT_FRAME_RULES,
    BidirectionalName,
    ExtractNormalizer,
    FormatBase,
    FormatNormalizer,
    Formattable,
    MissingDispatchTypeError,
    NameParser,
    NamePattern,
    SpecParts,
    fmt,
    format_explain,
    format_explain_body,
    is_formattable,
    is_notext_iter,
    is_notext_seq,
    render_format_spec,
)
from sstcore.port.primitives.format._define import (
    FormatError,
    FormatValueError,
)
from sstcore.port.primitives.format._fmt import digattr, indented
from sstcore.port.raising import SstPortError

#  LINE: -- _define: Guards, Protocols, Frames & Errors -- -- - -- --


class TestDefine:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ([1, 2], True),
            ((1, 2), True),
            ({1, 2}, True),
            ((x for x in range(2)), True),
            ("text", False),
            (b"bytes", False),
            (bytearray(b"ba"), False),
            (memoryview(b"mv"), False),
            ({"a": 1}, False),
            (42, False),
        ],
    )
    def test_is_notext_iter(self, value: object, expected: bool) -> None:
        assert is_notext_iter(value) is expected

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ([1, 2], True),
            ((1, 2), True),
            (range(3), True),
            ({1, 2}, False),
            ((x for x in range(2)), False),
            ("text", False),
            (b"bytes", False),
            ({"a": 1}, False),
        ],
    )
    def test_is_notext_seq(self, value: object, expected: bool) -> None:
        assert is_notext_seq(value) is expected

    def test_is_formattable_detection_rules(self) -> None:
        class MarkerObj(FormatBase):
            pass

        class BodyObj:
            def format_body(self, spec: FormatSpec) -> str:
                return "x"

        class DuckJoins:
            icon = "•"
            sep = ","

            def joins(self):
                yield 1

        class IncompleteJoins:
            def joins(self):
                yield 1

        assert is_formattable(MarkerObj())
        assert is_formattable(BodyObj())
        assert is_formattable(DuckJoins())
        assert isinstance(DuckJoins(), Formattable)

        # Classes themselves must never match; incomplete duck-types must not match
        assert not is_formattable(MarkerObj)
        assert not is_formattable(BodyObj)
        assert not is_formattable(IncompleteJoins())
        assert not is_formattable("plain")

    def test_error_hierarchy_and_frames(self) -> None:
        assert issubclass(FormatError, SstPortError)
        assert issubclass(FormatValueError, (FormatError, ValueError))
        assert [f.value for f in FormatFrame] == [
            "box",
            "icon",
            "badge",
            "bare",
        ]


#  LINE: -- _flag: SpecParts, FlagStr & StrFlag -- -- - -- -- - -- --


class TestSpecParts:
    def test_split_variants(self) -> None:
        p = SpecParts.split("bi; | ")
        assert p == SpecParts("bi", ";", " | ")
        assert p.flags == frozenset("bi")
        assert p.has_sep is True
        assert p.remaining == " | "
        assert p.is_valid is True

        no_sep = SpecParts.split("vn")
        assert no_sep.has_sep is False
        assert no_sep.remaining is None
        assert no_sep.is_valid is True

        sep_empty = SpecParts.split("b;")
        assert sep_empty.has_sep is True
        assert sep_empty.remaining == ""
        assert sep_empty.is_valid is True

        only_sep = SpecParts.split(";")
        assert only_sep.has_sep is True
        assert only_sep.is_valid is False

        sep_with_rest = SpecParts.split("; | ")
        assert sep_with_rest.is_valid is True
        assert sep_with_rest.remaining == " | "

        assert SpecParts.split(123) == SpecParts("", "", "")  # type: ignore[arg-type]

    def test_matches_rules(self) -> None:
        allowed = frozenset("biv")
        assert SpecParts.split("bi").matches(allowed)
        assert SpecParts.split("b; | ").matches(allowed)
        assert not SpecParts.split("b; | ").matches(allowed, allow_sep=False)
        assert not SpecParts.split("").matches(allowed)
        assert SpecParts.split("").matches(allowed, allow_empty=True)
        assert not SpecParts.split(";").matches(allowed, allow_empty=True)
        assert not SpecParts.split("bz").matches(allowed)


class TestStrFlagAndFlagStr:
    def test_flagstr_deduplicates_and_composes(self) -> None:
        fs = FlagStr("bbia", "custom")
        assert fs == "bia"
        assert fs.doc == "custom"
        assert (FlagStr("b") | "i") == "bi"
        assert ("i" | FlagStr("b")) == "ib"
        assert (FlagStr("b") | StrFlag.ICON) is StrFlag.BI

        with pytest.raises(TypeError):
            _ = FlagStr("b") | 1  # type: ignore[operator]
        with pytest.raises(TypeError):
            _ = 1 | FlagStr("b")  # type: ignore[operator]

    def test_class_body_compound_declarations(self) -> None:
        assert StrFlag.BI == "bi"
        assert StrFlag.VN == "vn"
        assert StrFlag.BQ == "bq"
        assert isinstance(StrFlag.BI, StrFlag)
        assert isinstance(StrFlag.BI, str)
        assert "badge" in StrFlag.BI.doc
        assert "multiline" in StrFlag.VN.doc

    def test_runtime_or_commutativity_and_algebra(self) -> None:
        assert (StrFlag.BARE | StrFlag.ICON) is StrFlag.BI
        assert (StrFlag.ICON | StrFlag.BARE) is StrFlag.BI
        assert (StrFlag.VERBOSE | StrFlag.NEWLINE) is StrFlag.VN
        assert (StrFlag.NEWLINE | StrFlag.VERBOSE) is StrFlag.VN

        assert (StrFlag.BARE | StrFlag.ZERO) is StrFlag.BARE
        assert (StrFlag.ZERO | StrFlag.BARE) is StrFlag.BARE
        assert (StrFlag.BARE | StrFlag.BARE) is StrFlag.BARE

        assert (StrFlag.BARE | "i") is StrFlag.BI
        assert ("i" | StrFlag.BARE) is StrFlag.BI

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

    def test_atomic_flags_reference_and_frame_rules(self) -> None:
        assert StrFlag.atomic_flags() == frozenset("bceinqtv")
        ref = StrFlag.reference()
        assert ";" in ref
        assert "" in ref
        assert ref["bi"] == StrFlag.BI.doc
        assert DEFAULT_FRAME_RULES[0] == (StrFlag.CLASS, FormatFrame.BOX)


#  LINE: -- _spec: FormatGate & FormatSpec -- -- - -- -- - -- -- - --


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

    def test_derive_include_exclude_and_params(self) -> None:
        custom = FORMAT_GATE.derive(
            include="x",
            exclude="q",
            default_frame=FormatFrame.BADGE,
            allow_sep=False,
        )
        assert "x" in custom
        assert "q" not in custom
        assert custom("").frame is FormatFrame.BADGE
        assert custom("x").flags == frozenset("x")
        with pytest.raises(FormatValueError, match="Unknown Flags: 'q'"):
            custom("q")

    def test_conversion_lookalike_and_unknown_errors(self) -> None:
        for ch in ("a", "r", "s"):
            with pytest.raises(FormatValueError, match=f"!{ch}"):
                FORMAT_GATE(ch)
        with pytest.raises(FormatValueError, match="Unknown Flags: 'z'"):
            FORMAT_GATE("bz")
        no_sep = FORMAT_GATE.derive(allow_sep=False)
        with pytest.raises(FormatValueError, match="Separator ';' not allowed"):
            no_sep("b; | ")

    def test_intflag_gate_accepts_safety(self) -> None:
        assert not INT_FLAG_GATE.accepts("")
        assert FORMAT_GATE.accepts("", allow_empty=True)
        assert not INT_FLAG_GATE.accepts("b")  # binary reserved
        assert not INT_FLAG_GATE.accepts("c")  # char reserved
        assert not INT_FLAG_GATE.accepts("08x")  # hex reserved
        assert not INT_FLAG_GATE.accepts(";")  # empty sep without flags
        assert not INT_FLAG_GATE.accepts(123)  # type: ignore[arg-type]
        assert INT_FLAG_GATE.accepts("vn")
        assert INT_FLAG_GATE.accepts("e; | ")

    def test_spec_contains_algebra_and_dynamic_attrs(self) -> None:
        spec = FORMAT_GATE("ib; | ")
        assert "b" in spec
        assert "bi" in spec
        assert StrFlag.BI in spec
        assert "" not in spec
        assert 123 not in spec
        assert spec.any("z", "bi")
        assert not spec.any("z", "vn")
        assert spec.bare and spec.icon and spec.bi and not spec.verbose
        assert not spec.zero
        assert FORMAT_GATE("").zero

        added = spec | "v"
        assert str(added) == "ibv; | "
        r_added = "n" | spec
        assert str(r_added) == "ibn; | "
        dropped = added - "i"
        assert str(dropped) == "bv; | "
        projected = added & "vb"
        assert str(projected) == "vb"
        assert projected.sep is None

        with pytest.raises(AttributeError):
            _ = spec.nonexistent_flag

    def test_child_propagation_with_and_without_bare_in_gate(self) -> None:
        assert str(FORMAT_GATE("").child) == "b"
        assert str(FORMAT_GATE("q").child) == "qb"
        assert str(FORMAT_GATE("v").child) == "v"
        assert str(FORMAT_GATE("vn").child) == "vn"
        # INT_FLAG_GATE excludes 'b' and 'q'
        assert str(INT_FLAG_GATE("e").child) == ""
        assert str(INT_FLAG_GATE("vn").child) == "vn"

    def test_separator_none_vs_empty_string_and_newline(self) -> None:
        default_sep = FORMAT_GATE("b")
        empty_sep = FORMAT_GATE("b;")
        custom_sep = FORMAT_GATE("b; | ")
        newline_sep = FORMAT_GATE("n")
        assert default_sep.sep is None
        assert default_sep.join_sep(", ") == ", "
        assert empty_sep.sep == ""
        assert empty_sep.join_sep(", ") == ""
        assert custom_sep.join_sep(", ") == " | "
        assert newline_sep.join_sep(", ") == "\n"

    def test_pickle_and_dunder_factory(self) -> None:
        spec = EXPLAIN_GATE("vn")
        restored = pickle.loads(pickle.dumps(spec))
        assert restored is spec
        assert restored.gate == EXPLAIN_GATE

        class Dummy:
            def __format__(self, s: str, /) -> str:
                return f"fmt:{s}"

        dunder_str = FormatSpec.dunder("__str__", "bi")
        assert dunder_str.__name__ == "__str__"
        assert dunder_str(Dummy()) == "fmt:bi"

    def test_title_property_and_gate_projection_identity(self) -> None:
        spec_t = EXPLAIN_GATE("t")
        spec_e = EXPLAIN_GATE("e")
        assert spec_t.title is True
        assert spec_e.title is False
        projected = FORMAT_GATE("qb") & EXPLAIN_GATE
        assert projected.gate == EXPLAIN_GATE
        assert str(projected) == "b"


#  LINE: -- _func & _apply: Pipeline, FormatMixin & @addfmt -- -- - --


class TestFormatPipelineAndApply:
    def test_render_format_spec_body_and_chrome_precedence(self) -> None:
        class StrBody:
            icon = "★"

            def format_body(self, spec: FormatSpec) -> str:
                return f"custom:{spec.verbose}"

        class IterBody:
            icon = ""
            sep = "/"

            def format_body(self, spec: FormatSpec) -> list[int]:
                return [1, 2, 3]

        class WithChrome:
            def format_body(self, spec: FormatSpec) -> str:
                return "payload"

            def format_chrome(self, spec: FormatSpec, body: str) -> str:
                return f"<{body}:{spec.frame.value}>"

        class PlainScalar:
            def __str__(self) -> str:
                return "scalar"

        assert render_format_spec(StrBody()) == "StrBody[★ | custom:False]"
        assert render_format_spec(StrBody(), "v") == "StrBody[★ | custom:True]"
        assert render_format_spec(IterBody()) == "IterBody[1/2/3]"
        assert render_format_spec(IterBody(), "bi") == "1/2/3"
        assert render_format_spec(WithChrome(), "b") == "<payload:bare>"
        assert render_format_spec([1, 2], "b") == "1, 2"
        assert render_format_spec(PlainScalar(), "b") == "scalar"
        assert (
            render_format_spec(StrBody(), "", frame=FormatFrame.BADGE)
            == "★ custom:False"
        )

    def test_format_explain_and_body_modes(self) -> None:
        class Note:
            icon = "ⓘ"
            title = "Heading"
            detail = "Line 1\n\nLine 2"

        note = Note()
        assert format_explain(note) == "Heading"
        assert format_explain(note, "t") == "Heading"
        assert format_explain(note, "e") == "Line 1 | Line 2"
        assert format_explain(note, "e; / ") == "Line 1 / Line 2"
        assert format_explain(note, "v") == "Heading — Line 1 | Line 2"
        assert format_explain(note, "te") == "Heading — Line 1 | Line 2"
        assert format_explain(note, "n") == "Heading\n  Line 1\n  Line 2"
        assert format_explain(note, "en") == "Line 1\n\nLine 2"
        assert format_explain(note, "bi") == "ⓘ Heading"
        assert format_explain(note, "i") == "[ⓘ | Heading]"
        assert (
            format_explain_body(note, EXPLAIN_GATE("v; : "))
            == "Heading : Line 1 : Line 2"
        )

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
        assert str(item) == "SlottedItem[◈ | 7]"
        assert item.joined == "7"

    def test_addfmt_bare_and_configured_and_non_clobbering(self) -> None:
        @addfmt
        class BareDecorated:
            def joins(self):
                yield "a"
                yield "b"

        b = BareDecorated()
        assert is_formattable(b)
        assert f"{b}" == "BareDecorated[a, b]"
        assert f"{b:b}" == "a, b"

        @addfmt(
            icon="★",
            sep=" | ",
            frame=FormatFrame.BADGE,
            str_spec="",
            repr_spec="v",
        )
        class TagList:
            def __init__(self, *tags: str) -> None:
                self.tags = tags

            def joins(self):
                return iter(self.tags)

        tags = TagList("core", "port")
        assert f"{tags}" == "★ core | port"
        assert str(tags) == "★ core | port"
        assert repr(tags) == "★ 'core' | 'port'"
        assert f"{tags:c}" == "TagList[★ | core | port]"
        assert f"{tags:b}" == "core | port"

        # Without str_spec, __str__ is NOT injected (remains object.__str__)
        @addfmt(icon="★", frame=FormatFrame.BADGE)
        class FormatOnly:
            def joins(self):
                yield "x"

        fo = FormatOnly()
        assert f"{fo}" == "★ x"
        assert str(fo).startswith("<")

        # Existing __str__ and format_frame on class are not clobbered
        @addfmt(frame=FormatFrame.BARE, str_spec="b")
        class PreserveExisting:
            format_frame = FormatFrame.ICON

            def joins(self):
                yield "kept"

            def __str__(self) -> str:
                return "custom-str"

        pe = PreserveExisting()
        assert str(pe) == "custom-str"
        assert f"{pe}" == "[kept]"


#  LINE: -- _fmt: Mini-Toolbox -- -- - -- -- - -- -- - -- -- - -- --


class TestFmtToolbox:
    def test_rich_colorize_and_identifiers(self) -> None:
        assert fmt.rich_colorize("ok") == "[bold cyan]ok[/]"
        assert fmt.rich_colorize("ok", "green") == "[green]ok[/]"
        assert fmt.rich_colorize("ok", "") == "ok"

        assert fmt.string_ok("valid_1")
        assert not fmt.string_ok("class")
        assert not fmt.string_ok("123bad")

        assert fmt.is_dotted("a.b.c")
        assert not fmt.is_dotted(".a.b")
        assert fmt.is_dotted(".a.b", allow_relative=True)
        assert not fmt.is_dotted("...", allow_relative=True)
        assert not fmt.is_dotted("a.def.b")

    def test_line_and_indent_helpers(self) -> None:
        assert list(fmt.lines("a\n\n  \nb\n")) == ["a", "b"]
        assert list(fmt.indent("a\n\nb")) == ["  a", "  b"]
        assert indented("x", 4) == "    x"
        assert indented("") == ""

    def test_uniqued(self) -> None:
        assert fmt.uniqued("k", {}) == "k"
        assert fmt.uniqued("k", {"k": 1, "k_1": 2}) == "k_2"
        assert fmt.uniqued("k", {"k"}) == "k_1"

    def test_types_params_and_stringed(self) -> None:
        T = TypeVar("T")

        class LocalCls:
            pass

        def local_fn() -> None:
            pass

        assert fmt.params(VOID) == "(...)"
        assert fmt.params(...) == "(...)"
        assert fmt.params(int) == "int"
        assert fmt.params((int, str)) == "(int, str)"

        assert fmt.types(VOID) == "VOID"
        assert fmt.types(...) == "..."
        assert fmt.types(None) == "None"
        assert fmt.types(int) == "int"
        assert fmt.types([int, str]) == "(int, str)"
        assert fmt.types(T) == "T"

        assert fmt.stringed("hi", verbose=True) == "'hi'"
        assert fmt.stringed(VOID) == "VOID"
        assert fmt.stringed(...) == "..."
        assert fmt.stringed(LocalCls) == "LocalCls"
        assert fmt.stringed(sys) == "sys"
        assert fmt.stringed(T) == "T"
        assert fmt.stringed(list[int]) == "list[int]"
        assert fmt.stringed(local_fn) == "local_fn"
        assert fmt.stringed(42) == "42"

    def test_name_introspection_helpers(self) -> None:
        class Sample:
            pass

        def helper() -> None:
            pass

        assert fmt.clsname(Sample) == "Sample"
        assert fmt.clsname(Sample()) == "Sample"
        assert fmt.funcname(helper) == "helper"
        assert fmt.funcname(42, "fallback") == "fallback"
        assert fmt.objname(Sample()) == "Sample"
        assert fmt.objname(Sample) == Sample.__qualname__
        assert fmt.modulename(Sample) == __name__
        assert fmt.modulename(object()) == "builtins"
        assert fmt.qualname(Sample) == "Sample"
        assert fmt.qualname(lambda: None, "anon") == "anon"
        assert digattr(Sample, "__name__") == "Sample"
        assert digattr(Sample, ("missing", "__name__")) == "Sample"
        assert digattr(Sample, ("missing",), "none") == "none"


#  LINE: -- _name: Bidirectional Name Parsing & Formatting -- -- - --


class TestNamePatternAndParser:
    def test_name_pattern_compile_render_extract_and_update(self) -> None:
        pat = NamePattern("{year}-{month}_{tag}")
        assert pat.keys == ("year", "month", "tag")
        assert (
            pat.render({"year": "2026", "month": "04", "tag": "ok"})
            == "2026-04_ok"
        )
        assert pat.extract("2026-04_ok") == {
            "year": "2026",
            "month": "04",
            "tag": "ok",
        }

        with pytest.raises(ValueError, match="Missing keys"):
            pat.render({"year": "2026"})
        with pytest.raises(ValueError, match="No match"):
            pat.extract("bad-format")

        pat.update("{a}::{b}")
        assert pat.keys == ("a", "b")
        assert pat.extract("left::right") == {"a": "left", "b": "right"}

    def test_name_view_representations_and_color(self) -> None:
        pat = NamePattern("{a}_{b}")
        assert str(pat) == "NamePattern[2:\ueb11]"
        assert repr(pat) == "NamePattern[2:\ueb11 | '{a}_{b}' -> {a, b}]"
        rich_out = pat.__rich__()
        assert "[cyan]NamePattern[/]" in rich_out
        assert "[cyan]a[/]" in rich_out

        orig = pat.color
        try:
            pat.color = "magenta"
            assert "[magenta]NamePattern[/]" in pat.__rich__()
        finally:
            pat.color = orig

    def test_format_normalizer_handles_dict_seq_datetime_and_types(
        self,
    ) -> None:
        norm = FormatNormalizer("{ts}_{kind}_{label}", datetime_format="%Y%m%d")
        dt = datetime(2026, 4, 15, 9, 30)
        assert norm.render([dt, int, "run"]) == "20260415_int_run"
        assert norm.render((dt, str, "run")) == "20260415_str_run"
        assert (
            norm.render({"ts": dt, "kind": float, "label": "ok"})
            == "20260415_float_ok"
        )

    def test_extract_normalizer_paths_extensions_and_increments(self) -> None:
        ex_plain = ExtractNormalizer("{a}_{b}")
        assert ex_plain.extract(Path("/tmp/foo_bar")) == {
            "a": "foo",
            "b": "bar",
        }

        ex_clean = ExtractNormalizer(
            "{a}_{b}", strip_extension=True, strip_increments=True
        )
        assert ex_clean.extract(Path("/tmp/foo_bar_3.md")) == {
            "a": "foo",
            "b": "bar",
        }
        assert ex_clean.extract("foo_bar_12") == {"a": "foo", "b": "bar"}

        # With strip_extension=False, increment before extension is stripped
        ex_inc = ExtractNormalizer(
            "{a}_{b}.md", strip_extension=False, strip_increments=True
        )
        assert ex_inc.extract(Path("/tmp/foo_bar_7.md")) == {
            "a": "foo",
            "b": "bar",
        }

    def test_bidirectional_and_name_parser_roundtrip(self) -> None:
        parser = NameParser(
            "{ts}_{tag}",
            datetime_format="%Y-%m-%d",
            strip_extension=True,
            strip_increments=True,
        )
        dt = datetime(2026, 4, 15)
        rendered = parser([dt, "release"])
        assert rendered == "2026-04-15_release"
        assert parser(Path(f"/logs/{rendered}_4.log")) == {
            "ts": "2026-04-15",
            "tag": "release",
        }

        assert isinstance(parser, BidirectionalName)
        assert parser.safe("unmatched") is None
        assert parser.safe({"ts": "only-one"}) is None
        assert parser.safe(123) is None

        with pytest.raises(MissingDispatchTypeError) as exc_info:
            parser(123)  # type: ignore[call-overload]
        assert isinstance(exc_info.value, (SstPortError, TypeError))
        assert exc_info.value.target == 123


#  LINE: -- Primitives Integration (TupleBase, ExplainedTuple, IntFlag) --


class _PairBase(NamedTuple):
    left: object
    right: object


class Pair(_PairBase, TupleBase):
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")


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


class TestPrimitivesIntegration:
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

    def test_class_objects_as_child_values_do_not_hijack_format(self) -> None:
        p = Pair(Pair, "ok")
        assert "Pair" in f"{p}"
        assert "ok" in f"{p}"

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

        with pytest.raises(FormatValueError, match="Unknown Flags: 'c'"):
            _ = f"{ex:c}"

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

    def test_format_named_value_and_mixin_nesting(self) -> None:
        @addfmt(icon="★", sep=" | ", frame=FormatFrame.BADGE, str_spec="")
        class TagList:
            def __init__(self, *tags: str) -> None:
                self.tags = tags

            def joins(self):
                return iter(self.tags)

        tags = TagList("core", "port")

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
                return format_named_value(self, spec)

        v = DummyVar()
        assert f"{v:b}" == "cfg=1, 2"
        assert f"{v:v}" == "DummyVar[• | cfg=Pair[◈ | 1, 2]]"
