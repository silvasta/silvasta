"""
Write and Expose the Shape of the Dynamically created Classes

- Analyze Mixins and Combinatorials and Draw the Result
- Provide the Type Checker with best Information (UX++)

                                  DependencyLevel.sstcore.port[0:2]
"""  # TODO: outdated

__all__: list[str] = [
    "StubTypes",
    "AnnotationPresets",
    "AnnotationInputs",
    "Visibility",
    "FilterParams",
]


import enum as _enum
from collections.abc import Iterable
from typing import Any, Protocol, Unpack

from typing_extensions import TypedDict

from . import _zero as _z
from ._types import StubTypes, _DataClass, _LockedClsMeta
from .empty import MayNot
from .primitives import PresetMeta

# STRATEGY: sync with .inspecting, merge or find proper boundary
# - maybe export the results of the final: _typearg _tkw


class Visibility(_enum.IntFlag):  # TODO: sync with IntFlagView and _format
    """Govern Subset of Attribute Visibility States"""

    NONE = 0
    PUBLIC = _enum.auto()
    PRIVATE = _enum.auto()
    DUNDER = _enum.auto()
    HIDDEN = PRIVATE | DUNDER
    ALL = PUBLIC | PRIVATE | DUNDER

    @classmethod
    def classify(cls, name: str, /) -> Visibility:
        """Map Visibility according to _Attribute __Name__"""
        if _z.is_dunder(name):
            return cls.DUNDER
        if _z.is_private(name):
            return cls.PRIVATE
        return cls.PUBLIC

    @classmethod
    def combine(
        cls, public: bool, private: bool = False, dunder: bool = False, /
    ) -> Visibility:
        return cls(
            public * cls.PUBLIC | private * cls.PRIVATE | dunder * cls.DUNDER
        )

    @classmethod
    def resolve(cls, vis: int, /) -> Visibility:
        """Cast Int to Visibility or show clear Error"""
        if 0 <= vis <= (max := 2 ** len(cls) - 1):
            return cls(vis)
        raise ValueError(f"Bad Flag Number: {vis}, {max=} ({cls.__members__})")


class AnnotationInputs(metaclass=_LockedClsMeta):
    """Define the Parameter for the Annotations"""

    type Vis = Visibility | int  # TODO: fill more..


class AnnotationPresets(metaclass=PresetMeta):
    """
    Collect all Presets for the Typed Annotations:

    - Definition: port.annotate
    - Production: brick.call|reflect
    - Manufacture: forge.typed|any
    """

    DUNDERS: set[str] = {
        "__init__",
        "__new__",
        "__dict__",
        "__weakref__",
        "__doc__",
        "__module__",
        "__annotations__",
        "__subclasshook__",
    }
    CALLING: set[str] = {
        "__call__",
        "__getitem__",
    }  # RENAME: Call/Calling...
    CALL: set[str] = CALLING | {
        "__enter__",
        "__exit__",
        "__iter__",
    }
    PROTO_DUNDERS: set[str] = CALL | {
        "__next__",
        "__await__",
        "__aiter__",
        "__anext__",
    }
    PROTO_SUNDERS: set[str] = {
        "_is_protocol",
        "_is_runtime_protocol",
    }


class FilterParams(metaclass=_LockedClsMeta):
    """Progressive TypedKwargs for the AttrFilter"""

    """ TEMPORARY INFO with FilterParams outcommented
⇒  tc
error[missing-module-member]: Module `sstcore.port.annotate` has no member `FilterParams`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/forge/labor/_filter.py:21:30
   |
21 | from ...port.annotate import FilterParams as _FP  # noqa:N814
   |                              ^^^^^^^^^^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.annotate` has no member `FilterParams`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/structures/cached/_meta.py:34:25
   |
34 | from ...annotate import FilterParams as _FP  # noqa:N814
   |                         ^^^^^^^^^^^^^^^^^^^

Found 2 diagnostics
    """

    class MetaCall[T](Protocol):
        def __call__(self, /, **ckw: Unpack[FilterParams.Create]) -> T:
            """Type the Input for DataClass.__init__"""

    class Coercing(_DataClass, Protocol):  # TODO: send field for inspect
        def coerce(self, name: str, value: Any, /) -> Any:
            """Transform the raw value into desired type"""

    #  LINE: -- Framgents -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class _Flags(TypedDict, total=False):
        public: bool
        private: bool
        dunder: bool

    class _Include(TypedDict, total=False):
        include: Iterable[str]

    class _Exclude(TypedDict, total=False):
        exclude: Iterable[str]

    class _AddInclude(TypedDict, total=False):
        add_include: Iterable[str]

    class _AddExclude(TypedDict, total=False):
        add_exclude: Iterable[str]

    class _Invert(TypedDict, total=False):
        invert: bool

    #  LINE: -- Components -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class _Sets(_Include, _Exclude, total=False): ...

    class _Delta(_AddInclude, _AddExclude, total=False): ...

    class _Preset(_AddInclude, _Exclude, _Invert, total=False): ...

    class _Spec(_Sets, _Invert, total=False): ...

    class _Create(_Flags, _Spec, total=False): ...

    #  LINE: -- Closed  -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class Basic(_Spec, total=False, closed=True): ...

    class Empty(_Exclude, _Invert, total=False, closed=True): ...

    class Delta(_Delta, _Invert, total=False, closed=True): ...

    class Call(_Preset, total=False, closed=True): ...

    class Proto(_Preset, total=False, closed=True):
        include_dunders: MayNot[Iterable[str]]

    class Create(_Create, total=False, closed=True):
        """The TypedKwargs for the Filter(**ckw)"""

    class Evolve(_Create, _Delta, total=False, closed=True):
        """The full setup for evolving the current state"""

    # IDEA: unsure if needed
    class MustEvolve(_Create, _Delta, total=True, closed=True): ...
