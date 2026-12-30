import inspect

import pytest

from sstcore.port.empty import VOID
from sstcore.port.primitives.tupled.catalog import (
    KeyFormatMixin,
    NamedValue,
    SigVarBase,
    SingleTuple,
    TypedVarBase,
    VariadicsBase,
)


class TestNamedValue:
    def test_bool_keys_and_hashed(self) -> None:
        truthy = NamedValue("count", 3)
        falsy = NamedValue("count", 0)

        assert bool(truthy) is True
        assert bool(falsy) is False
        assert list(truthy.keys()) == ["count"]
        assert hash(truthy.hashed()) == hash(NamedValue("count", 3).hashed())

    def test_hashed_non_strict_handles_unhashable(self) -> None:
        nv = NamedValue("payload", {"nested": [1, 2]})
        h = nv.hashed(strict=False)
        assert hash(h) is not None


class TestSingleTuple:
    def test_collection_protocols(self) -> None:
        st = SingleTuple((1, 2, 2))
        assert len(st) == 3
        assert bool(st) is True
        assert 2 in st
        assert 9 not in st
        assert list(st) == [1, 2, 2]
        assert st.tuple == (1, 2, 2)
        assert st.list == [1, 2, 2]
        assert st.set == {1, 2}

    def test_empty_and_unhashable_set_fallback(self) -> None:
        assert bool(SingleTuple(())) is False
        unhashable = SingleTuple(([1, 2], {"a": 3}))
        assert unhashable.set == set()


class TestVariadicsBase:
    def test_protocols_and_parts(self) -> None:
        vb = VariadicsBase(SingleTuple((1, 2)), SingleTuple({"a": 10}))
        assert bool(vb) is True
        assert list(vb) == [1, 2]
        assert list(vb.keys()) == ["a"]
        assert list(vb.joins()) == [1, 2, "a"]
        assert vb.parts() == ((1, 2), {"a": 10})

    def test_bool_false_when_both_empty(self) -> None:
        vb = VariadicsBase(SingleTuple(()), SingleTuple({}))
        assert bool(vb) is False


class TestSigVarBase:
    def test_inspect_empty_normalizes_to_void(self) -> None:
        empty = inspect.Parameter.empty
        sv = SigVarBase(
            "x", inspect.Parameter.POSITIONAL_OR_KEYWORD, empty, empty
        )
        assert sv.default is VOID
        assert sv.annotation is VOID
        assert not sv.has_default
        assert not sv.has_annotation
        assert list(sv.joins()) == ["x"]

    @pytest.mark.parametrize(
        ("default", "annotation", "expected_joins"),
        [
            (VOID, int, ["x", "int"]),
            (42, VOID, ["x", "= 42"]),
            (42, int, ["x", "int = 42"]),
            (VOID, "CustomRef", ["x", "CustomRef"]),
        ],
    )
    def test_joins_variants(
        self, default: object, annotation: object, expected_joins: list[str]
    ) -> None:
        sv = SigVarBase(
            "x", inspect.Parameter.KEYWORD_ONLY, default, annotation
        )
        assert list(sv.joins()) == expected_joins


class TestTypedVarBase:
    def test_flags_and_qualifiers(self) -> None:
        req_mut = TypedVarBase("a", int, required=True, readonly=False)
        assert not req_mut.is_optional
        assert req_mut.is_mutable
        assert req_mut.qualifiers == ""
        assert list(req_mut.joins()) == ["a", "int"]

        opt_ro = TypedVarBase("b", str, required=False, readonly=True)
        assert opt_ro.is_optional
        assert not opt_ro.is_mutable
        assert opt_ro.qualifiers == "?"
        assert list(opt_ro.joins()) == ["b?", "str"]


class TestKeyFormatMixin:
    def test_format_key_passes_strings_through(self) -> None:
        assert KeyFormatMixin.format_key("already_str") == "already_str"
        assert isinstance(KeyFormatMixin.format_key(123), str)
