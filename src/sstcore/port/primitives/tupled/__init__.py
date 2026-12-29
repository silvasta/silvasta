"""
Centralized Assembly and Distribution of Structured Tuples

                     DependencyLevel.sstcore.port.primitives[0.1:3]
"""

from . import (
    _args,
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
from ._core import *
from ._explained import *
from ._forge import *
from ._json import *
from ._kwargs import *
from ._params import *
from ._var import *

__all__: list[str] = [
    "TupleError",
    "tuple_errors",
    *_args.__all__,
    *_core.__all__,
    *_explained.__all__,
    *_forge.__all__,
    *_json.__all__,
    *_kwargs.__all__,
    *_params.__all__,
    *_var.__all__,
    "TupleBase",
    "catalog",
]

# NOTE: all regular imports belong below the __all__
# - the only exceptions are otherwise undesired: import *

from ..._types import _LockedClsMeta
from . import _catalog as catalog
from . import _errors as tuple_errors
from ._base import TupleBase
from ._errors import TupleError


class TupleTypes(metaclass=_LockedClsMeta):
    """Collect the different Tuple Inputs, Params and Types"""

    Argable = _args.Argable
    Kwargable = _kwargs.Kwargable
    VarKey = _kwargs.VarKey
    Variadics = _core.Variadics
    Feedable = _mixins.FeedMixin.Feedable
    RawFeedable = _mixins.FeedMixin.RawFeedable
