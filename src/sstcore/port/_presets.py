"""
Group PreSets as Classes and Merge them to Modules

- bundle loose preset data for the different port modules
- belongs to their corresponding port module, import from there, not from here!

                                  DependencyLevel.sstcore.port[0:2]
"""  # TODO:

__all__: list[str] = [
    "PresetMeta",  # NEXT: where to expose??
    "LinkPresets",
]


from typing import Any

from ._types import Types as _T  # noqa: N814
from ._types import _LockedClsMeta
from .primitives import HashedTuple


class PresetMeta(_LockedClsMeta):
    # MOVE: back to ... ? (somewhere in primitives)
    def __new__(mcls, name: str, bases: _T.Bases, namespace: _T.NameSpace):
        """
        Convert Mutable Structures and lock everything possible

        - set  -> frozenset
        - list -> tuple
        - dict -> frozendict
        """
        frozen_items: dict[str, Any] = {
            key: HashedTuple.hash(value)
            for key, value in namespace.items()
            if not key.startswith("_")  # LATER: by toggle? (AttrFilter)
        }
        namespace.update(frozen_items)
        namespace.setdefault("__slots__", ())
        return super().__new__(mcls, name, bases, namespace)


class LinkPresets(metaclass=PresetMeta):  # MOVE: back to link
    DUNDERS: set[str] = {
        "__doc__",
        "__func__",
        "__portlinks__",
    }
    REFLECT: set[str] = {"detect", "collect", "project", "redact"}
    INIT: list[str] = ["__post_init__", "__init__"]

    # RENAME: config flags
    META_FLAGS = ("log", "report", "init", "rich", "printer", "merge")
    LINK_FLAGS = ("link", "port.link")
