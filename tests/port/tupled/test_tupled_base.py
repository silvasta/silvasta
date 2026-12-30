import pickle
from typing import NamedTuple, Unpack

import pytest
from typing_extensions import TypedDict

from sstcore.port.primitives.tupled import (
    Args,
    Kwargs,
    Params,
    TupleBase,
    is_tuplebase_cls,
)
from sstcore.port.primitives.tupled._zero import TupleTypeError


class _PointFields(TypedDict, total=False, closed=True):
    x: int
    y: int


def _point_spec(**_: Unpack[_PointFields]) -> None: ...


class _PointData(NamedTuple):
    x: int = 0
    y: int = 0


class Point(_PointData, TupleBase):
    create, evolve = TupleBase.typed(_point_spec)


@TupleBase.shaped(_point_spec)
class ShapedPoint(NamedTuple):
    x: int = 0
    y: int = 0


class UnmixedTuple(TupleBase, tuple):
    pass


class TestTupleBasePredicates:
    def test_is_tuplebase_cls(self) -> None:
        assert is_tuplebase_cls(Point)
        assert is_tuplebase_cls(Args)
        assert is_tuplebase_cls(Args[tuple])
        assert not is_tuplebase_cls(_PointData)
        assert not is_tuplebase_cls(Point(1, 2))
        assert not is_tuplebase_cls(int)

    def test_member_and_spans(self) -> None:
        pt = Point(1, 2)
        assert TupleBase.member(pt)
        assert not TupleBase.member((1, 2))
        assert Point.spans(pt)
        assert TupleBase.spans(pt)
        assert not Args.spans(pt)


class TestTupleBaseCreateAndEvolve:
    def test_create_defaults_and_kwargs(self) -> None:
        assert Point.create() == Point(0, 0)
        assert Point.create(x=3, y=4) == Point(3, 4)
        assert Point.create(5, 6) == Point(5, 6)

    def test_create_returns_existing_instance_unchanged(self) -> None:
        pt = Point(7, 8)
        assert Point.create(pt) is pt

    def test_evolve_bound_and_unbound(self) -> None:
        pt = Point(1, 2)
        assert pt.evolve(y=9) == Point(1, 9)
        assert pt == Point(1, 2)  # immutable
        assert Point.evolve(pt, x=10) == Point(10, 2)

    def test_typed_two_specs(self) -> None:
        def create_spec(x: int = 1, y: int = 2) -> None: ...
        def evolve_spec(*, x: int = 0, y: int = 0) -> None: ...

        class DualPoint(_PointData, TupleBase):
            create, evolve = TupleBase.typed(create_spec, evolve_spec)

        pt = DualPoint.create(x=4)
        assert pt == DualPoint(4, 0)
        assert pt.evolve(y=5) == DualPoint(4, 5)

    def test_shaped_decorator(self) -> None:
        pt = ShapedPoint.create(x=2, y=3)
        assert isinstance(pt, TupleBase)
        assert pt == (2, 3)
        assert pt.evolve(x=9) == (9, 3)


class TestTupleBaseUtilities:
    def test_fields_and_joins(self) -> None:
        pt = Point(3, 4)
        assert list(pt.fields()) == [("x", 3), ("y", 4)]
        assert list(pt.joins()) == [3, 4]

    def test_fields_on_unmixed_raises(self) -> None:
        raw = UnmixedTuple((1, 2))
        with pytest.raises(TupleTypeError):
            list(raw.fields())

    def test_mix_preserves_metadata(self) -> None:
        class Raw(NamedTuple):
            """raw doc"""

            a: int

        Mixed = TupleBase.mix(Raw, tag="ok")
        assert Mixed.__name__ == "Raw"
        assert Mixed.__doc__ == "raw doc"
        assert Mixed.tag == "ok"
        assert issubclass(Mixed, (Raw, TupleBase))

    @pytest.mark.parametrize(
        "obj",
        [
            Point(1, 2),
            Args((1, 2, 3)),
            Kwargs({"a": 1, "b": 2}),
            Params((1, "x"), {"k": 42}),
        ],
    )
    def test_pickle_roundtrip_with_custom_iter(self, obj: TupleBase) -> None:
        restored = pickle.loads(pickle.dumps(obj))
        assert restored == obj
        assert type(restored) is type(obj)
