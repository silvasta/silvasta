"""
Write and Expose the Shape of the Dynamically created Classes

- Analyze Mixins and Combinatorials and Draw the Result
- Provide the Type Checker with best Information (UX++)

                                    DependencyLevel.sstcore.port[4]
"""  # TODO: outdated

__all__: list[str] = [
    "StubTypes",
    "AnnotationPresets",
    "FilterParams",
]


from collections.abc import Iterable
from typing import Any, Protocol, Unpack

from typing_extensions import TypedDict

# from ..brick.reflect import Visibility# NOTE: don't works anymore, anyway moves to port as well
from ._presets import PresetMeta
from ._types import StubTypes, _DataClass
from .empty import MayNot
from .primitives import LockedClsMeta


class FilterParams(metaclass=LockedClsMeta):
    """Define the combinatorial TypedKwargs for the Filter"""

    # type Vis = Visibility | int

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

    class _Spec(_Sets, _Invert, total=False): ...

    class _Preset(_AddInclude, _Exclude, _Invert, total=False): ...

    class _Create(_Flags, _Sets, _Invert, total=False): ...

    #  LINE: -- Closed (or Final) -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class Basic(_Spec, total=False, closed=True): ...

    class Empty(_Exclude, _Invert, total=False, closed=True): ...

    class Resolve(_Delta, _Invert, total=False, closed=True): ...

    class Call(_Preset, total=False, closed=True): ...

    class Proto(_Preset, total=False, closed=True):
        include_dunders: MayNot[Iterable[str]]

    class Create(_Create, total=False, closed=True):
        """AttrFilter(...) / metaclass __call__"""

    class Evolve(_Create, _Delta, total=False, closed=True):
        """replace/evolve: Construct plus add_include/add_exclude"""

    class Init[T](Protocol):
        def __call__(self, /, **tkw: Unpack[FilterParams.Create]) -> T:
            """Type the DataClassMeta.__call__ (or __init__/__new__)"""

    class Coercing(_DataClass, Protocol):  # TODO: send field for inspect
        def coerce(self, name: str, value: Any, /) -> Any:
            """Transform the raw value into desired type"""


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
    }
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
