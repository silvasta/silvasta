"""
Functions to Assemble NameSpace for Classes

                            DependencyLevel.sstcore.forge.engine[0]
"""

__all__: list[str] = [
    "update_static_func",
    "get_public_functions",
    #
    "copy_all",
    "rebase",
]


from types import FunctionType
from typing import Any

type NameSpace = dict[str, Any]
# MOVE: Types/Presets
SKIP: set[str] = {"__dict__", "__weakref__"}


def update_static_func(namespace: NameSpace, /):
    """Change all non-private methods into staticmethods"""
    namespace.update(get_public_functions(namespace))


def get_public_functions(namespace: NameSpace, /) -> NameSpace:
    # LATER: make public/private -> AttrFilter with way more options
    return {
        key: staticmethod(value)
        for key, value in namespace.items()
        if not key.startswith("_") and isinstance(value, FunctionType)
    }


def copy_all(cls: type, skip: set[str] = SKIP) -> dict[str, object]:
    """Extract Class NameSpace for a new Base (Builder/Meta)"""

    ns: NameSpace = {k: v for k, v in cls.__dict__.items() if k not in skip}

    ns["__module__"] = cls.__module__
    ns["__qualname__"] = getattr(cls, "__qualname__", cls.__name__)
    ns["__annotations__"] = dict(getattr(cls, "__annotations__", {}))

    return ns


def rebase(cls: type, base: type, skip=SKIP) -> type:
    """Copy Class NameSpace onto a new Base (Builder/Meta)"""

    return type(cls.__name__, (base,), copy_all(cls, skip))
