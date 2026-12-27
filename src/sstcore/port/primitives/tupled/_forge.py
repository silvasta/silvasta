"""
Most basic parts

- Keep Attr Definition
- Assign general methods and dunders

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0]
"""

__all__: list[str] = [
    # identity
    "Tupled",
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_tuplebase_cls",
    "iter_tuplefields",
    # json
    "JsonTypeError",
    "named_tuple_from_json",
    "named_tuple_to_json",
    # parse and cache
    "_extract_kwargs",  # CHECK:
    "TupleInputTasks",
    "_TupleSchema",  # CHECK: expose locally
    "extract_tuple_schema",
]

import inspect as _inspect
import typing as _typing
from functools import cache
from types import UnionType
from typing import Any, NamedTuple, Self

from ..._types import _T
from ...empty import VOID
from ...raising import SstPortError

# NOTE: JSON needs all is_* definitions here and iter_tuplefields


def is_namedtuple(target: object, /) -> _typing.TypeIs[NamedTuple]:
    return is_namedtuple_cls(type(target))


def is_namedtuple_cls(target: object, /) -> _typing.TypeIs[type[NamedTuple]]:
    cls: object = _typing.get_origin(target) or target
    return (
        isinstance(cls, type)
        and issubclass(cls, tuple)
        and isinstance(fields := getattr(cls, "_fields", None), tuple)
        and all(isinstance(f, str) for f in fields)
        and callable(getattr(cls, "_asdict", None))
    )


def iter_tuplefields(target: NamedTuple, /) -> _T.Yield[tuple[str, Any]]:
    """Bypass custom __iter__ overrides to yield (field_name, value) pairs"""
    return zip(target._fields, tuple.__iter__(target), strict=True)


# NOTE: TupleSchemaCache-Pipeline just needs Tupled/is_tuplebase_cls


class Tupled:
    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        raise NotImplementedError(args, kwargs)


def is_tuplebase_cls(target: object, /) -> _typing.TypeIs[type[Tupled]]:
    cls: object = _typing.get_origin(target) or target
    return isinstance(cls, type) and issubclass(cls, Tupled)


#  LINE: -- JSON -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class JsonTypeError(SstPortError, TypeError):  # TODO: improve
    """Raise on Failures while Serializing"""

    def __init__(self, cls: type, fail: Any, /, expected: str = "object"):
        tup: str = cls.__name__
        other: str = type(fail).__name__
        super().__init__(f"{tup} expected JSON {expected}, got {other}")


def named_tuple_to_json(items: _T.Iter[Tupled | tuple]) -> list[Any]:
    """Recursively convert NamedTuples into dicts without triggering custom __iter__."""

    def _to_json(target: object, /) -> Any:
        if is_namedtuple(target):
            _fields = iter_tuplefields(target)
            return {field: _to_json(value) for field, value in _fields}

        if isinstance(target, dict):
            return {key: _to_json(value) for key, value in target.items()}

        if isinstance(target, (list, tuple)):
            return [_to_json(value) for value in target]

        return target

    return [_to_json(item) for item in items]


def named_tuple_from_json[T: Tupled](_cls: type[T], raw: Any) -> list[T]:
    """Reconstruct a Tupled (and nested Tupled fields) from a JSON object."""

    def _coerce_json(annotation: object, value: object, /) -> Any:
        """Reconstruct nested Tupled, Optional[Tupled], list, and tuple fields."""
        if value is None or annotation is None:
            return value

        origin: object = _typing.get_origin(annotation)
        target_cls: object = origin or annotation
        if is_tuplebase_cls(target_cls) and isinstance(value, dict):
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

    def _from_json[B: Tupled](cls: type[B], data: object, /) -> B:
        if not isinstance(data, dict):
            raise JsonTypeError(cls, data, expected="Object")
        annotations: _T.StrDict = extract_tuple_schema(cls).annotations
        fields: dict[str, Any] = {
            key: _coerce_json(annotations.get(key), value)
            for key, value in data.items()
        }
        return cls(**fields)

    if not isinstance(raw, list):
        raise JsonTypeError(_cls, raw, expected="Array")

    return [_from_json(_cls, item) for item in raw]


#  LINE: -- Utils around TupleSchema Cache -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class TupleInputTasks(NamedTuple):  # RENAME: or resolve?
    # TASK: definitely sync better with _TupleSchema,TupleBase
    """Helper: Define the Rules for the Resolving"""

    bound: _T.StrDict
    pending: _T.StrDict

    def __str__(self):
        return f"pending kwargs: {self.pending} (processed: {self.bound})"

    @classmethod
    def prepare(
        cls, fields: _T.StrTuple, args: _T.Tuple, kwargs: _T.StrDict
    ) -> Self:
        """Compare Fields with inputs and assign values to process"""
        return cls(  # WARN: strict=False?? maybe raise TupleError?
            bound=(bound := dict(zip(fields, args, strict=False))),
            pending=_extract_kwargs(fields, bound, kwargs),
        )

    def create_field_resolver(
        self, cls: type, defaults: _T.StrDict, annotations: _T.StrDict
    ) -> _T.StrCall:
        """Bind Resolver to process Field by Field"""

        def resolve(field: str) -> Any:
            """Extract recursively or return VOID on Fail"""
            field_type: object = annotations.get(field)
            field_value: object = self.bound.get(field)

            if is_tuplebase_cls(field_type):
                if field_value is not None:
                    return field_type.create(field_value)
                if prefixed := _extract_prefix(field, self.pending):
                    return field_type.create(**prefixed)
                return field_type.create()

            if field_value is not None:
                return field_value
            if field in defaults:
                return defaults[field]
            return VOID

        return resolve


# IDEA: mount on TupleInputTasks?
def _extract_prefix(field, pending: _T.StrDict, /) -> _T.StrDict:
    return {
        k.removeprefix(prefix): pending.pop(k)
        for k in list(pending)
        if k.startswith(prefix := f"{field}_")  # PARAM: prefix format
    }


# CHECK: expose this somehow?
def _extract_kwargs(fields: _T.StrTuple, bound: _T.StrDict, kwargs: _T.StrDict):
    """Extract and Match kwargs and mutate Bound In-Place"""
    pending: _T.StrDict = {}
    for field_name, field_value in kwargs.items():
        if field_name in fields:
            if field_name in bound:
                raise TypeError(f"Got multiple values for field {field_name!r}")
            bound[field_name] = field_value
        else:
            pending[field_name] = field_value
    return pending


#  LINE: -- Cache -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class _TupleSchema(NamedTuple):
    """Helper: Define the Order of the Annotation"""

    fields: _T.StrTuple
    defaults: _T.StrDict
    annotations: _T.StrDict


@cache
def extract_tuple_schema(cls: type[Tupled]) -> _TupleSchema:
    """Scan Custom Tuple.__new__ and provide Fields, Defaults and Annotations"""

    fields: tuple[str, ...] = getattr(cls, "_fields", ())
    defaults: dict[str, Any] = dict(getattr(cls, "_field_defaults", {}))
    sig: _inspect.Signature = _inspect.signature(cls.__new__)
    params: list[_inspect.Parameter] = list(sig.parameters.values())[1:]

    for field, param in zip(fields, params, strict=False):
        if (
            field not in defaults
            and param.default is not _inspect.Parameter.empty
        ):
            defaults[field] = param.default

    return _TupleSchema(fields, defaults, _typing.get_type_hints(cls))
