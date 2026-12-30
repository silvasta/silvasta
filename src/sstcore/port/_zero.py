"""
Support multiple Topics from DependencyLevel Zero

                                  DependencyLevel.sstcore.port[0:0]
"""

__all__: list[str] = [
    "portlink1",
    "is_private",
    "is_dunder",
    "is_definition",
]

import inspect
from typing import Any

from ._types import _T

# AI: looks like this module can easily be resolved
# - portlink1 -> primitives._zero
# - is_private/is_dunder close to annotate.Visibility
# - is_definition somehow to the newly to form primitives._typearg


def portlink1[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""
    # INFO: might move to primitives
    # silvan@omen-u2604:~/sstcore/src/sstcore|latest 
    # ⇒  rg portlink1
    # port/_zero.py
    # 8:    "portlink1",
    # 20:def portlink1[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:
    # port/primitives/format/_name.py
    # 36:from ..._zero import portlink1
    # 76:@portlink1(naming.NamingPattern)
    # 114:@portlink1(naming.FormatNormalize)
    # 152:@portlink1(naming.ExtractNormalize)
    # 183:@portlink1(naming.BidirectNaming)
    # 219:@portlink1(naming.NameParsing)
    # port/link/_control.py
    # 21:from .._zero import portlink1 as _portlink1
    # 82:@_portlink1(_def.LinkConfiguring)
    # 140:@_portlink1(_def.LinkSupport)
    # port/primitives/flow/_stop.py
    # 34:from ..._zero import portlink1
    # 200:@portlink1(StopGuard)
    # 266:@portlink1(StopGuard)
    # port/link/_operate.py
    # 33:from .._zero import portlink1
    # 101:@portlink1(_def.Reflecting)

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""
        return cls

    return wrapper


def is_private(attr: str, /) -> bool:
    """
    Find Location with outcommented function:

    error[missing-module-member]: Module `sstcore.port._zero` has no member `is_private`
      --> brick/reflect/_check.py:37:53
       |
    37 | from ...port._zero import is_definition, is_dunder, is_private
       |                                                     ^^^^^^^^^^

    error[missing-attribute]: Module `sstcore.port._zero` has no member `is_private`
      --> port/annotate.py:46:12
       |
    46 |         if _z.is_private(name):
       |            ^^^^^^^^^^^^^

    Found 2 diagnostics
    """
    return attr.startswith("_")


def is_dunder(attr: str, /) -> bool:
    """
    Find Location with outcommented function:

    error[missing-module-member]: Module `sstcore.port._zero` has no member `is_dunder`
    --> brick/reflect/_check.py:37:42
    |
    37 | from ...port._zero import is_definition, is_dunder, is_private
    |                                          ^^^^^^^^^

    error[missing-attribute]: Module `sstcore.port._zero` has no member `is_dunder`
    --> port/annotate.py:44:12
    |
    44 |         if _z.is_dunder(name):
    |            ^^^^^^^^^^^^

    Found 2 diagnostics
    """
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def is_definition(target: Any, /) -> bool:  # TODO: explain __doc__
    """
    Find Location with outcommented function:

    error[missing-module-member]: Module `sstcore.port._zero` has no member `is_definition`
    --> brick/reflect/_check.py:37:27
    |
    37 | from ...port._zero import is_definition, is_dunder, is_private
    |                           ^^^^^^^^^^^^^

    error[missing-module-member]: Module `sstcore.port._zero` has no member `is_definition`
    --> port/module/_func.py:32:21
    |
    32 | from .._zero import is_definition
    |                     ^^^^^^^^^^^^^

    error[missing-attribute]: Module `sstcore.port._zero` has no member `is_definition`
    --> port/primitives/_set.py:273:29
        |
    273 |         _target = target if _z.is_definition(target) else type(target)
        |                             ^^^^^^^^^^^^^^^^

    Found 3 diagnostics
    """
    return any(
        (
            inspect.isclass(target),
            inspect.isfunction(target),
            inspect.ismethod(target),
            inspect.isbuiltin(target),
        )
    )
