"""
TupleBase: Formatting, Smart Factory, Immutable Evolution, and JSON I/O

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:2]
"""

__all__: list[str] = [
    "TupleBase",
    "ShapedCls",
    "ShapeBinder",
    "TypedCreate",
    "TypedEvolve",
    "is_tuplebase_cls",
]

import typing as _typing
from functools import partial
from pathlib import Path
from typing import Any, Concatenate, Protocol, Self, overload

from typing_extensions import TypedDict

from ..._types import Types as _T  # noqa:N814
from ...empty import MayNot
from .._field import UnitField
from .._json import JsonField
from ..format import FormatMixin
from . import _zero
from ._engine import TupleJsonCodec, TupleSchema, extract_tuple_schema

type Sig[**P] = _T.Call[P, object]

type Fields[**C, **E] = tuple[TypedCreate[C], TypedEvolve[E]]


def is_tuplebase_cls(target: object, /) -> _typing.TypeIs[type[TupleBase]]:
    """Is the target a TupleBase subclass?"""
    cls: object = _typing.get_origin(target) or target
    return isinstance(cls, type) and issubclass(cls, TupleBase)


class TupleBase(FormatMixin, _zero.Tupled):
    """Inject Formatting, Construction, Evolution, and JSON I/O into Tuples"""

    __iter__: Any
    _fields: _T.Tuple
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")
    json = JsonField(TupleJsonCodec)

    def evolve(self, *args, **changes) -> Self:
        """Update fields on new instance routed through cls.__new__"""
        cls: type[Self] = type(self)
        schema: TupleSchema = extract_tuple_schema(cls)
        return cls(*schema.resolve_evolve(self, args, changes))

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        """
        Universal smart factory for any TupleBase NamedTuple.

        - None fallback to empty defaults / child .create()
        - Auto-coerce raw Sequence / Mappings into child TupleBase types#CHECK:
        - Flatten prefix_kwargs (like text_args=... -> args=... )
        """
        return (
            cls(*extract_tuple_schema(cls).resolve(cls, args, kwargs))
            if not cls.exists_already(args, kwargs)
            else args[0]
        )

    @classmethod
    def exists_already(cls, arg: tuple, kw: dict, /) -> bool:
        return len(arg) == 1 and not kw and cls.spans(arg[0])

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
        if not _zero.is_namedtuple(self):
            raise _zero.TupleTypeError.unmixed(self)
        return _zero.iter_tuplefields(self)

    def joins(self) -> _T.Iter:
        """Stream the representation fragments"""
        yield from self

    @staticmethod
    def member(target: object, /) -> _typing.TypeIs[TupleBase]:
        """Is the Target a TupleBase Instance?"""
        return isinstance(target, TupleBase)

    @classmethod
    def spans(cls, target: object, /) -> _typing.TypeIs[Self]:
        """Is the Target (Sub)Class Instance of Self?"""
        return isinstance(target, cls)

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
