"""
Centralized Assembly and Distribution of Structured Tuples

                     DependencyLevel.sstcore.port.primitives[0.1:3]
"""

from . import _engine, params
from ._engine import *
from .params import *

__all__: list[str] = [
    *params.__all__,
    "ExplainedTuple",
    "catalog",
    "TupleBase",
    "is_tuplebase_cls",
    *_engine.__all__,
    "iter_tuplefields",
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_tuplebase_cls",
    "is_string_map",
    "is_plain_seq",
    "Tupled",
    "TupleError",
]

from . import catalog
from ._base import TupleBase, is_tuplebase_cls
from ._zero import (
    Tupled,
    TupleError,
    is_namedtuple,
    is_namedtuple_cls,
    is_plain_seq,
    is_string_map,
    iter_tuplefields,
)
from .explain import ExplainedTuple


# class TupleTypes(metaclass=_LockedClsMeta):
# from ..._types import _LockedClsMeta
#     """Collect the different Tuple Inputs, Params and Types"""
#
#     Argable = params.Argable
#     Kwargable = params.Kwargable
#     VarKey = params.VarKey
#     Variadics = _core.Variadics
#     Feedable = _mixins.FeedMixin.Feedable
#     RawFeedable = _mixins.FeedMixin.RawFeedable
