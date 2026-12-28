"""
Centralized Assembly and Distribution of Structured Tuples

                     DependencyLevel.sstcore.port.primitives[0.1:3]
"""

from . import (
    _args,
    _base,
    _core,
    _explained,
    _json,
    _kwargs,
    _params,
    _var,
)
from ._args import *
from ._base import *
from ._core import *
from ._explained import *
from ._json import *
from ._kwargs import *
from ._params import *
from ._var import *

__all__: list[str] = [
    *_args.__all__,
    *_base.__all__,
    *_core.__all__,
    *_explained.__all__,
    *_json.__all__,
    *_kwargs.__all__,
    *_params.__all__,
    *_var.__all__,
    "TupleSchema",  # CHECK: why?
    "extract_tuple_schema",  # CHECK: why?
    "MapView",
    "VarsView",
    "SlotView",
    "catalog",
]


from . import _catalog as catalog
from ._forge import TupleSchema, extract_tuple_schema
from ._mixins import MapView, SlotView, VarsView
