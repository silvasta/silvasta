"""
Provide pure functional fragments ready to use or assemble

- Detect, Inspect, Neglect, Modify, whatever...

                                   DependencyLevel.sstcore.brick[0]

"""

from . import _check
from ._check import *

__all__: list[str] = [
    "clsname",
    "funcname",
    "objname",
    *_check.__all__,
    # modules
    "attr",
    "invoke",
    "sig",
    "typehint",
    "types",
    ## invoke
    "cli",
    "log",
    "rich",
]

# LATER: add dict::__dict__ again

from . import _attr as attr
from . import _invoke as invoke
from . import _sig as sig
from . import _typehint as typehint
from . import _types as types
from ._core import clsname, funcname, objname
from ._invoke import cli, log, rich
