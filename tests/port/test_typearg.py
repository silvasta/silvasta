# from typing import Any, Concatenate, ParamSpec, TypeVar
#
# import pytest
#
# from sstcore.port.empty import VOID
# from sstcore.port.primitives import Loader
# from sstcore.port.primitives.flow._typearg import (
#     ParamSource,
#     Sourced,
#     TypeArg,
#     ValueSource,
#     is_concrete,
#     resolve_type_args,
# )
# from sstcore.port.primitives.format import _fmt
#
# # -- Test Fixtures & Helper Types --------------------------------------------
#
#
# def _add(a: int, b: float) -> str:
#     return f"{a + b}"
#
#
# def _untyped(a, b):
#     return a + b
#
#
# def _fwd_param(x: MissingType) -> int:  # noqa: F821
#     return 1
#
#
# def _fwd_return(x: int) -> MissingRet:  # noqa: F821
#     return x
#
#
# def _fwd_param_no_return(x: MissingType):  # noqa: F821
#     return x
#
#
# class _IntLoader(Loader[[str], int]):
#     pass
#
#
# class _MidLoader[T](Loader[[bytes], list[T]]):
#     pass
#
#
# class _LeafLoader(_MidLoader[int]):
#     pass
#
#
# class _UnboundLoader[T](Loader[[str], T]):
#     pass
#
#
# class _ConcatLoader[**P](Loader[Concatenate[int, P], str]):
#     pass
#
#
# class _Box[T]:
#     pass
#
#
# class _Mapper[In, Out]:
#     pass
#
#
# class _Variadic[*Ts, Out]:
#     pass
#
#
# # -- 1. Loader(default=...) & Empty Loaders ----------------------------------
#
#
# def test_loader_default_only_does_not_inspect_loader_call() -> None:
#     loader = Loader(default=42)
#     ta = TypeArg.detect(loader, origin=Loader)
#
#     assert ta.value == Sourced(int, ValueSource.DEFAULT)
#     assert ta.params == Sourced(Ellipsis, ParamSource.UNKNOWN)
#     assert ta.func_return is VOID
#     assert ta.default_type is int
#     assert ta.render() == "(...) -> int"
#     assert ta.extras() == "default=int"
#
#
# def test_loader_default_none() -> None:
#     loader = Loader(default=None)
#     ta = TypeArg.detect(loader, origin=Loader)
#
#     assert ta.value == Sourced(None, ValueSource.DEFAULT)
#     assert ta.params == Sourced(Ellipsis, ParamSource.UNKNOWN)
#     assert ta.default_type is None
#     assert ta.render() == "(...) -> None"
#
#
# def test_loader_completely_empty() -> None:
#     loader = Loader()
#     ta = TypeArg.detect(loader, origin=Loader)
#
#     assert ta.value == Sourced(VOID, ValueSource.NONE)
#     assert ta.params == Sourced(Ellipsis, ParamSource.UNKNOWN)
#     assert ta.func_return is VOID
#     assert ta.default_type is VOID
#     assert ta.extras() == "-"
#
#
# # -- 2. Explicit func= and default= Overrides --------------------------------
#
#
# def test_explicit_func_override_is_respected() -> None:
#     loader = Loader(default=42)
#     ta = TypeArg.detect(loader, origin=Loader, func=_add)
#
#     assert ta.value == Sourced(str, ValueSource.FUNC)
#     assert ta.params == Sourced((int, float), ParamSource.FUNC)
#     assert ta.func_return is str
#     assert ta.default_type is int
#     assert ta.render() == "(int, float) -> str"
#
#
# def test_explicit_func_none_suppresses_target_func() -> None:
#     loader = Loader(_add, default=42)
#     ta = TypeArg.detect(loader, origin=Loader, func=None)
#
#     assert ta.value == Sourced(int, ValueSource.DEFAULT)
#     assert ta.params == Sourced(Ellipsis, ParamSource.UNKNOWN)
#     assert ta.func_return is VOID
#
#
# def test_explicit_default_override() -> None:
#     loader = Loader()
#     ta = TypeArg.detect(loader, origin=Loader, default=3.14)
#
#     assert ta.value == Sourced(float, ValueSource.DEFAULT)
#     assert ta.default_type is float
#
#
# # -- 3. ParamSpec & Generic Loader Instances ---------------------------------
#
#
# def test_loader_generic_paramspec_list() -> None:
#     loader = Loader[[int, str], bool]()
#     ta = TypeArg.detect(loader, origin=Loader)
#
#     assert ta.value == Sourced(bool, ValueSource.GENERIC)
#     assert ta.params == Sourced([int, str], ParamSource.GENERIC)
#     assert ta.render() == "(int, str) -> bool"
#     assert ta.summary() == "(int, str) -> bool via generic"
#
#
# def test_loader_generic_precedence_over_func_and_default() -> None:
#     loader = Loader[[str], bool](_add, default=99)
#     ta = TypeArg.detect(loader, origin=Loader)
#
#     assert ta.value == Sourced(bool, ValueSource.GENERIC)
#     assert ta.params == Sourced([str], ParamSource.GENERIC)
#     assert ta.func_return is str
#     assert ta.default_type is int
#     assert ta.extras() == "func=str, default=int"
#
#
# def test_loader_generic_ellipsis_paramspec() -> None:
#     loader = Loader[..., int]()
#     ta = TypeArg.detect(loader, origin=Loader)
#
#     assert ta.value == Sourced(int, ValueSource.GENERIC)
#     assert ta.params == Sourced(Ellipsis, ParamSource.GENERIC)
#     assert ta.render() == "(...) -> int"
#
#
# def test_loader_concatenate_paramspec() -> None:
#     ta = TypeArg.detect(_ConcatLoader(), origin=Loader)
#
#     assert ta.value == Sourced(str, ValueSource.GENERIC)
#     assert ta.params.source is ParamSource.GENERIC
#     assert "Concatenate" in _fmt.params(ta.params.value)
#
#
# # -- 4. Generic Subclasses & Multi-Hop Substitution --------------------------
#
#
# def test_direct_concrete_subclass_instance_and_class() -> None:
#     for target in (_IntLoader(), _IntLoader):
#         ta = TypeArg.detect(target, origin=Loader)
#         assert ta.value == Sourced(int, ValueSource.GENERIC)
#         assert ta.params == Sourced([str], ParamSource.GENERIC)
#         assert ta.render() == "(str) -> int"
#
#
# def test_multihop_typevar_substitution() -> None:
#     ta = TypeArg.detect(_LeafLoader(), origin=Loader)
#
#     assert ta.value == Sourced(list[int], ValueSource.GENERIC)
#     assert ta.params == Sourced([bytes], ParamSource.GENERIC)
#     assert ta.render() == "(bytes) -> list[int]"
#
#
# def test_unbound_generic_subclass() -> None:
#     ta = TypeArg.detect(_UnboundLoader(), origin=Loader)
#
#     assert ta.value.source is ValueSource.UNBOUND
#     assert isinstance(ta.value.value, TypeVar)
#     assert ta.params == Sourced([str], ParamSource.GENERIC)
#
#
# def test_unbound_subclass_falls_back_to_func_return() -> None:
#     ta = TypeArg.detect(_UnboundLoader(_add), origin=Loader)
#
#     assert ta.value == Sourced(str, ValueSource.FUNC)
#     assert ta.params == Sourced([str], ParamSource.GENERIC)
#
#
# # -- 5. Forward-Reference Annotations ----------------------------------------
#
#
# def test_forward_ref_on_param_preserves_concrete_return() -> None:
#     ta = TypeArg.detect(_fwd_param)
#
#     assert ta.value == Sourced(int, ValueSource.FUNC)
#     assert ta.func_return is int
#     assert ta.params == Sourced(("MissingType",), ParamSource.FUNC)
#
#
# def test_forward_ref_on_return_falls_back_to_signature() -> None:
#     ta = TypeArg.detect(_fwd_return)
#
#     assert ta.value == Sourced("MissingRet", ValueSource.FUNC)
#     assert ta.params == Sourced((int,), ParamSource.FUNC)
#
#
# def test_forward_ref_with_no_return_annotation() -> None:
#     ta = TypeArg.detect(_fwd_param_no_return)
#
#     assert ta.value == Sourced(VOID, ValueSource.NONE)
#     assert ta.func_return is VOID
#     assert ta.params == Sourced(("MissingType",), ParamSource.FUNC)
#
#
# # -- 6. Disjointed Callables & Arbitrary Generics ----------------------------
#
#
# def test_plain_typed_and_untyped_callables() -> None:
#     typed = TypeArg.detect(_add)
#     assert typed.value == Sourced(str, ValueSource.FUNC)
#     assert typed.params == Sourced((int, float), ParamSource.FUNC)
#
#     untyped = TypeArg.detect(_untyped)
#     assert untyped.value == Sourced(VOID, ValueSource.NONE)
#     assert untyped.params == Sourced((Any, Any), ParamSource.FUNC)
#
#
# def test_single_arg_generic() -> None:
#     ta = TypeArg.detect(_Box[int]())
#
#     assert ta.value == Sourced(int, ValueSource.GENERIC)
#     assert ta.params == Sourced(Ellipsis, ParamSource.UNKNOWN)
#
#
# def test_two_arg_generic_without_paramspec() -> None:
#     ta = TypeArg.detect(_Mapper[str, float]())
#
#     assert ta.params == Sourced(str, ValueSource.GENERIC)
#     assert ta.value == Sourced(float, ValueSource.GENERIC)
#
#
# def test_typevartuple_alignment() -> None:
#     resolved = resolve_type_args(_Variadic[int, str, bool]())
#     values = list(resolved.values())
#
#     assert values == [(int, str), bool]
#
#
# # -- 7. Helpers & Formatting -------------------------------------------------
#
#
# @pytest.mark.parametrize(
#     ("target", "expected"),
#     [
#         (int, True),
#         (list[int], True),
#         ((int, str), True),
#         ([int, str], True),
#         (VOID, False),
#         (Ellipsis, False),
#         (TypeVar("T"), False),
#         (ParamSpec("P"), False),
#         ((int, TypeVar("T")), False),
#         ([int, VOID], False),
#     ],
# )
# def test_is_concrete(target: object, expected: bool) -> None:
#     assert is_concrete(target) is expected
#
#
# def test_format_helpers() -> None:
#     assert _fmt.params(VOID) == "(...)"
#     assert _fmt.params(Ellipsis) == "(...)"
#     assert _fmt.params([int, str]) == "(int, str)"
#     assert _fmt.types(None) == "None"
#     assert _fmt.types(VOID) == "VOID"
#     assert _fmt.types(Ellipsis) == "..."
