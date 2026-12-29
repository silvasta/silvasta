"""
Centralized Tuple Assembly Station: Mixins, Pure Data Schemas, and Shared Bases

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:4]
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

from ..._types import _T
from ...empty import VOID
from ._base import TupleBase

#  LINE: -- Var->KwArgs->Params -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ExplainedData[T: Any = Any](_typing.NamedTuple):
    origin: T
    title: str
    detail: Any = ""


class NamedValueData[T: Any = Any](_typing.NamedTuple):
    name: str
    value: T


class SingleTupleData[T: Any = Any](_typing.NamedTuple):
    data: T


class VariadicsData[
    # AI_QUESTION: if the parametrization below grows even more, how can I handle this?
    A: SingleTupleData = SingleTupleData,
    K: SingleTupleData = SingleTupleData,
    # AI: maybe some presets? locking in some data types or think if flexibility for the standard set is needed at all
    # - why not just tuple/dict like original args/kwargs all the time?
    # - or tuple/frozendict to keep everything immutable
    # - or sometimes list/dict when changes are continuous
    # - and to conclude, when make custom Mappings or Sequences sense?
    # summarized the flexible parameters have definitely advantages,
    # - still the question, how and when lock them down when needed or desired?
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
    # AI_QUESTION: the unused parameters are slightly an issue:
    # └╴󰌠  _data.py  4
    #   ├╴  `name` is unused ty  [82, 5]
    #   ├╴  `annotation` is unused ty  [83, 5]
    #   ├╴  `required` is unused ty  [85, 5]
    #   └╴  `readonly` is unused ty  [86, 5]
    # the point is when I set them to _private they don't only show up like this in the create/evolve, way worse they don't match their fields anymore!
    # - the function body is probably never touched somewhere, so just _,_,...=p1,p2,... silence them like this?
    # - otherwise it might be possible that ty meanwhile has some silencer for that, I am lookin for that since years... anything new from them?
) -> None: ...


class TypedVarData(_typing.NamedTuple):
    name: str
    annotation: Any = VOID
    required: bool = True
    readonly: bool = False

    create, evolve = TupleBase.typed(_typed_var_evolve_spec)


#  LINE: -- MultiParams -- -- - -- -- - -- -- - -- -- - -- -- - -- --

type Params = Any  # REMOVE:
type Args[T] = Any  # REMOVE:
type Kwargs[T] = Any  # REMOVE:


class _OriginalRaiserParamsFields(TypedDict, total=False, closed=True):
    text: Params
    error: Params
    text_args: Args[Any] | _T.Iter[Any]
    text_kwargs: Kwargs[Any] | _T.Map[str, Any]
    error_args: Args[Any] | _T.Iter[Any]
    error_kwargs: Kwargs[Any] | _T.Map[str, Any]


class RaiserParamsFields(TypedDict, total=False, closed=True):
    text: VariadicsData
    error: VariadicsData
    text_args: SingleTupleData[tuple] | _T.Iter
    text_kwargs: SingleTupleData[dict] | _T.Map[str, Any]
    error_args: SingleTupleData[tuple] | _T.Iter[Any]
    error_kwargs: SingleTupleData[dict] | _T.Map[str, Any]


def _raiser_params_evolve(**_kw: _U[RaiserParamsFields]): ...
def _raiser_params_create(
    text_args: SingleTupleData[tuple] | _T.Iter,
    text_kwargs: SingleTupleData[dict] | _T.Map[str, Any],
    error_args: SingleTupleData[tuple] | _T.Iter[Any],
    error_kwargs: SingleTupleData[dict] | _T.Map[str, Any],
):
    _, _, _, _ = text_args, text_kwargs, error_args, error_kwargs


class RaiserParamsData(_typing.NamedTuple):
    text: VariadicsData[SingleTupleData[tuple], SingleTupleData[dict]]
    error: VariadicsData[SingleTupleData[tuple], SingleTupleData[dict]]
    create, evolve = TupleBase.typed(
        # INFO: IDE view of TupleBase.typed:
        # def typed[**C, **E](
        #     create: Sig[C],
        #     evolve: Sig[E],
        #     /
        # ) -> Fields[C, E]
        # Use 2 Specs the first for create() and the second for evolve()
        _raiser_params_create,
        _raiser_params_evolve,
    )
