"""
Recursive JSON Serialization and Schema-Guided Deserialization for Tupled

  DependencyLevel.sstcore.port.primitives.tupled._engine[0.1.3.1:1]
"""

__all__: list[str] = [
    "TupleJsonCodec",
]

from typing import Any

from ...json._json import JsonCodec, coerce_json, to_json_value
from .._zero import Tupled, is_namedtuple, iter_tuplefields
from ._gear import TupleSchema, extract_tuple_schema


class TupleJsonCodec[T: Tupled](JsonCodec[T]):
    """TupleSchema-guided JSON codec."""

    __slots__ = ()

    def dump(self, item: T, /) -> dict[str, Any]:
        if not is_namedtuple(item):
            raise TypeError(self.cls, item, "NamedTuple")
        return {
            field: to_json_value(value)
            for field, value in iter_tuplefields(item)
        }

    def load(self, data: object, /) -> T:
        if not isinstance(data, dict):
            raise TypeError(self.cls, data)
        schema: TupleSchema = extract_tuple_schema(self.cls)
        coerced: dict[str, Any] = {
            key: coerce_json(schema.annotations.get(key), value)
            for key, value in data.items()
        }
        resolved: list[Any] = schema.resolve(self.cls, (), coerced)
        return self.cls(*resolved)
