"""
TupleBase: Formatting, Smart Factory, Immutable Evolution, and JSON I/O

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:3]
"""

from collections.abc import Callable

__all__: list[str] = [
    "TupleBase",
]

import json
import typing as _typing
from functools import partial
from pathlib import Path
from typing import Any, Concatenate, Protocol, Self, overload

from typing_extensions import TypedDict

from ..._types import Types as _T  # noqa:N814
from .._field import UnitField
from ..format import FormatMixin
from . import _core
from ._core import Tupled
from ._error import TupleTypeError
from ._forge import extract_tuple_schema
from ._json import named_tuple_from_json, named_tuple_to_json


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

    def evolve(self, *args, **changes) -> Self:
        """Build a new instance with updated fields routed through cls.__new__"""
        cls: type[Self] = type(self)
        return cls(
            *extract_tuple_schema(cls).resolve_evolve(self, args, changes)
        )

    @classmethod
    def shaped[**P](cls, spec: _T.Call[P, object], /) -> _ShapeBinder[P]:
        """Functional factory `PointD = TupleBase.shaped(spec)(PointData)`.

        Note: Prefer subclassing `(DataTuple, TupleBase)` + `typed_ops` over `@shaped`
        class decoration whenever the class is used in type annotations or `.evolve()`.
        """
        _create_op, _evolve_op = cls.typed_ops(spec)

        def _shape[**Q, T](target: _T.Call[Q, T], /) -> _ShapedCls[Q, T, P]:
            return cls.mix(target, create=_create_op, evolve=_evolve_op)  # ty:ignore

        return _shape

    @overload
    @classmethod
    def typed_ops[**P](
        cls, spec: _T.Call[P, object], /
    ) -> tuple[_TypedCreate[P], _TypedEvolve[P]]: ...
    @overload
    @classmethod
    def typed_ops[**PC, **PE](
        cls,
        create_spec: _T.Call[PC, object],
        evolve_spec: _T.Call[PE, object],
        /,
    ) -> Pair[PC, PE]: ...
    @classmethod
    def typed_ops(
        cls,
        create_spec: _T.Call[..., object],
        evolve_spec: _T.Call[..., object] | None = None,
        /,
    ) -> tuple[_TypedCreate[Any], _TypedEvolve[Any]]:
        return (
            _TypedCreate(create_spec),
            _TypedEvolve(create_spec if evolve_spec is None else evolve_spec),
        )

    def fields(self) -> _T.Iter[tuple[str, Any]]:
        """Bypass custom __iter__ and yield all valid Member fields"""
        if not _core.is_namedtuple(self):
            raise TupleTypeError.unmixed(self)
        return _core.iter_tuplefields(self)

    def joins(self) -> _T.Iter:
        """Stream the visual representation joins (independent of __iter__)."""
        yield from self

    @staticmethod
    def member(target: object, /) -> _typing.TypeIs[TupleBase]:
        """Is the Target a TupleBase Instance?"""
        return isinstance(target, TupleBase)

    @classmethod
    def read(cls, path: Path, /) -> list[Self]:
        # TODO: create setup with read_one/multi and write_one/multi with and without Path
        """Deserialize a list of instances from a JSON file."""
        raw: object = json.loads(s=path.read_text(encoding="utf-8"))
        return named_tuple_from_json(cls, raw)

    # IDEA: json mixin!
    @classmethod
    def write(cls, path: Path, *items: Self, indent: int = 2) -> list[Any]:
        # TODO: create setup with read_one/multi and write_one/multi with and without Path
        """Serialize a variadic sequence of instances to a JSON file."""
        serialized: list[Any] = named_tuple_to_json(items)
        json_data: str = json.dumps(serialized, indent=indent)
        path.write_text(json_data, encoding="utf-8")
        return serialized

    @classmethod
    def mix[T](cls, target: type[T], /, **extra) -> _T._Intersect[T, Self]:
        """Inject Behaviour into Named Tuples"""
        namespace: dict[str, Any] = {
            "__qualname__": target.__qualname__,
            "__module__": target.__module__,
            "__doc__": target.__doc__,
            **extra,
        }
        return type(target.__name__, (target, cls), namespace)  # ty:ignore

    def __reduce__(
        self,
    ) -> tuple[type, _T.Tuple] | tuple[type, _T.Tuple, _T.StrDict]:
        """Pickle instance while bypassing custom __iter__"""
        raw_fields: _T.Tuple = tuple(tuple.__iter__(self))  # ty:ignore
        if state := getattr(self, "__dict__", None):
            return type(self), raw_fields, state
        return type(self), raw_fields


class _ShapedCls[**Q, T, **P](Protocol):
    """Static facade for functional PointD = TupleBase.shaped(spec)(PointData)."""

    def __call__(self, *args: Q.args, **kwargs: Q.kwargs) -> T: ...
    @property
    def create(self) -> _T.Call[P, T]: ...
    # TASK: figure out what is more important, create or evolve:
    # - create is needed when __new__ is not available or already used
    # - evolve allows for easily change any existing attribute
    # - create needs defaults or a handler in __new__, otherwise crash
    # - evolve has already all defaults on the existing instance
    # - create is nice for a common interface
    #   -> specializing it is basically the same as writing a new classmethod
    # - evolve is way more homogeneous when applying over entire setups
    # NOTE: conclusion
    # - using __new__ as default is superior, create as nice extension sometimes
    # - evolve is like the dataclasses.replace or NamedTuple._replace with extras
    # -> focus on evolve as primaty goal, create as bonus, __new__ as absolute gate
    def evolve(
        self, instance: T, /, *args: P.args, **kwargs: P.kwargs
    ) -> T: ...
    def read(self, path: Path, /) -> list[T]: ...
    def write(self, path: Path, *items: T, indent: int = 2) -> list[Any]: ...


class _ShapeBinder[**P](Protocol):
    def __call__[**Q, T](self, target: _T.Call[Q, T], /) -> _ShapedCls[Q, T, P]:
        """Type at least TupleBase.create() quite well as Decorator"""


class _TypedCreate[**P]:
    """Descriptor: bind `spec`'s signature onto classmethod `create` -> owner."""

    __slots__ = ("__wrapped__",)

    def __init__(self, spec: _T.Call[P, object], /) -> None:
        self.__wrapped__ = spec

    @overload
    def __get__[S](self, obj: None, owner: type[S], /) -> _T.Call[P, S]: ...
    @overload
    def __get__[S](
        self, obj: S, owner: type[S] | None = None, /
    ) -> _T.Call[P, S]: ...
    def __get__(
        self, obj: Any, owner: type[Any] | None = None, /
    ) -> _T.Call[..., Any]:
        target_cls: type[Any] = type(obj) if owner is None else owner
        return partial(TupleBase.create.__func__, target_cls)


class _TypedEvolve[**P]:
    """Descriptor: bind `spec`'s signature onto instance method `evolve` -> Self."""

    __slots__ = ("__wrapped__",)

    def __init__(self, spec: _T.Call[P, object], /) -> None:
        self.__wrapped__ = spec

    @overload
    def __get__[S](
        self, obj: None, owner: type[S], /
    ) -> _T.Call[Concatenate[S, P], S]: ...
    @overload
    def __get__[S](
        self, obj: S, owner: type[S] | None = None, /
    ) -> _T.Call[P, S]: ...
    def __get__(
        self, obj: Any, owner: type[Any] | None = None, /
    ) -> _T.Call[..., Any]:
        return (
            TupleBase.evolve if obj is None else partial(TupleBase.evolve, obj)
        )


type Pair[**PC, **PE] = tuple[_TypedCreate[PC], _TypedEvolve[PE]]
type Sig[**P] = Callable[P, object]

if __name__ == "__main__":
    from typing import NamedTuple, Unpack

    class PointFields(TypedDict, total=False, closed=True):
        x: int
        y: int

    def point_spec(**_kw: Unpack[PointFields]) -> None: ...

    class PointData(NamedTuple):
        x: int
        y: int

    class Point(PointData, TupleBase):
        create, evolve = TupleBase.typed_ops(point_spec)

    x = Point(3, 4)
    Point.create()  # Expected int, found Literal[""]
    x.evolve(y=3)

    class NextPointFields(TypedDict, total=False, closed=False):
        x: int
        y: int
        z: int

    def next_point_spec(**_kw: Unpack[NextPointFields]) -> None: ...

    @TupleBase.shaped(next_point_spec)
    class NextPointData(NamedTuple):
        x: int
        y: int
        z: int
        # create, evolve = TupleBase.typed_ops(next_point_spec)

    n1 = NextPointData.create(x=1)
    # n1.evolve(y=3)
    # NextPointData(1, 2, 3).evolve(y=4)
