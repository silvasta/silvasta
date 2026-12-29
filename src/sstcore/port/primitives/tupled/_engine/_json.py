"""
Recursive JSON Serialization and Schema-Guided Deserialization for Tupled

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:2]
"""

__all__: list[str] = [
    "tupled_json",
    "dump_tupled",
    "load_tupled",
]

import typing as _typing
from types import UnionType
from typing import Any

from ..._json import JsonField, to_json_value
from .._base import is_tuplebase_cls
from .._zero import Tupled, is_namedtuple, iter_tuplefields
from ._gear import TupleSchema, extract_tuple_schema


def _encode_namedtuple(target: object, /) -> Any:
    if is_namedtuple(target):
        return dict(iter_tuplefields(target))
    return target


def _coerce_json(annotation: object, value: object, /) -> Any:
    if value is None or annotation is None:
        return value

    origin: object = _typing.get_origin(annotation)
    target_cls: object = origin or annotation
    if is_tuplebase_cls(target_cls) and isinstance(value, dict):
        return load_tupled(target_cls, value)

    args: tuple[object, ...] = _typing.get_args(annotation)
    if origin in (_typing.Union, UnionType):
        for member in args:
            member_cls: object = _typing.get_origin(member) or member
            if is_tuplebase_cls(member_cls) and isinstance(value, dict):
                return load_tupled(member_cls, value)
        return value

    if origin is list and isinstance(value, list) and args:
        return [_coerce_json(args[0], item) for item in value]

    if origin is tuple and isinstance(value, list):
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_coerce_json(args[0], item) for item in value)
        if args:
            return tuple(
                _coerce_json(arg, item)
                for arg, item in zip(args, value, strict=False)
            )
        return tuple(value)

    return value


def dump_tupled(item: Tupled, /) -> dict[str, Any]:
    if not is_namedtuple(item):
        raise TypeError(type(item), item, "NamedTuple")
    return to_json_value(item, encoder=_encode_namedtuple)


def load_tupled[T: Tupled](cls: type[T], data: object, /) -> T:
    if not isinstance(data, dict):
        raise TypeError(cls, data)
    schema: TupleSchema = extract_tuple_schema(cls)
    coerced: dict[str, Any] = {
        key: _coerce_json(schema.annotations.get(key), value)
        for key, value in data.items()
    }
    return cls(*schema.resolve(cls, (), coerced))


tupled_json = JsonField(dump=dump_tupled, load=load_tupled)
