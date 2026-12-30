from typing import NamedTuple

import pytest

from sstcore.port.primitives.tupled import (
    TupleBase,
)  # verify export in tupled/__init__.py
from sstcore.port.primitives.tupled._engine._gear import (
    SplitKwargs,
    extract_tuple_schema,
    slice_prefixed,
)
from sstcore.port.primitives.tupled._zero import TupleCreateError

# ---------------------------------------------------------------------------
# Test schemas
# ---------------------------------------------------------------------------


class _Plain(NamedTuple):
    a: int
    b: str = "def"
    c: int | None = None


class _Inner(TupleBase):
    x: int = 1
    y: int = 2


class _Outer(TupleBase):
    name: str
    inner: _Inner = _Inner.create(10, 20)


class _OuterNoDefault(TupleBase):
    name: str
    inner: _Inner


# ---------------------------------------------------------------------------
# slice_prefixed & SplitKwargs
# ---------------------------------------------------------------------------


class TestHelpers:
    def test_slice_prefixed_mutates_pending_and_strips_prefix(self) -> None:
        pending = {
            "inner_x": 5,
            "inner_y": 6,
            "innermost_z": 7,  # must NOT match "inner_"
            "other": 8,
        }
        extracted = slice_prefixed("inner", pending)
        assert extracted == {"x": 5, "y": 6}
        assert pending == {"innermost_z": 7, "other": 8}

    def test_split_kwargs_partitions_and_guards_overwrite(self) -> None:
        bound = {"a": 1}
        pending = SplitKwargs(_Plain, bound, {"b": "x", "extra": 9})(
            _Plain._fields
        )
        assert bound == {"a": 1, "b": "x"}
        assert pending == {"extra": 9}

        with pytest.raises(TupleCreateError):
            SplitKwargs(_Plain, {"a": 1}, {"a": 2})(
                _Plain._fields, overwrite=False
            )

        bound2 = {"a": 1}
        SplitKwargs(_Plain, bound2, {"a": 2})(_Plain._fields, overwrite=True)
        assert bound2 == {"a": 2}


# ---------------------------------------------------------------------------
# extract_tuple_schema
# ---------------------------------------------------------------------------


class TestExtractTupleSchema:
    def test_extracts_fields_defaults_annotations_and_caches(self) -> None:
        s1 = extract_tuple_schema(_Plain)
        s2 = extract_tuple_schema(_Plain)
        assert s1 is s2
        assert s1.fields == ("a", "b", "c")
        assert s1.defaults == {"b": "def", "c": None}
        assert set(s1.annotations) >= {"a", "b", "c"}

    def test_reads_defaults_from_custom_new_and_ignores_void(self) -> None:
        schema = extract_tuple_schema(_CustomNew)
        assert schema.defaults == {"x": 7}
        assert "y" not in schema.defaults


# ---------------------------------------------------------------------------
# TupleSchema.resolve
# ---------------------------------------------------------------------------


class TestResolve:
    def test_positional_keyword_and_defaults(self) -> None:
        schema = extract_tuple_schema(_Plain)
        assert schema.resolve(_Plain, (1,), {}) == [1, "def", None]
        assert schema.resolve(_Plain, (1, "hi"), {"c": 3}) == [1, "hi", 3]

    def test_explicit_none_without_default_vs_with_default(self) -> None:
        class _Nullable(NamedTuple):
            req: int | None
            opt: int | None = 5

        schema = extract_tuple_schema(_Nullable)
        # No default -> explicit None is preserved
        assert schema.resolve(_Nullable, (None,), {}) == [None, 5]
        # Has non-None default -> current _resolve_any falls back to default on None
        assert schema.resolve(_Nullable, (1, None), {}) == [1, 5]

    def test_error_cases(self) -> None:
        schema = extract_tuple_schema(_Plain)

        # Too many positional args
        with pytest.raises(TupleCreateError):
            schema.resolve(_Plain, (1, "b", 3, 4), {})

        # Duplicate positional + keyword
        with pytest.raises(TupleCreateError):
            schema.resolve(_Plain, (1,), {"a": 2})

        # Missing required field
        with pytest.raises(TupleCreateError):
            schema.resolve(_Plain, (), {})

        # Unresolved extra keyword
        with pytest.raises(TupleCreateError):
            schema.resolve(_Plain, (1,), {"bogus": 99})

    def test_nested_tupled_resolution_modes(self) -> None:
        schema = extract_tuple_schema(_Outer)

        # 1. Uses field default when omitted
        assert schema.resolve(_Outer, ("n",), {}) == ["n", _Inner(10, 20)]

        # 2. Flattened prefixed kwargs construct nested Tupled
        assert schema.resolve(_Outer, ("n",), {"inner_x": 99}) == [
            "n",
            _Inner(99, 2),
        ]

        # 3. Direct nested value passed via create()
        assert schema.resolve(_Outer, ("n", _Inner(3, 4)), {}) == [
            "n",
            _Inner(3, 4),
        ]

        # 4. Conflict between explicit nested field and prefixed kwarg
        with pytest.raises(TupleCreateError):
            schema.resolve(_Outer, ("n", _Inner(3, 4)), {"inner_x": 5})

    def test_nested_tupled_without_default_calls_zero_arg_create(self) -> None:
        schema = extract_tuple_schema(_OuterNoDefault)
        assert schema.resolve(_OuterNoDefault, ("n",), {}) == [
            "n",
            _Inner(1, 2),
        ]


# ---------------------------------------------------------------------------
# TupleSchema.resolve_evolve
# ---------------------------------------------------------------------------


class TestResolveEvolve:
    def test_evolve_positional_and_keyword_and_explicit_none(self) -> None:
        schema = extract_tuple_schema(_Plain)
        inst = _Plain(1, "old", 10)

        assert schema.resolve_evolve(inst, (2,), {"c": None}) == [
            2,
            "old",
            None,
        ]

    def test_evolve_error_cases(self) -> None:
        schema = extract_tuple_schema(_Plain)
        inst = _Plain(1, "old", 10)

        # Too many positional args
        with pytest.raises(TupleCreateError):
            schema.resolve_evolve(inst, (1, "a", 2, 3), {})

        # Overlap between positional and keyword changes
        with pytest.raises(TupleCreateError):
            schema.resolve_evolve(inst, (2,), {"a": 3})

        # Unresolved extra keyword
        with pytest.raises(TupleCreateError):
            schema.resolve_evolve(inst, (), {"unknown": 1})

    def test_evolve_nested_tupled_in_place_and_replace(self) -> None:
        schema = extract_tuple_schema(_Outer)
        inst = _Outer("orig", _Inner(10, 20))

        # Prefixed evolves existing nested instance in place (keeps inner.y == 20)
        assert schema.resolve_evolve(inst, (), {"inner_x": 77}) == [
            "orig",
            _Inner(77, 20),
        ]

        # Explicit replacement
        assert schema.resolve_evolve(inst, (), {"inner": _Inner(3, 4)}) == [
            "orig",
            _Inner(3, 4),
        ]

        # Conflict between explicit nested and prefixed
        with pytest.raises(TupleCreateError):
            schema.resolve_evolve(
                inst, (), {"inner": _Inner(3, 4), "inner_x": 5}
            )
