import pytest

from sstcore.port.primitives._frozen import frozendict
from sstcore.port.primitives.tupled import (
    ARGS,
    KWARGS,
    PARAMS,
    Args,
    Kwargs,
    Params,
    Var,
    is_argable,
    is_kwargable,
    is_varkey,
)
from sstcore.port.primitives.tupled._zero import (
    TupleIndexError,
    TupleKeyError,
    TupleTypeError,
)


class _DictObj:
    def __init__(self) -> None:
        self.alpha = 1
        self.beta = "two"


class _SlotObj:
    __slots__ = ("s1", "s2")

    def __init__(self) -> None:
        self.s1 = 10
        self.s2 = 20


class _HybridObj:
    __slots__ = ("slot_a", "__dict__")

    def __init__(self) -> None:
        self.slot_a = "S"
        self.attr_b = "D"


# -- Var ----------------------------------------------------------------------


class TestVar:
    def test_construction_and_key_coercion(self) -> None:
        v = Var("x", 10)
        assert v.name == "x"
        assert v.value == 10
        assert isinstance(Var(123, "v").name, str)

    def test_named_and_gettr(self) -> None:
        v = Var("a", 1)
        assert Var.named(v) is v
        assert Var.named("hello") == Var("hello", "hello")
        assert Var.gettr(_DictObj(), "alpha") == Var("alpha", 1)

    def test_call_callable_and_non_callable(self) -> None:
        fn_var = Var("add", lambda a, b=0: a + b)
        assert fn_var(2, b=3) == 5

        val_var = Var("num", 42)
        result = val_var()
        assert isinstance(result, str)
        assert "Not Callable" in result

    def test_getitem_variants_and_errors(self) -> None:
        v = Var("key", 99)
        assert v[0] == "key"
        assert v[1] == 99
        assert v[:] == ("key", 99)
        assert v["key"] == 99

        with pytest.raises(TupleKeyError):
            _ = v["other"]
        with pytest.raises(TupleIndexError):
            _ = v[2]
        with pytest.raises(TupleIndexError):
            _ = v[-1]
        with pytest.raises(TupleTypeError):
            _ = v[True]  # type: ignore[index]
        with pytest.raises(TupleTypeError):
            _ = v[1.5]  # type: ignore[index]

    def test_feed_parts(self) -> None:
        v = Var("x", 7)
        assert v.parts() == ((), {"x": 7})
        assert v.feed(lambda x: x * 2) == 14


# -- Args ---------------------------------------------------------------------


class TestArgs:
    def test_construction_and_normalization(self) -> None:
        assert Args() == ARGS
        assert Args().data == ()

        existing = Args((1, 2))
        assert Args(existing) is existing

        lst = [1, 2]
        assert Args(lst).data is lst
        assert Args(range(3)).data == (0, 1, 2)
        assert Args.absorb(1, "a", 3).data == (1, "a", 3)

    @pytest.mark.parametrize("bad", ["text", b"bytes", 123, None])
    def test_rejects_text_and_non_iterables(self, bad: object) -> None:
        with pytest.raises(TupleTypeError):
            Args(bad)  # type: ignore[arg-type]

    def test_is_argable_predicates(self) -> None:
        assert is_argable(Args((1,)))
        assert is_argable([1, 2])
        assert is_argable((1, 2))
        assert not is_argable("abc")
        assert not is_argable(Var("a", 1))
        assert not is_argable(Kwargs(a=1))
        assert not is_argable(Params((1,)))

    def test_mapped_and_getitem(self) -> None:
        a = Args((Var("x", 10), Var("x", 20), 30))
        mapped = a.mapped()
        assert mapped["x"] == 10
        assert len(mapped) == 3  # deduplicated second "x"
        assert a[0] == Var("x", 10)
        assert a[1:] == (Var("x", 20), 30)
        assert a["x"] == 10

    def test_addition_and_radd(self) -> None:
        a = Args((1, 2))
        assert (a + Args((3,))) == Args((1, 2, 3))
        assert (a + [3, 4]) == Args((1, 2, 3, 4))
        assert ([0] + a) == [0, 1, 2]
        assert ((0,) + a) == (0, 1, 2)

        with pytest.raises(TypeError):
            _ = a + "nope"  # type: ignore[operator]
        with pytest.raises(TypeError):
            _ = a + {"k": 1}  # type: ignore[operator]

    def test_capture_vars(self) -> None:
        captured = Args.vars(_DictObj())
        assert Var("alpha", 1) in captured
        assert Var("beta", "two") in captured


# -- Kwargs -------------------------------------------------------------------


class TestKwargs:
    def test_construction_variants(self) -> None:
        empty = Kwargs()
        assert empty == KWARGS
        assert isinstance(empty.data, frozendict)

        from_dict = Kwargs({"a": 1})
        assert Kwargs(from_dict) is from_dict
        assert Kwargs(a=1, b=2).dict == {"a": 1, "b": 2}
        assert Kwargs(Var("k", 9)).dict == {"k": 9}
        assert Kwargs.absorb(x=1, y=2).dict == {"x": 1, "y": 2}
        assert isinstance(Kwargs(a=1).frozen, frozendict)

    def test_construction_errors(self) -> None:
        with pytest.raises(TupleTypeError):
            Kwargs({"a": 1}, b=2)  # type: ignore[call-overload]
        with pytest.raises(TupleTypeError):
            Kwargs([1, 2])  # type: ignore[call-overload]

    def test_predicates(self) -> None:
        assert is_kwargable(Kwargs(a=1))
        assert is_kwargable({"a": 1})
        assert is_kwargable(Var("a", 1))
        assert not is_kwargable([1, 2])

        assert is_varkey(Kwargs(a=1))
        assert is_varkey({"a": 1})
        assert is_varkey({"a", "b"})
        assert not is_varkey(["a"])

    def test_iteration_keys_and_getitem(self) -> None:
        kw = Kwargs(a=1, b=2, c=3)
        assert list(kw) == [Var("a", 1), Var("b", 2), Var("c", 3)]
        assert list(kw.keys()) == ["a", "b", "c"]
        assert {**kw} == {"a": 1, "b": 2, "c": 3}
        assert kw["b"] == 2
        assert kw[0] == 1
        assert kw[-1] == 3
        assert kw[1:] == Kwargs(b=2, c=3)

    def test_set_like_operators(self) -> None:
        kw = Kwargs(a=1, b=2, c=3)

        assert (kw | Kwargs(b=20, d=4)).dict == {
            "a": 1,
            "b": 20,
            "c": 3,
            "d": 4,
        }
        assert (kw | {"d": 4}).dict == {"a": 1, "b": 2, "c": 3, "d": 4}
        assert (kw | Var("e", 5)).dict == {"a": 1, "b": 2, "c": 3, "e": 5}
        assert ({"a": 99, "z": 0} | Kwargs(a=1)) == {"a": 1, "z": 0}

        assert (kw & {"a", "c", "missing"}).dict == {"a": 1, "c": 3}
        assert (kw & Kwargs(b=999)).dict == {"b": 2}
        assert (kw - {"b"}).dict == {"a": 1, "c": 3}
        assert (kw - {"a": 0, "c": 0}).dict == {"b": 2}

    def test_capture_vars(self) -> None:
        assert Kwargs.vars(_DictObj()).dict == {"alpha": 1, "beta": "two"}


# -- Params & FeedMixin -------------------------------------------------------


class TestParams:
    def test_construction_and_identity(self) -> None:
        assert Params() == PARAMS
        p = Params((1, 2), {"a": 3})
        assert Params(p) is p
        assert Params.absorb(1, 2, a=3) == p

        with pytest.raises(TupleTypeError):
            Params(p, {"extra": 1})

    def test_unpacking_and_getitem(self) -> None:
        p = Params((10, 20), {"x": 1, "y": 2})

        def target(
            a: int, b: int, *, x: int, y: int
        ) -> tuple[int, int, int, int]:
            return (a, b, x, y)

        assert target(*p, **p) == (10, 20, 1, 2)
        assert p[0] == 10
        assert p[:1] == (10,)
        assert p["x"] == 1

    def test_operators(self) -> None:
        p1 = Params((1,), {"a": 1, "b": 2})
        p2 = Params((2,), {"b": 20, "c": 3})

        merged = p1 | p2
        assert merged.args == Args((1, 2))
        assert merged.kwargs.dict == {"a": 1, "b": 20, "c": 3}

        assert (p1 | {"c": 3}).kwargs.dict == {"a": 1, "b": 2, "c": 3}
        assert ({"a": 99, "z": 0} | p1).kwargs.dict == {"a": 1, "b": 2, "z": 0}

        assert (p1 + [2, 3]).args == Args((1, 2, 3))
        assert ([0] + p1).args == Args((0, 1))
        assert (p1 & {"a"}).kwargs.dict == {"a": 1}
        assert (p1 - {"a"}).kwargs.dict == {"b": 2}

    def test_capture_vars_slots_inspect(self) -> None:
        v = Params.vars(_DictObj())
        assert v.args == ARGS
        assert v.kwargs.dict == {"alpha": 1, "beta": "two"}

        s = Params.slots(_SlotObj())
        assert s.kwargs == KWARGS
        assert Var("s1", 10) in s.args
        assert Var("s2", 20) in s.args

        insp = Params.inspect(_HybridObj())
        assert Var("slot_a", "S") in insp.args
        assert insp.kwargs.dict == {"attr_b": "D"}

    def test_feed_bind_and_matmul_composition(self) -> None:
        def collect(
            *args: object, **kwargs: object
        ) -> tuple[tuple[object, ...], dict[str, object]]:
            return args, kwargs

        p = Params((1,), {"a": 2})
        assert p.feed(collect) == ((1,), {"a": 2})
        assert p.bind(collect)(3, b=4) == ((1, 3), {"a": 2, "b": 4})

        composed = (0,) @ Args((1,)) @ Kwargs(a=2) @ {"b": 3}
        assert isinstance(composed, Params)
        assert composed.parts() == ((0, 1), {"a": 2, "b": 3})
        assert (composed @ collect) == ((0, 1), {"a": 2, "b": 3})
