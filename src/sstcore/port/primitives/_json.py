"""
Generic JSON Codec, Class-Cached Descriptor, and Multi-Schema Bundle

                     DependencyLevel.sstcore.port.primitives[0.1:1]
"""

__all__: list[str] = [
    "JsonCodec",
    "JsonField",
    "JsonBundle",
    "find_json_codec",
    "to_json_value",
    "coerce_json",
]

import collections.abc as _cabc
import json
import typing as _typing
from abc import ABC, abstractmethod
from pathlib import Path
from types import UnionType
from typing import Any, overload
from weakref import WeakKeyDictionary


def find_json_codec(target: object, /) -> JsonCodec[Any] | None:
    """Resolve a JsonCodec from a codec instance or a JsonField-equipped class."""
    if isinstance(target, JsonCodec):
        return target
    if isinstance(target, type) and isinstance(
        codec := getattr(target, "json", None), JsonCodec
    ):
        return codec
    return None


def to_json_value(target: object, /) -> Any:
    """Recursively convert codec-backed objects, mappings, and sequences."""
    if (codec := find_json_codec(type(target))) is not None:
        return codec.dump(target)
    if isinstance(target, _cabc.Mapping):
        return {key: to_json_value(value) for key, value in target.items()}
    if isinstance(target, (list, tuple)):
        return [to_json_value(value) for value in target]
    return target


def coerce_json(annotation: object, value: object, /) -> Any:
    """Reconstruct nested codec-backed types, Unions, lists, and tuples."""
    if value is None or annotation is None:
        return value

    origin: object = _typing.get_origin(annotation)
    target_cls: object = origin or annotation
    if (
        isinstance(value, dict)
        and (codec := find_json_codec(target_cls)) is not None
    ):
        return codec.load(value)

    args: tuple[object, ...] = _typing.get_args(annotation)
    if origin in (_typing.Union, UnionType):
        for member in args:
            member_cls: object = _typing.get_origin(member) or member
            if (
                isinstance(value, dict)
                and (codec := find_json_codec(member_cls)) is not None
            ):
                return codec.load(value)
        return value

    if origin is list and isinstance(value, list) and args:
        return [coerce_json(args[0], item) for item in value]

    if origin is tuple and isinstance(value, list):
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(coerce_json(args[0], item) for item in value)
        if args:
            return tuple(
                coerce_json(arg, item)
                for arg, item in zip(args, value, strict=False)
            )
        return tuple(value)

    return value


class JsonCodec[T](ABC):
    """Base JSON serializer/deserializer bound to a target type `cls`."""

    __slots__ = ("cls",)

    def __init__(self, cls: type[T], /) -> None:
        self.cls: type[T] = cls

    def is_unit(self, candidate: object, /) -> _typing.TypeIs[T]:
        """Disambiguate a single instance `T` from an `Iterable[T]`."""
        return isinstance(candidate, self.cls)

    @abstractmethod
    def dump(self, item: T, /) -> dict[str, Any]:
        """Serialize one instance into a JSON-ready dict."""

    @abstractmethod
    def load(self, data: object, /) -> T:
        """Deserialize a JSON object dict into one instance."""

    def dump_batch(
        self, items: T | _cabc.Iterable[T], /
    ) -> list[dict[str, Any]]:
        """Serialize one instance or an iterable of instances."""
        if self.is_unit(items):
            return [self.dump(items)]
        return [self.dump(item) for item in items]

    def load_batch(self, raw: object, /) -> list[T]:
        """Deserialize a JSON array into a list of instances."""
        if not isinstance(raw, list):
            raise TypeError(self.cls, raw, "Array")
        return [self.load(item) for item in raw]

    def write(
        self,
        path: Path,
        items: T | _cabc.Iterable[T],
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
    """Descriptor exposing cached JsonCodec[T] on class and dict on instance."""

    __slots__ = ("_codec_cls", "_cache")

    def __init__(self, codec_cls: type[JsonCodec[Any]], /) -> None:
        self._codec_cls: type[JsonCodec[Any]] = codec_cls
        self._cache: WeakKeyDictionary[type[Any], JsonCodec[Any]] = (
            WeakKeyDictionary()
        )

    def _bind[T](self, cls: type[T], /) -> JsonCodec[T]:
        if (codec := self._cache.get(cls)) is None:
            codec = self._codec_cls(cls)
            self._cache[cls] = codec
        return codec

    @overload
    def __get__[T](self, unit: None, owner: type[T], /) -> JsonCodec[T]: ...
    @overload
    def __get__(
        self, unit: object, owner: type[Any] | None = None, /
    ) -> dict[str, Any]: ...
    def __get__(self, unit: Any, owner: type[Any] | None = None, /) -> Any:
        cls: type[Any] = type(unit) if owner is None else owner
        codec: JsonCodec[Any] = self._bind(cls)
        return codec if unit is None else codec.dump(unit)


class JsonBundle:
    """Read/write heterogeneous codec-backed types in one JSON file."""

    __slots__ = ("codecs",)

    def __init__(self, **schemas: JsonCodec[Any] | type[Any]) -> None:
        codecs: dict[str, JsonCodec[Any]] = {}
        for name, schema in schemas.items():
            if (codec := find_json_codec(schema)) is None:
                raise TypeError(
                    f"Schema {name!r} ({schema!r}) has no JsonCodec"
                )
            codecs[name] = codec
        self.codecs = codecs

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
        self, path: Path, /, *, indent: int = 2, **groups: Any
    ) -> dict[str, list[dict[str, Any]]]:
        payload = self.dump(**groups)
        path.write_text(json.dumps(payload, indent=indent), encoding="utf-8")
        return payload

    def read(self, path: Path, /) -> dict[str, list[Any]]:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
        return self.load(raw)
