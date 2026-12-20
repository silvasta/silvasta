"""
Inspect arbitrary objects and safely pull out specific attributes

- Extract Type Information from Protocols and Classes for Stub Generation
- Execute functional stack together with Class Builder and Meta Constructors

                             DependencyLevel.sstcore.brick.labor[0]
"""

__all__: list[str] = [
    "is_async",
    "is_caller",
    "is_definition",
    "is_dunder",
    "is_dunder",
    "is_generator",
    "is_generic",
    "is_metaclass",
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_nullary",
    "is_private",
    "is_protocol",
    "is_subtype",
    "is_tkw",
    "is_tuple",
    "is_tuplebase_cls",
    "is_tuplebased",
    "is_type",
    "is_typed_dict",
    "is_untyped",
    "is_variadic",
]


import typing as _t
from typing import Generic, Protocol

from ...port._zero import is_definition, is_dunder, is_nullary, is_private
from ...port.primitives._tupled import (
    is_namedtuple,
    is_namedtuple_cls,
    is_tuplebase_cls,
    is_tuplebased,
)
from ...port.structures import is_typed_dict
from ._sig import is_async, is_generator
from ._typehint import _is_caller as is_caller
from ._typehint import _is_tkw as is_tkw
from ._types import is_metaclass, is_subtype, is_tuple, is_type, is_untyped

type _Variadic = _t.ParamSpec | _t.TypeVarTuple

_VARIADICS = _t.get_args(_Variadic.__value__)


def is_variadic(target: object, /) -> _t.TypeIs[_Variadic]:
    # CHECK: generally variadic? maybe better name
    return isinstance(target, _VARIADICS)


def is_protocol(cls: type) -> bool:
    """Check type first to avoid TypeError on second call"""
    return (
        isinstance(cls, type)
        and issubclass(cls, Protocol)
        and hasattr(cls, "_is_protocol")
    )


def is_generic(cls: type) -> bool:  # RENAME: is_abstract?
    return cls in (object, Protocol, Generic)
