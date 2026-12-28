"""
TupleBase: Formatting, Smart Factory, Immutable Evolution, and JSON I/O

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:3]
"""

__all__: list[str] = [
    "TupleBase",
    "is_tuplebased",
]

import json
import typing as _typing
from functools import partial
from pathlib import Path
from typing import Any, Self, reveal_type

from ..._types import Types as _T  # noqa:N814
from .._field import UnitField
from ..format import FormatMixin
from . import _core
from ._core import Tupled
from ._error import TupleTypeError
from ._forge import extract_tuple_schema
from ._json import named_tuple_from_json, named_tuple_to_json


def is_tuplebased(target: object, /) -> _typing.TypeIs[TupleBase]:
    """Is the target a TupleBase instance?"""
    return isinstance(target, TupleBase)


class TupleBase(FormatMixin, Tupled):
    """Inject Formatting, Construction, Evolution, and JSON I/O into Tuples"""

    __iter__: Any
    _fields: _T.Tuple
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")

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
        return cls(*extract_tuple_schema(cls).resolve(cls, args, kwargs))

    @classmethod  # TEST:
    def typed_ops[**P](
        cls, spec: _T.Call[P, object], /
    ) -> tuple[_TypedCreate[P], _TypedEvolve[P]]:
        """1-liner descriptor pair: `create, evolve = TupleBase.typed_ops(spec_fn)`.

        `spec` is type-only (ParamSpec). Runtime still hits TupleBase.create/evolve,
        so subclasses keep Self polymorphism.
        """
        return _TypedCreate(spec), _TypedEvolve(spec)

    @classmethod  # TEST:
    def shaped[**P](cls, spec: _T.Call[P, object], /):  # FIX: return invisible
        """@TupleBase.shaped(spec_fn) -> mix() + typed create() and evolve()"""
        _create_op, _evolve_op = cls.typed_ops(spec)

        def _shape[T](target: type[T]) -> type[T]:
            return cls.mix(target, create=_create_op, evolve=_evolve_op)

        return _shape

    def evolve(self, **changes: Any) -> Self:
        """
        Build a new instance with updated fields, routed through cls.__new__

        - TupleBase fields accept the same flattened prefixes as create()
        - but *evolve* the current child rather than replacing it.. !?
        """
        cls: type[Self] = type(self)
        return cls(*extract_tuple_schema(cls).resolve_evolve(self, changes))

    def joins(self) -> _T.Iter:
        """Stream the visual representation joins (independent of __iter__)."""
        yield from self

    def fields(self) -> _T.Iter[tuple[str, Any]]:
        """Bypass custom __iter__ and yield all valid Member fields"""
        if not _core.is_namedtuple(self):
            raise TupleTypeError.unmixed(self)
        return _core.iter_tuplefields(self)

    def __reduce__(
        self,
    ) -> tuple[type, _T.Tuple] | tuple[type, _T.Tuple, _T.StrDict]:
        """Provide pickle reduction bypassing custom __iter__"""
        raw_fields: _T.Tuple = tuple(tuple.__iter__(self))  # ty:ignore
        if state := getattr(self, "__dict__", None):
            return type(self), raw_fields, state
        return type(self), raw_fields

    @classmethod
    def mix[T](cls, target: type[T], /, **extra) -> _T._NoIntersect[T, Self]:
        """Inject Behaviour into Named Tuples"""
        namespace: dict[str, Any] = {
            "__qualname__": target.__qualname__,
            "__module__": target.__module__,
            "__doc__": target.__doc__,
            **extra,
        }
        return type(target.__name__, (target, cls), namespace)  # ty:ignore

    @classmethod
    def write(cls, path: Path, *items: Self, indent: int = 2) -> list[Any]:
        """Serialize a variadic sequence of instances to a JSON file."""
        serialized: list[Any] = named_tuple_to_json(items)
        json_data: str = json.dumps(serialized, indent=indent)
        path.write_text(json_data, encoding="utf-8")
        return serialized

    # TODO: create setup with read_one/multi and write_one/multi with and without Path

    @classmethod
    def read(cls, path: Path, /) -> list[Self]:
        """Deserialize a list of instances from a JSON file."""
        raw: object = json.loads(s=path.read_text(encoding="utf-8"))
        return named_tuple_from_json(cls, raw)


class _TypedCreate[**P]:
    """Descriptor: bind `spec`'s signature onto classmethod `create` -> owner."""

    __slots__ = ("__wrapped__",)

    def __init__(self, spec: _T.Call[P, object], /):
        self.__wrapped__ = spec

    def __get__[S](
        self, obj: object, owner: type[S] | None = None
    ) -> _T.Call[P, S]:
        # if owner is None:
        #     owner = type(obj)  # ty:ignore
        return partial(TupleBase.create.__func__, owner or type(obj))


class _TypedEvolve[**P]:
    """Descriptor: bind `spec`'s signature onto instance method `evolve` -> Self."""

    __slots__ = ("__wrapped__",)

    def __init__(self, spec: _T.Call[P, object], /) -> None:
        self.__wrapped__ = spec

    def __get__[S](
        self, obj: S | None, owner: type[S] | None = None
    ) -> _T.Call[P, S]:
        return (
            TupleBase.evolve if obj is None else partial(TupleBase.evolve, obj)  # ty:ignore FIX:
        )


if __name__ == "__main__":
    from typing import NamedTuple, TypedDict, Unpack

    class PointKw(TypedDict, total=False):
        x: int
        y: int

    def point_spec(
        # x: int = 0,
        # y: int = 0,
        **tkw: Unpack[PointKw],
    ) -> None: ...

    class PointData(NamedTuple):
        x: int
        y: int

    class Point(PointData, TupleBase):
        # AI: this looks promising
        create, evolve = TupleBase.typed_ops(point_spec)

    x = Point(3, 4)  # works
    Point.create(x="")  # flags correctly as false
    x.evolve(y=3)  # works

    PointD = TupleBase.shaped(point_spec)(PointData)
    PointD(1, 2)
    PointD.create("xx")
    reveal_type(PointD)
    reveal_type(TupleBase.shaped)
    reveal_type(TupleBase.shaped(point_spec))

    @TupleBase.shaped(point_spec)
    class NextPointData(NamedTuple):
        x: int
        y: int
        z: int

    n1 = NextPointData(1, 2, 3)
    reveal_type(n1)
    # n1.create
    # n2 = NextPointData.evolve()
