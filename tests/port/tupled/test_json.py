from __future__ import annotations

import gc
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, NamedTuple, Optional, Union

import pytest

from sstcore.port.primitives._json import (
    JsonBundle,
    JsonCodec,
    JsonField,
    coerce_json,
    find_json_codec,
    to_json_value,
)

# ---------------------------------------------------------------------------
# Local test fixtures / codecs
# ---------------------------------------------------------------------------


class _DataclassCodec[T](JsonCodec[T]):
    def dump(self, item: T, /) -> dict[str, Any]:
        return {k: to_json_value(v) for k, v in vars(item).items()}

    def load(self, data: object, /) -> T:
        if not isinstance(data, dict):
            raise TypeError(f"Expected dict, got {type(data).__name__}")
        return self.cls(**data)


class _NamedTupleCodec[T](JsonCodec[T]):
    def dump(self, item: T, /) -> dict[str, Any]:
        return {k: to_json_value(v) for k, v in item._asdict().items()}

    def load(self, data: object, /) -> T:
        if not isinstance(data, dict):
            raise TypeError(f"Expected dict, got {type(data).__name__}")
        return self.cls(**data)


@dataclass
class Point:
    x: int
    y: int
    json = JsonField(_DataclassCodec)


@dataclass
class SubPoint(Point):
    z: int = 0


@dataclass
class Tag:
    label: str
    json = JsonField(_DataclassCodec)


class Pair(NamedTuple):
    a: int
    b: int


Pair.json = JsonField(_NamedTupleCodec).__get__(None, Pair)  # codec on class


# ---------------------------------------------------------------------------
# find_json_codec
# ---------------------------------------------------------------------------


class TestFindJsonCodec:
    def test_accepts_codec_instance(self) -> None:
        codec = _DataclassCodec(Point)
        assert find_json_codec(codec) is codec

    def test_accepts_class_with_json_field(self) -> None:
        codec = find_json_codec(Point)
        assert isinstance(codec, _DataclassCodec)
        assert codec.cls is Point

    def test_returns_none_for_instance_of_equipped_class(self) -> None:
        # find_json_codec expects a codec or a type, not an instance
        assert find_json_codec(Point(1, 2)) is None

    def test_returns_none_for_plain_class_or_non_codec_attr(self) -> None:
        class Plain:
            pass

        class FakeJson:
            json = {"not": "a codec"}

        assert find_json_codec(Plain) is None
        assert find_json_codec(FakeJson) is None
        assert find_json_codec(42) is None
        assert find_json_codec(None) is None


# ---------------------------------------------------------------------------
# to_json_value
# ---------------------------------------------------------------------------


class TestToJsonValue:
    def test_converts_codec_backed_object(self) -> None:
        assert to_json_value(Point(1, 2)) == {"x": 1, "y": 2}

    def test_converts_nested_mappings_lists_and_tuples(self) -> None:
        payload = {
            "point": Point(1, 2),
            "list": [Point(3, 4), (Tag("a"), 9)],
            "proxy": MappingProxyType({"k": Tag("b")}),
        }
        assert to_json_value(payload) == {
            "point": {"x": 1, "y": 2},
            "list": [{"x": 3, "y": 4}, [{"label": "a"}, 9]],
            "proxy": {"k": {"label": "b"}},
        }

    @pytest.mark.parametrize("raw", [1, 2.5, "abc", True, None])
    def test_primitives_pass_through(self, raw: object) -> None:
        assert to_json_value(raw) == raw


# ---------------------------------------------------------------------------
# coerce_json
# ---------------------------------------------------------------------------


class TestCoerceJson:
    def test_none_value_or_annotation_passes_through(self) -> None:
        assert coerce_json(Point, None) is None
        assert coerce_json(None, {"x": 1, "y": 2}) == {"x": 1, "y": 2}

    def test_direct_codec_backed_class(self) -> None:
        assert coerce_json(Point, {"x": 3, "y": 4}) == Point(3, 4)

    def test_non_dict_for_codec_backed_class_passes_through(self) -> None:
        assert coerce_json(Point, "not-a-dict") == "not-a-dict"

    @pytest.mark.parametrize(
        "ann", [Point | None, Optional[Point], Union[int, Point]]
    )
    def test_union_coerces_codec_member(self, ann: object) -> None:
        assert coerce_json(ann, {"x": 5, "y": 6}) == Point(5, 6)
        assert coerce_json(ann, 123) == 123

    def test_list_coercion_including_nested(self) -> None:
        raw = [{"x": 1, "y": 2}, {"x": 3, "y": 4}]
        assert coerce_json(list[Point], raw) == [Point(1, 2), Point(3, 4)]

        nested = [[{"x": 1, "y": 2}]]
        assert coerce_json(list[list[Point]], nested) == [[Point(1, 2)]]

    def test_variadic_tuple_coercion(self) -> None:
        raw = [{"x": 1, "y": 2}, {"x": 3, "y": 4}]
        result = coerce_json(tuple[Point, ...], raw)
        assert result == (Point(1, 2), Point(3, 4))
        assert isinstance(result, tuple)

    def test_fixed_tuple_coercion(self) -> None:
        raw = [{"x": 1, "y": 2}, "keep", {"label": "ok"}]
        result = coerce_json(tuple[Point, str, Tag], raw)
        assert result == (Point(1, 2), "keep", Tag("ok"))

    def test_empty_tuple_annotation_converts_list_to_tuple(self) -> None:
        assert coerce_json(tuple[()], [1, 2]) == (1, 2)

    def test_unmatched_annotation_passes_through(self) -> None:
        assert coerce_json(dict[str, int], {"a": 1}) == {"a": 1}
        assert coerce_json(int, 7) == 7


# ---------------------------------------------------------------------------
# JsonCodec
# ---------------------------------------------------------------------------


class TestJsonCodec:
    def test_is_unit_and_dump_batch_single_vs_iterable(self) -> None:
        codec = Point.json
        assert codec.is_unit(Point(1, 2))
        assert not codec.is_unit([Point(1, 2)])

        assert codec.dump_batch(Point(1, 2)) == [{"x": 1, "y": 2}]
        assert codec.dump_batch(p for p in [Point(1, 2), Point(3, 4)]) == [
            {"x": 1, "y": 2},
            {"x": 3, "y": 4},
        ]

    def test_dump_batch_disambiguates_iterable_unit_like_namedtuple(
        self,
    ) -> None:
        # NamedTuple is itself Iterable; is_unit must keep it as a single record
        codec = _NamedTupleCodec(Pair)
        assert codec.dump_batch(Pair(10, 20)) == [{"a": 10, "b": 20}]
        assert codec.dump_batch([Pair(1, 2), Pair(3, 4)]) == [
            {"a": 1, "b": 2},
            {"a": 3, "b": 4},
        ]

    def test_load_batch_valid_and_invalid(self) -> None:
        codec = Point.json
        assert codec.load_batch([{"x": 1, "y": 2}]) == [Point(1, 2)]

        with pytest.raises(TypeError):
            codec.load_batch({"x": 1, "y": 2})

    def test_write_and_read_roundtrip(self, tmp_path: Path) -> None:
        target = tmp_path / "points.json"
        items = [Point(1, 2), Point(3, 4)]

        payload = Point.json.write(target, items, indent=4)
        assert payload == [{"x": 1, "y": 2}, {"x": 3, "y": 4}]
        assert target.read_text(encoding="utf-8") == json.dumps(
            payload, indent=4
        )
        assert Point.json.read(target) == items


# ---------------------------------------------------------------------------
# JsonField
# ---------------------------------------------------------------------------


class TestJsonField:
    def test_class_access_caches_codec_per_subclass(self) -> None:
        assert Point.json is Point.json
        assert SubPoint.json is SubPoint.json
        assert Point.json is not SubPoint.json
        assert Point.json.cls is Point
        assert SubPoint.json.cls is SubPoint

    def test_instance_access_dumps_dict(self) -> None:
        p = Point(7, 8)
        assert p.json == {"x": 7, "y": 8}

        # Direct descriptor invocation with owner=None
        descriptor = Point.__dict__["json"]
        assert descriptor.__get__(p, None) == {"x": 7, "y": 8}

    def test_cache_does_not_leak_dynamic_classes(self) -> None:
        field = JsonField(_DataclassCodec)

        def make_and_bind() -> None:
            @dataclass
            class Ephemeral:
                v: int
                json = field

            _ = Ephemeral.json

        make_and_bind()
        gc.collect()
        assert len(field._cache) == 0


# ---------------------------------------------------------------------------
# JsonBundle
# ---------------------------------------------------------------------------


class TestJsonBundle:
    def test_init_accepts_classes_and_codecs_and_rejects_invalid(self) -> None:
        bundle = JsonBundle(points=Point, tags=_DataclassCodec(Tag))
        assert set(bundle.codecs) == {"points", "tags"}

        with pytest.raises(TypeError, match="has no JsonCodec"):
            JsonBundle(bad=int)

    def test_dump_and_load_roundtrip(self) -> None:
        bundle = JsonBundle(points=Point, tags=Tag)
        dumped = bundle.dump(points=[Point(1, 2)], tags=Tag("solo"))
        assert dumped == {
            "points": [{"x": 1, "y": 2}],
            "tags": [{"label": "solo"}],
        }

        loaded = bundle.load(dumped)
        assert loaded == {"points": [Point(1, 2)], "tags": [Tag("solo")]}

    def test_dump_unknown_group_raises_key_error(self) -> None:
        bundle = JsonBundle(points=Point)
        with pytest.raises(KeyError, match="Unknown JsonBundle schema"):
            bundle.dump(unknown=[])

    def test_load_defaults_missing_keys_and_ignores_extra_keys(self) -> None:
        bundle = JsonBundle(points=Point, tags=Tag)
        loaded = bundle.load({"points": [{"x": 9, "y": 0}], "extra": [1, 2]})
        assert loaded == {"points": [Point(9, 0)], "tags": []}

    def test_load_rejects_non_dict(self) -> None:
        bundle = JsonBundle(points=Point)
        with pytest.raises(TypeError, match="Expected JSON Object"):
            bundle.load([])

    def test_write_and_read_file_roundtrip(self, tmp_path: Path) -> None:
        path = tmp_path / "bundle.json"
        bundle = JsonBundle(points=Point, tags=Tag)

        written = bundle.write(
            path, indent=2, points=Point(1, 2), tags=[Tag("a")]
        )
        assert json.loads(path.read_text(encoding="utf-8")) == written
        assert bundle.read(path) == {
            "points": [Point(1, 2)],
            "tags": [Tag("a")],
        }
