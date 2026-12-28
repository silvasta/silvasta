"""
Centralized Assembly and Distribution of Structured Tuples

                     DependencyLevel.sstcore.port.primitives[0.1:3]
"""

from . import (
    _args,
    _base,
    _core,
    _explained,
    _forge,
    _json,
    _kwargs,
    _mixins,
    _params,
    _var,
)
from ._args import *
from ._base import *
from ._core import *
from ._explained import *
from ._forge import *
from ._json import *
from ._kwargs import *
from ._params import *
from ._var import *

__all__: list[str] = [
    *_args.__all__,
    *_base.__all__,
    *_core.__all__,
    *_explained.__all__,
    *_forge.__all__,
    *_json.__all__,
    *_kwargs.__all__,
    *_params.__all__,
    *_var.__all__,
    "tuple_errors",
    "TupleError",
    "catalog",
]

# AI: all regular imports belong below the __all__
# - the only exceptions are otherwise undesired: import *

from ..._types import _LockedClsMeta
from . import _catalog as catalog
from . import _error as tuple_errors
from ._error import TupleError


class TupleTypes(metaclass=_LockedClsMeta):  # CHECK: what is needed...
    """Inputs, payloads, and aliases collected after the stack has loaded.

    Leaf modules keep their own aliases (needed at their dependency level).
    This namespace is the map, not the source.
    """

    Argable = _args.Argable
    Kwargable = _kwargs.Kwargable
    VarKey = _kwargs.VarKey
    Variadics = _core.Variadics
    Feedable = _mixins.FeedMixin.Feedable
    RawFeedable = _mixins.FeedMixin.RawFeedable
