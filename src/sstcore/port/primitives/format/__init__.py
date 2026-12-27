"""
Apply basic formats

                     DependencyLevel.sstcore.port.primitives[0.1:0]
"""

from . import _apply, _define, _flag, _func, _name, _spec
from ._apply import *
from ._define import *
from ._flag import *
from ._func import *
from ._name import *
from ._spec import *

# NEXT: Errors!

__all__: list[str] = [
    *_apply.__all__,
    *_define.__all__,
    *_flag.__all__,
    *_func.__all__,
    *_name.__all__,
    *_spec.__all__,
    "fmt",
]

from . import _fmt as fmt

FORMATABLE_FOR_PLANNING_AND_DOCUMENTATION: dict[str, str] = {
    "a": "Don't use! - ascii",
    "b": "bit|bare - better drop bare",
    "c": "clsname?",
    "d": "",
    "e": "explain|extend",
    "f": "unsure",
    "g": "",
    "h": "",
    "i": "icon",
    "j": "",
    "k": "",
    "l": "",
    "m": "module: PROJECT.PATH.TO:ATTR:Cls.name",  # TODO: implement
    "n": "newline - line separated items",
    "o": "",
    "p": "",
    "q": "quiet?",
    "r": "Don't use! - repr",
    "s": "Don't use! - str",
    "t": "title?",
    "u": "",
    "v": "verbose - full output",
    "w": "",
    "x": "",
    "y": "",
    "z": "",
    #
    "": "default joins",
    ";": "custom separator",
}
