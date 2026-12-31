"""
Write and Expose the Shape of the Dynamically created Classes

- Analyze Mixins and Combinatorials and Draw the Result
- Provide the Type Checker with best Information (UX++)

                                  DependencyLevel.sstcore.port[0:2]
"""

__all__: list[str] = [
    "FilterParams",
]


from collections.abc import Iterable
from typing import Any, Protocol, Unpack

from typing_extensions import TypedDict

from .zero import LockedClsMeta
from .zero._announce import _DataClass
from .zero.empty import MayNot


class FilterParams(metaclass=LockedClsMeta):
    """Progressive TypedKwargs for the AttrFilter"""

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
