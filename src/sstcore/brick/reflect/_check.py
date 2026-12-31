"""
Inspect arbitrary objects and safely pull out specific attributes

- Extract Type Information from Protocols and Classes for Stub Generation
- Execute functional stack together with Class Builder and Meta Constructors

                             DependencyLevel.sstcore.brick.labor[0]
"""

# AI: this might be used for checks that are declared later than port(.zero)

__all__: list[str] = [  # NOTE: forwarded to brick.reflect.__init__
    "is_async",
    "is_caller",
    "is_definition",
    "is_dunder",
    "is_dunder",
    "is_generator",
    "is_generic",
    "is_metaclass",
    "is_module",
    "is_namedtuple",
    "is_namedtuple_cls",
    "is_nullary",
    "is_private",
    "is_protocol",
    "is_subtype",
    "is_tkw",
    "is_tuple",
    "is_tuplebase_cls",
    "is_type",
    "is_typed_dict",
    "is_untyped",
]


import typing as _t

# INFO: outdated imports, will be resolved when clear is who exposes what
from ...port._zero import is_definition, is_dunder, is_private
from ...port.module import is_module
from ...port.primitives import is_nullary
from ...port.primitives.tupled import (
    is_namedtuple,
    is_namedtuple_cls,
    is_tuplebase_cls,
)
from ...port.structures import is_typed_dict
from ._sig import is_async, is_generator
from ._typehint import is_caller, is_tkw
from ._types import is_metaclass, is_subtype, is_tuple, is_type, is_untyped


def is_protocol(cls: type) -> bool:
    """Check type first to avoid TypeError on second call"""
    return (
        isinstance(cls, type)
        and issubclass(cls, _t.Protocol)
        and hasattr(cls, "_is_protocol")
    )


def is_generic(cls: type) -> bool:  # RENAME: is_abstract?
    return cls in (object, _t.Protocol, _t.Generic)
