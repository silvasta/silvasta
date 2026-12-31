"""
Define the Raw TupleValues and Parameter Annotations

 DependencyLevel.sstcore.port.primitives.tupled._catalog[0.1.3.3:0]
"""

from ._mixins import *  # noqa: F403

__all__: list[str] = [
    "NamedValueData",
    "SingleTupleData",
    "VariadicsData",
    "ExplainedData",
    "SigVarData",
    "TypedVarData",
]


import typing as _typing
from inspect import _ParameterKind
from typing import Any
from typing import Unpack as _U  # noqa: N814

from typing_extensions import TypedDict

from ...._types import _T
from ....empty import VOID


class ExplainedData[T: Any = Any](_typing.NamedTuple):
    origin: T
    title: str
    detail: Any = ""


# TEST: T:Any or T=Any?
class NamedValueData[T: Any = Any](_typing.NamedTuple):
    name: str
    value: T


class SingleTupleData[T: Any = Any](_typing.NamedTuple):
    data: T


class VariadicsData[
    A: SingleTupleData = SingleTupleData,
    K: SingleTupleData = SingleTupleData,
](_typing.NamedTuple):
    args: A
    kwargs: K


#  LINE: -- SigVar -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SigVarData(_typing.NamedTuple):
    name: str
    kind: _ParameterKind
    default: Any = VOID  # CHECK: _empty?
    annotation: Any = VOID


#  LINE: -- TypeVar -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _typed_var_evolve_spec(
    name: str,
    annotation: Any,
    *,
    required: bool = False,
    readonly: bool = False,
) -> None:
    del name, annotation, required, readonly


class TypedVarData(_typing.NamedTuple):
    name: str
    annotation: Any = VOID
    required: bool = True
    readonly: bool = False

    # create, evolve = TupleBase.typed(_typed_var_evolve_spec)


#  LINE: -- NestedTuples -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class RaiserParamsFields(TypedDict, total=False, closed=True):
    # INFO: probably outdated
    text: VariadicsData
    error: VariadicsData
    text_args: SingleTupleData[tuple] | _T.Iter
    text_kwargs: SingleTupleData[dict] | _T.Map[str, Any]
    error_args: SingleTupleData[tuple] | _T.Iter[Any]
    error_kwargs: SingleTupleData[dict] | _T.Map[str, Any]


def _raiser_params_evolve(**_kw: _U[RaiserParamsFields]): ...
def _raiser_params_create(
    # FAIL: figure out how to define custom setups
    text_args: SingleTupleData[tuple] | _T.Iter,
    text_kwargs: SingleTupleData[dict] | _T.Map[str, Any],
    error_args: SingleTupleData[tuple] | _T.Iter[Any],
    error_kwargs: SingleTupleData[dict] | _T.Map[str, Any],
):
    del text_args, text_kwargs, error_args, error_kwargs


class RaiserParamsData(_typing.NamedTuple):
    # INFO: probably outdated
    text: VariadicsData[SingleTupleData[tuple], SingleTupleData[dict]]
    error: VariadicsData[SingleTupleData[tuple], SingleTupleData[dict]]
