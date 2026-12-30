from typing import Any, Generic, ParamSpec, TypeVar

from sstcore.port.empty import VOID
from sstcore.port.primitives.flow._load import Loader
from sstcore.port.primitives.flow._typearg import (
    ParamSource,
    ResultSource,
    Sourced,
    TypeArg,
    _split_resolved_args,
)

P = ParamSpec("P")
T = TypeVar("T")
In = TypeVar("In")
Out = TypeVar("Out")


class _Pair(Generic[In, Out]):
    pass


class _StrToIntPair(_Pair[str, int]):
    pass


class _TypedLoader(Loader[[int, str], float]):
    pass


def _typed_func(a: int, b: str) -> bool:
    return True


def _untyped_func(x):
    return x


# ---------------------------------------------------------------------------
# ResultSource & ParamSource priority rules
# ---------------------------------------------------------------------------


class TestResultSourcePick:
    def test_generic_takes_highest_priority(self):
        picked = ResultSource.pick(int, str, float)
        assert picked == Sourced(int, ResultSource.GENERIC)

    def test_func_beats_default(self):
        picked = ResultSource.pick(VOID, str, float)
        assert picked == Sourced(str, ResultSource.FUNC)

    def test_default_beats_unbound_typevar(self):
        picked = ResultSource.pick(T, VOID, float)
        assert picked == Sourced(float, ResultSource.DEFAULT)

    def test_unbound_typevar_fallback(self):
        picked = ResultSource.pick(T, VOID, VOID)
        assert picked == Sourced(T, ResultSource.UNBOUND)

    def test_none_source_when_everything_missing(self):
        picked = ResultSource.pick(VOID, VOID, VOID)
        assert picked == Sourced(VOID, ResultSource.NONE)


class TestParamSourcePick:
    def test_generic_wins(self):
        assert ParamSource.pick((int,), (str,)) == Sourced(
            (int,), ParamSource.GENERIC
        )

    def test_func_fallback(self):
        assert ParamSource.pick(VOID, (str,)) == Sourced(
            (str,), ParamSource.FUNC
        )

    def test_unknown_fallback(self):
        assert ParamSource.pick(VOID, VOID) == Sourced(
            Ellipsis, ParamSource.UNKNOWN
        )


# ---------------------------------------------------------------------------
# _split_resolved_args
# ---------------------------------------------------------------------------


class TestSplitResolvedArgs:
    def test_empty_mapping(self):
        assert _split_resolved_args({}) == (VOID, VOID)

    def test_paramspec_and_typevar(self):
        assert _split_resolved_args({P: [int, str], T: float}) == (
            [int, str],
            float,
        )

    def test_two_arg_generic_without_paramspec(self):
        assert _split_resolved_args({In: str, Out: int}) == (str, int)

    def test_single_typevar(self):
        assert _split_resolved_args({T: bytes}) == (VOID, bytes)


# ---------------------------------------------------------------------------
# TypeArg.detect & formatting
# ---------------------------------------------------------------------------


class TestTypeArgDetect:
    def test_detect_from_generic_subclass(self):
        ta = TypeArg.detect(_TypedLoader(), origin=Loader)
        assert ta.result == Sourced(float, ResultSource.GENERIC)
        assert ta.params.source is ParamSource.GENERIC
        assert list(ta.params.value) == [int, str]

    def test_detect_from_two_arg_generic_without_paramspec(self):
        ta = TypeArg.detect(_StrToIntPair(), origin=_Pair)
        assert ta.params == Sourced(str, ParamSource.GENERIC)
        assert ta.result == Sourced(int, ResultSource.GENERIC)

    def test_detect_from_callable_func(self):
        ta = TypeArg.detect(object(), func=_typed_func)
        assert ta.params == Sourced((int, str), ParamSource.FUNC)
        assert ta.result == Sourced(bool, ResultSource.FUNC)
        assert ta.func_return is bool

    def test_detect_from_callable_target_directly(self):
        ta = TypeArg.detect(_typed_func)
        assert ta.params == Sourced((int, str), ParamSource.FUNC)
        assert ta.result == Sourced(bool, ResultSource.FUNC)

    def test_detect_from_untyped_func(self):
        ta = TypeArg.detect(_untyped_func)
        assert ta.params == Sourced((Any,), ParamSource.FUNC)
        assert ta.func_return is Any

    def test_detect_from_default_value(self):
        ta = TypeArg.detect(object(), default=3.14)
        assert ta.params == Sourced(Ellipsis, ParamSource.UNKNOWN)
        assert ta.result == Sourced(float, ResultSource.DEFAULT)
        assert ta.default_type is float

    def test_detect_default_none_preserved(self):
        ta = TypeArg.detect(object(), default=None)
        assert ta.default_type is None
        assert ta.result == Sourced(None, ResultSource.DEFAULT)

    def test_formatting_sig_render_summary_str_repr(self):
        ta = TypeArg.detect(object(), func=_typed_func, default=123)
        in_sig, out_sig = ta.sig()
        assert "int" in in_sig and "str" in in_sig
        assert "bool" in out_sig
        assert "->" in ta.render()
        assert "via func" in ta.summary()
        assert "via func" not in str(ta)
        assert "via func" in repr(ta)
        assert "result=func" in repr(ta)
        assert "default=int" in repr(ta)
