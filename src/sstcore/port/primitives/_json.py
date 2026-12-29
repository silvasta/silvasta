"""
Generic JSON Codec, Descriptor, and Multi-Schema Bundle

               DependencyLevel.sstcore.port.primitives[0.1:0]
"""

__all__: list[str] = [
    "JsonCodec",
    "JsonField",
    "JsonBundle",
    "to_json_value",
]

import collections.abc as _cabc
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, overload

from .._types import _T

type DumpFn[T] = Callable[[T], dict[str, Any]]
type LoadFn[T] = Callable[[type[T], object], T]
type EncoderFn = Callable[[object], Any]


def to_json_value(
    target: object,
    /,
    *,
    encoder: EncoderFn | None = None,
) -> Any:
    """Recursively convert Mappings and sequences; `encoder` runs before tuple."""
    if encoder is not None and (converted := encoder(target)) is not target:
        return to_json_value(converted, encoder=encoder)
    if isinstance(target, _cabc.Mapping):
        return {
            key: to_json_value(value, encoder=encoder)
            for key, value in target.items()
        }
    if isinstance(target, (list, tuple)):
        return [to_json_value(value, encoder=encoder) for value in target]
    return target


def _default_dump(item: object, /) -> dict[str, Any]:
    if isinstance(item, _cabc.Mapping):
        return to_json_value(item)
    raise TypeError(
        f"No JSON dump adapter configured for {type(item).__name__}"
    )


def _default_load[T](cls: type[T], data: object, /) -> T:
    if isinstance(data, dict):
        return cls(**data)
    raise TypeError(
        f"Expected dict for {cls.__name__}, got {type(data).__name__}"
    )


class JsonCodec[T]:
    """JSON serializer/deserializer bound to one type via pluggable dump/load."""

    __slots__ = ("cls", "_dump", "_load")

    def __init__(
        self,
        cls: type[T],
        /,
        *,
        dump: DumpFn[Any] = _default_dump,
        load: LoadFn[T] = _default_load,
    ) -> None:
        self.cls: type[T] = cls
        self._dump: DumpFn[Any] = dump
        self._load: LoadFn[T] = load

    def dump(self, item: T, /) -> dict[str, Any]:
        return self._dump(item)

    def dump_batch(self, items: T | _T.Iter[T], /) -> list[dict[str, Any]]:
        if isinstance(items, self.cls):
            return [self.dump(items)]
        return [self.dump(item) for item in items]  # ty:ignore FIX:

    def load(self, data: object, /) -> T:
        return self._load(self.cls, data)

    def load_batch(self, raw: object, /) -> list[T]:
        if not isinstance(raw, list):
            raise TypeError(
                f"Expected JSON Array for {self.cls.__name__}, "
                f"got {type(raw).__name__}"
            )
        return [self.load(item) for item in raw]

    def write(
        self,
        path: Path,
        items: T | _T.Iter[T],
        /,
        *,
        indent: int = 2,
    ) -> list[dict[str, Any]]:
        payload: list[dict[str, Any]] = self.dump_batch(items)
        path.write_text(json.dumps(payload, indent=indent), encoding="utf-8")
        return payload

    def read(self, path: Path, /) -> list[T]:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
        return self.load_batch(raw)


class JsonField:
    """Descriptor exposing JsonCodec[T] on class access and dict on instance access."""

    __slots__ = ("_dump", "_load")

    def __init__(
        self,
        *,
        dump: DumpFn[Any] = _default_dump,
        load: LoadFn[Any] = _default_load,
    ) -> None:
        self._dump: DumpFn[Any] = dump
        self._load: LoadFn[Any] = load

    @overload
    def __get__[T](self, unit: None, owner: type[T], /) -> JsonCodec[T]: ...
    @overload
    def __get__(
        self, unit: object, owner: type[Any] | None = None, /
    ) -> dict[str, Any]: ...
    def __get__(self, unit: Any, owner: type[Any] | None = None, /) -> Any:
        cls: type[Any] = type(unit) if owner is None else owner
        codec: JsonCodec[Any] = JsonCodec(cls, dump=self._dump, load=self._load)
        return codec if unit is None else codec.dump(unit)


def _resolve_codec(schema: JsonCodec[Any] | type[Any], /) -> JsonCodec[Any]:
    if isinstance(schema, JsonCodec):
        return schema
    if isinstance(attached := getattr(schema, "json", None), JsonCodec):
        return attached
    return JsonCodec(schema)


class JsonBundle:
    """Read/write heterogeneous JSON schemas in one file."""

    __slots__ = ("codecs",)

    def __init__(self, **schemas: JsonCodec[Any] | type[Any]) -> None:
        self.codecs: dict[str, JsonCodec[Any]] = {
            name: _resolve_codec(schema) for name, schema in schemas.items()
        }

    def dump(self, **groups: Any) -> dict[str, list[dict[str, Any]]]:
        payload: dict[str, list[dict[str, Any]]] = {}
        for name, items in groups.items():
            if (codec := self.codecs.get(name)) is None:
                raise KeyError(f"Unknown JsonBundle schema: {name!r}")
            payload[name] = codec.dump_batch(items)
        return payload

    def load(self, raw: object, /) -> dict[str, list[Any]]:
        if not isinstance(raw, dict):
            raise TypeError(
                f"Expected JSON Object for {type(self).__name__}, "
                f"got {type(raw).__name__}"
            )
        return {
            name: codec.load_batch(raw.get(name, []))
            for name, codec in self.codecs.items()
        }

    def write(
        self,
        path: Path,
        /,
        *,
        indent: int = 2,
        **groups: Any,
    ) -> dict[str, list[dict[str, Any]]]:
        payload: dict[str, list[dict[str, Any]]] = self.dump(**groups)
        path.write_text(json.dumps(payload, indent=indent), encoding="utf-8")
        return payload

    def read(self, path: Path, /) -> dict[str, list[Any]]:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
        return self.load(raw)
