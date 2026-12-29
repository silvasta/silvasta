"""
TupleBase: Formatting, Smart Factory, Immutable Evolution, and JSON I/O

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:3]
"""

__all__: list[str] = [
    "TupleBase",
    "ShapedCls",
    "ShapeBinder",
    "TypedCreate",
    "TypedEvolve",
]

import json
import typing as _typing
from functools import partial
from pathlib import Path
from typing import Any, Concatenate, Protocol, Self, overload

from typing_extensions import TypedDict

from ..._types import Types as _T  # noqa:N814
from ...empty import MayNot
from .._field import UnitField
from ..format import FormatMixin
from . import _core
from ._errors import TupleTypeError
from ._forge import extract_tuple_schema
from ._json import named_tuple_from_json, named_tuple_to_json

type Sig[**P] = _T.Call[P, object]

type Fields[**C, **E] = tuple[TypedCreate[C], TypedEvolve[E]]


class TupleBase(FormatMixin, _core.Tupled):
    """Inject Formatting, Construction, Evolution, and JSON I/O into Tuples"""

    __iter__: Any
    _fields: _T.Tuple
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")

    def evolve(self, *args, **changes) -> Self:
        """Update fields on new instance routed through cls.__new__"""
        cls: type[Self] = type(self)
        return cls(
            *extract_tuple_schema(cls).resolve_evolve(self, args, changes)
        )

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        """
        Universal smart factory for any TupleBase NamedTuple.

        - None fallback to empty defaults / child .create()
        - Auto-coercion of raw Sequences/Mappings into child TupleBase types
        - Flattened prefix kwargs (e.g. text_args=..., error_kwargs=...)
        """
        # AI_QUESTION: what exactly happens for missing values?
        if len(args) == 1 and not kwargs and isinstance(args[0], cls):
            return args[0]
        return cls(*extract_tuple_schema(cls).resolve(cls, args, kwargs))

    @classmethod
    def shaped[**P](cls, spec: _T.Call[P, object], /) -> ShapeBinder[P]:
        """
        Apply Signatues to create() and evolve() like @TupleBase.shaped

        - only one works well but both together is somehow tricky...
        - use class MyTuple(TupleBase,MyTupleData):... for perfect results
        """
        _create_op, _evolve_op = cls.typed(spec)

        def _shape[**Q, T](target: _T.Call[Q, T], /) -> ShapedCls[Q, T, P]:
            return cls.mix(target, create=_create_op, evolve=_evolve_op)  # ty:ignore

        return _shape

    @overload
    @classmethod
    def typed[**S](cls, spec: Sig[S], /) -> Fields[S, S]:
        """Use 1 Spec to annotated both callable Fields"""

    @overload
    @classmethod
    def typed[**C, **E](cls, create: Sig[C], evolve: Sig[E], /) -> Fields[C, E]:
        """Use 2 Specs the first for create() and the second for evolve()"""

    @classmethod
    def typed(cls, create: Sig, evolve: MayNot[Sig] = None, /) -> Fields:
        """Install Descriptors equipped with Signatures in class body"""
        _evolve = create if evolve is None else evolve
        return TypedCreate(create), TypedEvolve(_evolve)

    def fields(self) -> _T.Iter[tuple[str, Any]]:
        """Provide all valid Member fields"""
        if not _core.is_namedtuple(self):
            raise TupleTypeError.unmixed(self)
        return _core.iter_tuplefields(self)

    def joins(self) -> _T.Iter:
        """Stream the representation fragments"""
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
        """Pickle instance and avoid custom __iter__ fails"""
        raw_fields: _T.Tuple = tuple(tuple.__iter__(self))  # ty:ignore
        if state := getattr(self, "__dict__", None):
            return type(self), raw_fields, state
        return type(self), raw_fields


class ShapedCls[**Q, T, **P](Protocol):
    """Static facade for functional Signature typing"""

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


class ShapeBinder[**P](Protocol):
    def __call__[**Q, T](self, target: _T.Call[Q, T], /) -> ShapedCls[Q, T, P]:
        """Type at least TupleBase.create() quite well as Decorator"""


class TypedCreate[**P]:
    """Bind Signature onto instance method create()"""

    __slots__ = ("__wrapped__",)

    def __init__(self, spec: _T.Call[P, object], /) -> None:
        self.__wrapped__ = spec

    @overload
    def __get__[S](self, unit: None, owner: type[S], /) -> _T.Call[P, S]: ...
    @overload
    def __get__[S](
        self, unit: S, owner: type[S] | None = None, /
    ) -> _T.Call[P, S]: ...
    def __get__(
        self, unit: Any, owner: type[Any] | None = None, /
    ) -> _T.Call[..., Any]:
        unit_cls: type[Any] = type(unit) if owner is None else owner
        return partial(TupleBase.create.__func__, unit_cls)


class TypedEvolve[**P]:
    """Bind Signature onto instance method evolve()"""

    __slots__ = ("__wrapped__",)

    def __init__(self, spec: _T.Call[P, object], /) -> None:
        self.__wrapped__ = spec

    @overload
    def __get__[S](
        self, unit: None, owner: type[S], /
    ) -> _T.Call[Concatenate[S, P], S]: ...
    @overload
    def __get__[S](
        self, unit: S, owner: MayNot[type[S]] = None, /
    ) -> _T.Call[P, S]: ...
    def __get__(self, unit: Any, owner: MayNot[type] = None, /) -> _T.Call:
        return (
            TupleBase.evolve
            if unit is None
            else partial(TupleBase.evolve, unit)
        )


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
        create, evolve = TupleBase.typed(point_spec)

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
        # create, evolve = TupleBase.typed(next_point_spec)

    n1 = NextPointData.create(x=1)
    # n1.evolve(y=3)
    # NextPointData(1, 2, 3).evolve(y=4)
