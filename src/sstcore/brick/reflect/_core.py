"""
Inspect arbitrary objects and safely pull out specific attributes

- Extract Type Information from Protocols and Classes for Stub Generation
- Execute functional stack together with Class Builder and Meta Constructors

                             DependencyLevel.sstcore.brick.labor[0]
"""

__all__: list[str] = [
    "clsname",
    "funcname",
    "objname",
]


from collections.abc import Sequence
from typing import Any

from . import _attr

# NEXT: compare with port.primitives.format._fmt
# - almost everytrhing copied there...


def clsname(target: Any, /, default="") -> str:
    """Extract name from instance or class"""
    default: str = default or type(target).__name__
    return _attr.find(target, ("__name__",), default)


def funcname(target: Any, /, default="Func") -> str:
    """Check attribute list, provide match or default"""
    attrs: Sequence[str] = ("__name__", "__qualname__")
    return _attr.find(target, attrs, default)


def objname(target: Any, default: str = "", /) -> str:
    """Resolves the best identifying name for ANY object"""
    if name := _attr.find(target, attrs := ("__qualname__", "__name__"), ""):
        return name
    if type_name := _attr.find(type(target), attrs, ""):
        return type_name
    return default or type(target).__name__
