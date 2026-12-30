"""Tests for `sstcore.port.primitives._zero`."""

from __future__ import annotations

from inspect import Signature
from typing import (
    Concatenate,
    Generic,
    ParamSpec,
    Protocol,
    TypeVar,
    TypeVarTuple,
)

import pytest

from sstcore.port.empty import VOID
from sstcore.port.primitives._zero import (
    is_concrete_type,
    is_type_param,
    resolve_schema_hints,
    resolve_type_args,
    resolve_type_env,
    resolve_type_hints,
    safe_sig,
    safe_type_hints,
    substitute_type_args,
)

# Module-level generics so `get_type_hints` can resolve annotations cleanly
T_legacy = TypeVar("T_legacy")


class Box[T]:
    item: T


class IntBox(Box[int]):
    pass


class BaseChain[T]:
    items: list[T]
    optional: T | None


class MidChain[U](BaseChain[list[U]]):
    extra: U


class LeafChain(MidChain[str]):
    pass


class LegacyBox(Generic[T_legacy]):
    value: T_legacy


class LegacyStrBox(LegacyBox[str]):
    pass


class FnHolder[**P, R]:
    pass


class ListParamsFn(FnHolder[[int, str], bool]):
    pass


class EllipsisFn(FnHolder[..., bool]):
    pass


class ConcatFn(FnHolder[Concatenate[int, ...], bool]):  # type: ignore[valid-type]
    pass


class VariadicHolder[*Ts, R]:
    pass


class ConcreteVariadic(VariadicHolder[int, str, float]):
    pass


class ProtoBase[T](Protocol):
    x: T


class ImplProto(ProtoBase[bytes]):
    x: bytes


class TestTypeParamPredicates:
    def test_is_type_param(self) -> None:
        T = TypeVar("T")
        P = ParamSpec("P")
        Ts = TypeVarTuple("Ts")
        assert is_type_param(T)
        assert is_type_param(P)
        assert is_type_param(Ts)
        assert is_type_param(Box.__type_params__[0])
        assert not is_type_param(int)
        assert not is_type_param(list[int])
        assert not is_type_param(VOID)

    @pytest.mark.parametrize(
        ("target", "expected"),
        [
            (int, True),
            (list[int], True),
            ((int, str), True),
            ([int, float], True),
            (VOID, False),
            (..., False),
            (T_legacy, False),
            ((int, T_legacy), False),
            ([int, VOID], False),
        ],
    )
    def test_is_concrete_type(self, target: object, expected: bool) -> None:
        assert is_concrete_type(target) is expected


class TestTypeEnvAndSubstitution:
    def test_pep695_subclass_and_instance_orig_class(self) -> None:
        (T,) = Box.__type_params__
        assert resolve_type_env(IntBox) == {T: int}
        assert resolve_type_args(IntBox, origin=Box) == {T: int}
        assert resolve_type_args(IntBox) == {}

        inst = Box[float]()
        assert resolve_type_args(inst) == {T: float}
        assert resolve_type_args(IntBox(), origin=Box) == {T: int}

    def test_multilevel_generic_chain_and_hints(self) -> None:
        (T,) = BaseChain.__type_params__
        (U,) = MidChain.__type_params__
        env = resolve_type_env(LeafChain)
        assert env == {U: str, T: list[str]}

        hints = resolve_type_hints(LeafChain)
        assert hints == {
            "items": list[list[str]],
            "optional": list[str] | None,
            "extra": str,
        }

    def test_legacy_generic_and_schema_hints(self) -> None:
        assert resolve_type_env(LegacyStrBox) == {T_legacy: str}
        assert resolve_type_hints(LegacyStrBox) == {"value": str}
        assert resolve_schema_hints(LegacyStrBox) == {"value": str}

    def test_protocol_and_generic_origins_are_skipped(self) -> None:
        (T,) = ProtoBase.__type_params__
        assert resolve_type_env(ImplProto) == {T: bytes}

    def test_paramspec_and_typevartuple_alignment(self) -> None:
        P, R = FnHolder.__type_params__
        assert resolve_type_env(ListParamsFn) == {P: [int, str], R: bool}
        assert resolve_type_env(EllipsisFn) == {P: ..., R: bool}

        Ts, VR = VariadicHolder.__type_params__
        assert resolve_type_env(ConcreteVariadic) == {
            Ts: (int, str),
            VR: float,
        }

    def test_substitute_type_args_variants(self) -> None:
        T = TypeVar("T")
        K = TypeVar("K")
        V = TypeVar("V")
        env = {T: int, K: str, V: bool}

        assert substitute_type_args(T, {}) is T
        assert substitute_type_args(T, env) is int
        assert substitute_type_args([T, K], env) == [int, str]
        assert substitute_type_args((T, K), env) == (int, str)
        assert substitute_type_args(T | None, env) == (int | None)
        assert substitute_type_args(list[T], env) == list[int]
        assert substitute_type_args(dict[K, V], env) == dict[str, bool]
        # Unmapped TypeVar remains untouched
        U = TypeVar("U")
        assert substitute_type_args(list[U], env) == list[U]


class TestSafeIntrospection:
    def test_safe_type_hints(self) -> None:
        def ok(a: int, b: str) -> bool:
            return True

        def broken(a: NonExistentForwardRef) -> None:  # type: ignore[name-defined]  # noqa: F821
            pass

        assert safe_type_hints(ok) == {"a": int, "b": str, "return": bool}
        assert safe_type_hints(broken) == {}
        assert safe_type_hints(42) == {}

    def test_safe_sig(self) -> None:
        def sample(x: int, y: str = "a") -> None:
            pass

        sig = safe_sig(sample)
        assert isinstance(sig, Signature)
        assert list(sig.parameters) == ["x", "y"]

        assert safe_sig(42) is VOID
        assert safe_sig(42, None) is None
