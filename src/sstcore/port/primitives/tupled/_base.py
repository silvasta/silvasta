"""
Most basic parts

- Keep Attr Definition
- Assign general methods and dunders

            DependencyLevel.sstcore.port.primitives.tupled[0.1.2:0]
"""

__all__: list[str] = [
    "NamedValue",
    "SingleTuple",
    #
    "TupleBase",
    "is_tuplebased",
    "is_tuplebase_cls",
    "is_namedtuple",
    "is_namedtuple_cls",
    # tuple methods
    "merge_into_mapping",
    "merge_into_sequence",
    "get_named_value_item",
]

import builtins as _b
import collections.abc as _cabc
import inspect as _inspect
import json
import typing as _typing
from collections.abc import Callable
from functools import cache
from inspect import _ParameterKind
from pathlib import Path
from types import NotImplementedType, UnionType
from typing import Any, NamedTuple, Self, overload

from ... import empty as _empty
from ..._types import Types as _T  # noqa:N814
from ...empty import VOID
from .._field import UnitField
from .._hashed import HashedTuple
from ..format import FormatMixin, format_named_value

# NEXT: split split split split


class _NamedValue[T: Any = Any](_typing.NamedTuple):
    name: str
    value: T


class _SigVar(_typing.NamedTuple):
    name: str
    kind: _ParameterKind
    default: Any = _empty.VOID  # CHECK: just use inspect.Parameter._empty?
    annotation: Any = _empty.VOID  # CHECK: just use inspect.Parameter._empty?


class _SingleTuple[T: Any = Any](_typing.NamedTuple):
    data: T


class _Variadics[
    A: SingleTuple[Any] = SingleTuple[Any],
    K: SingleTuple[Any] = SingleTuple[Any],
](_typing.NamedTuple):
    args: A
    kwargs: K


class _ExplainBase[T: Any = Any](_typing.NamedTuple):
    origin: T
    title: str
    detail: Any = ""


#  LINE: -- Bases with Default Methods -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class NamedValue[T: Any = Any](_NamedValue[T]):
    """Define the Handling and Visualization of the Name and Value"""

    def __bool__(self) -> bool:
        return bool(self.value)

    def __format__(self, spec: str) -> str:
        return format_named_value(self, spec)

    def __getitem__(self, key: str | int) -> T | str:  # ty: ignore
        """Hardcore Encode Default Behaviour plus Var()[name]=value access"""
        return get_named_value_item(self, key)

    def keys(self) -> _cabc.KeysView[str]:
        return _cabc.KeysView({self.name: None})

    def hashed(self, strict: bool = True) -> HashedTuple:
        """Recursively Enforce Freeze and Hash (strict=False -> str(obj))"""
        return HashedTuple(*self, strict=strict)


class SingleTuple[T: Any = Any](_SingleTuple[T]):
    """Define the Forwarding of the Single Data Point"""

    def __iter__(self) -> _cabc.Iterator:
        yield from self.data

    def __len__(self) -> int:  # ty:ignore
        return len(self.data)

    def __bool__(self) -> bool:
        return bool(self.data)

    def __contains__(self, item: object) -> bool:
        return item in self.data

    @property
    def tuple(self) -> _b.tuple[T]:
        return _b.tuple(self.data)

    @property
    def list(self) -> _b.list[T]:
        return _b.list(self.data)

    @property
    def set(self) -> _b.set[T]:
        return _b.set(self.data) if HashedTuple.accepts(self.data) else set()


#  LINE: -- Field -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_tuplebased(target: object, /) -> _typing.TypeIs[TupleBase]:
    return isinstance(target, TupleBase)


def is_tuplebase_cls(target: object, /) -> _typing.TypeIs[type[TupleBase]]:
    cls: object = _typing.get_origin(target) or target
    return isinstance(cls, type) and issubclass(cls, TupleBase)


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


def iter_tuplefields(target: NamedTuple, /) -> _cabc.Iterator[tuple[str, Any]]:
    """Bypass custom __iter__ overrides to yield (field_name, value) pairs"""
    return zip(target._fields, tuple.__iter__(target), strict=True)


#  LINE: -- TupleBase -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class TupleBase(FormatMixin):
    """Inject Behaviour into NamedTuples"""

    __iter__: Any
    _fields: tuple[Any, ...]
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")

    def joins(self) -> _cabc.Iterator[Any]:
        """Stream the visual representation joins (independent of __iter__)."""
        yield from self

    def fields(self) -> _cabc.Iterator[tuple[str, Any]]:
        """Bypass custom __iter__ and yield all valid Member fields"""
        if not is_namedtuple(self):
            raise TypeError(f"Mix {type(self).__name__} into NamedTuple first!")
        return iter_tuplefields(self)

    def __reduce__(
        self,
    ) -> tuple[type, _T.Tuple] | tuple[type, _T.Tuple, _T.StrDict]:
        """Provide anchor for Pickling"""
        raw_fields: _T.Tuple = tuple(tuple.__iter__(self))  # ty:ignore
        if state := getattr(self, "__dict__", None):
            return type(self), raw_fields, state
        return type(self), raw_fields

    @classmethod
    def mix[T](cls, target: type[T], /) -> _T._NoIntersect[T, Self]:
        """Inject Behaviour into Named Tuples"""
        namespace: dict[str, Any] = {
            "__qualname__": target.__qualname__,
            "__module__": target.__module__,
            "__doc__": target.__doc__,
        }
        return type(target.__name__, (target, cls), namespace)  # ty:ignore

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        """
        Universal smart factory for any TupleBase NamedTuple.

        Supports:
          - None fallback to empty defaults / child .create()
          - Auto-coercion of raw Sequences/Mappings into child TupleBase types
          - Flattened prefix kwargs (e.g. text_args=..., error_kwargs=...)

        """
        if len(args) == 1 and not kwargs and isinstance(args[0], cls):
            return args[0]

        _fields, _defaults, _annotations = _tuple_schema(cls)

        if (n_a := len(args)) > (n_f := len(_fields)):
            raise TypeError(f"{_fn(cls)} Got {n_a} *args but takes max: {n_f}")

        _tasks = _TupleInputTasks.prepare(_fields, args, kwargs)
        _resolver = _tasks.create_field_resolver(cls, _defaults, _annotations)

        resolved: list[Any | VOID] = [_resolver(f) for f in _fields]

        _missing = [f for f, v in zip(_fields, resolved) if v is VOID]  # noqa:B905
        if _missing or _tasks.pending:
            raise TypeError(f"{_fn(cls)} failed! {_missing=} [{_tasks}]")

        return cls(*resolved)

    @classmethod
    def write(cls, path: Path, *items: Self, indent: int | None = 2) -> None:
        """Serialize Variadic Sequence of instances to a JSON file"""
        data: str = json.dumps(obj=_named_tuple_to_json(items), indent=indent)
        path.write_text(data, encoding="utf-8")

    @classmethod
    def read(cls, path: Path, /) -> list[Self]:
        """Deserialize a list of instances from a JSON file."""
        raw: object = json.loads(s=path.read_text(encoding="utf-8"))
        return _named_tuple_from_json(cls, raw)


def _named_tuple_to_json(items: _cabc.Iterable[TupleBase | tuple]) -> list[Any]:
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


def _named_tuple_from_json[T: TupleBase](_cls: type[T], raw: Any) -> list[T]:
    """Reconstruct a TupleBase (and nested TupleBase fields) from a JSON object."""

    def _coerce_json(annotation: object, value: object, /) -> Any:
        """Reconstruct nested TupleBase, Optional[TupleBase], list, and tuple fields."""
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

    def _from_json[B: TupleBase](cls: type[B], data: object, /) -> B:
        if not isinstance(data, dict):
            raise JsonTypeError(cls, data, expected="Object")
        annotations: _T.StrDict = _tuple_schema(cls).annotations
        fields: dict[str, Any] = {
            key: _coerce_json(annotations.get(key), value)
            for key, value in data.items()
        }
        return cls(**fields)

    if not isinstance(raw, list):
        raise JsonTypeError(_cls, raw, expected="Array")

    return [_from_json(_cls, item) for item in raw]


class JsonTypeError(TypeError):  # TODO: integrate SstError
    def __init__(self, cls: type, fail: Any, /, expected: str = "object"):
        tup: str = cls.__name__
        other: str = type(fail).__name__
        super().__init__(f"{tup} expected JSON {expected}, got {other}")


def _fn(cls) -> str:
    return f" {cls.__name__}.create()"


class _TupleInputTasks(NamedTuple):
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
        return cls(
            bound=(bound := dict(zip(fields, args, strict=False))),
            pending=_extract_kwargs(fields, bound, kwargs),
        )

    def create_field_resolver(
        self, cls: type, defaults: _T.StrDict, annotations: _T.StrDict
    ) -> Callable[[str], Any]:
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


def _extract_prefix(field, pending: _T.StrDict, /) -> _T.StrDict:
    return {
        k.removeprefix(prefix): pending.pop(k)
        for k in list(pending)
        if k.startswith(prefix := f"{field}_")  # PARAM: prefix format
    }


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


@cache
def _tuple_schema(cls: type[TupleBase]) -> _TupleSchema:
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


class _TupleSchema(NamedTuple):
    """Helper: Define the Order of the Annotation"""

    fields: _T.StrTuple
    defaults: _T.StrDict
    annotations: _T.StrDict


#  LINE: -- Attach to Cls -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def get_named_value_item[T](self, key: str | int) -> T | str:
    """Hardcore Encode Default Behaviour plus Var()[name]=value access"""
    if _typing.TYPE_CHECKING:
        key: Any = key
    match key:
        case int() as index if index == 0:
            return self.name
        case int() as index if index == 1:
            return self.value
        case int() as index:
            raise IndexError(f"{self} got {index=} but needs [0, 1]")
        case str() if key != (name := self.name):
            raise KeyError(f"{self} got {key=} but needs {name=}")
        case str():
            return self.value
        case _:
            raise TypeError(f"{self}: Unknown {type(key)}[{key=}]")


# REMOVE: if purpose not anymore discovered
# class _FromMapping(Protocol):
#     def __init__(self, data: _T.Map, /) -> None: ...
# class _FromIterable(Protocol):
#     def __init__(self, data: _T.Seq, /) -> None: ...


@overload
def merge_into_mapping[K, V](
    target: dict[K, V], extra: _T.Map
) -> dict[K | Any, V | Any]: ...
@overload
def merge_into_mapping[M: _T.Map](
    target: M, extra: _T.Map
) -> M | NotImplementedType: ...
def merge_into_mapping(target: _T.Map, extra: _T.Map, /) -> Any:
    """Apply {Target | Extra} to type of target with overwrites from extra"""

    if (cls := type(target)) is dict:
        return {**target, **extra}

    _payload = extra if type(extra) is dict else dict(extra)

    if (lhs_or := getattr(cls, "__or__", None)) is not None:
        _result = lhs_or(target, _payload)
        if _result is not NotImplemented and type(_result) is cls:
            return _result
    try:
        return cls({**target, **extra})  # ty:ignore
    except TypeError:
        return NotImplemented


@overload
def merge_into_sequence[T](
    target: tuple[T, ...], extra: _T.Seq
) -> tuple[T | Any, ...]: ...
@overload
def merge_into_sequence[T](target: list[T], extra: _T.Seq) -> list[T | Any]: ...
@overload
def merge_into_sequence[Seq: _T.Seq](
    target: Seq, extra: _T.Seq
) -> Seq | NotImplementedType: ...
def merge_into_sequence(target: _T.Seq, extra: _T.Seq, /) -> Any:
    """Apply [Target + Extra] to type of target with overwrites from extra"""

    if (cls := type(target)) is tuple:
        return (*target, *extra)
    if cls is list:
        return [*target, *extra]
    if issubclass(cls, (str, bytes, bytearray)):
        return NotImplemented

    if (lhs_add := getattr(cls, "__add__", None)) is not None:
        try:
            _payload = cls(extra)  # ty:ignore
        except TypeError:
            _payload = extra
        _result = lhs_add(target, _payload)
        if _result is not NotImplemented and type(_result) is cls:
            return _result

    try:
        return cls((*target, *extra))  # ty:ignore
    except TypeError:
        return NotImplemented
