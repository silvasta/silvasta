"""
Recursive JSON Serialization and Schema-Guided Deserialization for Tupled

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:2]
"""

__all__: list[str] = [
    "tupled_to_json",
    "tupled_from_json",
]

import typing as _typing
from types import UnionType
from typing import Any

from ...._types import _T
from .. import _zero
from .._zero import JsonTypeError, is_tuplebase_cls
from ._gear import TupleSchema, extract_tuple_schema


def tupled_to_json(items: _T.Iter[_zero.Tupled | _T.Tuple]) -> list[Any]:
    """Recursively convert NamedTuples into dicts without triggering custom __iter__."""

    def _to_json(target: object, /) -> Any:
        if _zero.is_namedtuple(target):
            return {
                field: _to_json(value)
                for field, value in _zero.iter_tuplefields(target)
            }
        if isinstance(target, dict):
            return {key: _to_json(value) for key, value in target.items()}
        if isinstance(target, (list, tuple)):
            return [_to_json(value) for value in target]
        return target

    return [_to_json(item) for item in items]


def tupled_from_json[T: _zero.Tupled](_cls: type[T], raw: Any) -> list[T]:
    """Reconstruct a Tupled (and nested Tupled fields) from a JSON object."""

    def _coerce_json(annotation: object, value: object, /) -> Any:
        """Reconstruct nested Tupled, Optional[Tupled], list, and tuple fields."""
        if value is None or annotation is None:
            return value

        origin: object = _typing.get_origin(annotation)
        target_cls: object = origin or annotation
        if _zero.is_tuplebase_cls(target_cls) and isinstance(value, dict):
            return _from_json(target_cls, value)

        args: tuple[object, ...] = _typing.get_args(annotation)
        if origin in (_typing.Union, UnionType):
            for member in args:
                member_cls: object = _typing.get_origin(member) or member
                if is_tuplebase_cls(member_cls) and isinstance(value, dict):
                    return _from_json(member_cls, value)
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

    def _from_json[B: _zero.Tupled](cls: type[B], data: object, /) -> B:
        if not isinstance(data, dict):
            raise JsonTypeError.expected(cls, data)
        schema: TupleSchema = extract_tuple_schema(cls)
        coerced: dict[str, Any] = {
            key: _coerce_json(schema.annotations.get(key), value)
            for key, value in data.items()
        }
        resolved: list[Any] = schema.resolve(cls, (), coerced)
        return cls(*resolved)

    if not isinstance(raw, list):
        raise JsonTypeError.expected(_cls, raw, what="Array")

    return [_from_json(_cls, item) for item in raw]
