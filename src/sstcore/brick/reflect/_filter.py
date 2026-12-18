"""
Inspect arbitrary objects and safely pull out specific attributes

- Extract Type Information from Protocols and Classes for Stub Generation
- Execute functional stack together with Class Builder and Meta Constructors

                         DependencyLevel.sstcore.brick.reflect[1.1]
"""


# LATER: compare with port.link._operate or think about separate module here

__all__: list[str] = [
    "AttrFilter",
]

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from typing import Self, TypeIs
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...port.annotate import AnnotationPresets as _AP  # noqa:N814
from ...port.empty import VOID, May, MayNot
from ...port.primitives import LockedClsMeta
from ...port.structures import CachedDataclassMeta
from ._check import Visibility


class FilterParams(metaclass=LockedClsMeta):
    """Define the combinatorial TypedKwargs for the Filter"""

    type Vis = Visibility | int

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

    #  LINE: -- Closed (or Final) -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class Evolve(_Flags, _Sets, _Delta, _Invert, total=False, closed=True): ...

    class Basic(_Spec, total=False, closed=True): ...

    class Protocol(_Preset, total=False, closed=True):
        include_dunders: MayNot[Iterable[str]]

    class Call(_Preset, total=False, closed=True): ...

    class Resolve(_Delta, _Invert, total=False, closed=True): ...

    class Empty(_Exclude, _Invert, total=False, closed=True): ...  # FIX:


def _resolve_call(**tkw: _U[_FP.Call]):
    call: _FP.Basic = {  # NOTE: resolves from Call->Basic
        "include": frozenset(*_AP.CALLING, *tkw.get("add_include", ())),
        "exclude": frozenset(tkw.get("exclude", ())),
        "invert": tkw.get("invert", False),
    }
    return call


def _resolve_basic(**tkw: _U[_FP.Basic]):
    # INFO: use type hint for confirmation inside func body,
    # - No typehint as receiver complains about Iterable in tkw
    # - anyway __post_init__ will handle it
    # IDEA: for later: check CachedDataclassMeta.__call__?
    # - use _FP to parametrize this!
    # - completely open for Constructor signatures
    # - semi resolved for __post_init__
    # - fully typed in class definition
    basic: _FP.Basic = {
        "include": frozenset(tkw.get("include", ())),
        "exclude": frozenset(tkw.get("exclude", ())),
        "invert": tkw.get("invert", False),
    }
    return basic


_FP = FilterParams


@dataclass(frozen=True, slots=True)
class AttrFilter(
    metaclass=CachedDataclassMeta  # AI: that would be nice:, sig=_FP.Evolve):
):
    """
    Immutable Flyweight-cached Attribute Acceptance Filter

    - Deduplicat Instances globally from CachedDataclassMeta
    - Cache Constructor or Evolver with equivalent parameters
    - Resolve repeated calls to the same instance in memory

    Precedence (before optional inversion `~filter`):
        1. exclude -> False (explicit blacklist)
        2. include -> True  (explicit whitelist)
        3. mask    -> bool(self.mask & Visibility.classify(name))

    """

    public: bool = True
    private: bool = False
    dunder: bool = False
    include: frozenset[str] = frozenset()
    exclude: frozenset[str] = frozenset()
    invert: bool = False
    mask: Visibility = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Coerce incoming Iterables to frozenset and build Mask"""
        object.__setattr__(self, "include", frozenset(self.include))
        object.__setattr__(self, "exclude", frozenset(self.exclude))
        object.__setattr__(self, "mask", Visibility.combine(*self._flags))

    @property
    def _flags(self) -> tuple[bool, bool, bool]:
        return self.public, self.private, self.dunder

    @classmethod
    def member(cls, target: object) -> TypeIs[Self]:
        """Is the Target an Instance of the Cls?"""
        return isinstance(target, cls)

    def __call__(self, name: str, /) -> bool:  # LATER: accept iter? or *names?
        """Predicate check: returns True if attribute should be kept."""
        if name in self.exclude:
            hit = False
        elif name in self.include:
            hit = True
        else:
            hit = bool(self.mask & Visibility.classify(name))
        return hit ^ self.invert

    def mapped[V](self, mapping: Mapping[str, V], /) -> dict[str, V]:
        """Filter Mapping by Keys"""
        return {k: v for k, v in mapping.items() if self(k)}

    def named(self, names: Iterable[str], /) -> Iterator[str]:
        """Yield Matching Attribute Names"""
        for name in names:
            if self(name):
                yield name

    #  LINE: -- Evolve -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __invert__(self) -> Self:
        """Invert the filter acceptance logic (~filter)"""
        return replace(self, invert=not self.invert)

    def evolve(self, **tkw: _U[_FP.Evolve]) -> Self:
        """Create new AttrFilter with updated flags or merged sets"""

        _new_include = frozenset(tkw.get("include", self.include))
        if _added_in := frozenset(tkw.get("add_include", ())):
            _new_include |= _added_in

        _new_exclude = frozenset(tkw.get("exclude", self.exclude - _added_in))
        if _added_ex := frozenset(tkw.get("add_exclude", ())):
            _new_exclude |= _added_ex
            _new_include -= _added_ex

        return replace(
            self,
            public=tkw.get("public", self.public),
            private=tkw.get("private", self.private),
            dunder=tkw.get("dunder", self.dunder),
            include=_new_include,
            exclude=_new_exclude,
            invert=tkw.get("invert", self.invert),
        )

    def excluding(self, *names: str) -> Self:
        """Evolve with additional blacklisted names"""
        return self if not names else self.evolve(add_exclude=names)

    def including(self, *names: str) -> Self:
        """Evolve with additional whitelisted names"""
        return self if not names else self.evolve(add_include=names)

    def showing(self, visibility: Visibility | int, /) -> Self:
        """Enable additional Visibility flags"""
        return (
            self
            if (vis := Visibility.resolve(visibility)) == self.mask
            else self.evolve(
                public=self.public or bool(vis & Visibility.PUBLIC),
                private=self.private or bool(vis & Visibility.PRIVATE),
                dunder=self.dunder or bool(vis & Visibility.DUNDER),
            )
        )

    #  LINE: -- Create -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @classmethod
    def masked(cls, visibility: _FP.Vis, /, **tkw: _U[_FP.Basic]) -> Self:
        """Construct an AttrFilter directly from a Visibility bitmask."""
        vis: Visibility = Visibility.resolve(visibility)
        return cls(
            public=bool(vis & Visibility.PUBLIC),
            private=bool(vis & Visibility.PRIVATE),
            dunder=bool(vis & Visibility.DUNDER),
            **_resolve_basic(**tkw),
        )

    @classmethod
    def protocol(cls, **tkw: _U[_FP.Protocol]) -> Self:
        """Extract Protocol or Stubs, public + designated interface dunders"""
        dunders: Iterable[str] = {
            VOID: _AP.DUNDERS,
            None: (),
        }.get(tkw.get(include := "include_dunders", VOID), include)
        return cls(
            public=True,
            private=False,
            dunder=False,
            include=frozenset(*dunders, *tkw.get("add_include", ())),
            exclude=frozenset(tkw.get("exclude", ())),
            invert=tkw.get("invert", False),
        )

    @classmethod
    def forge(cls, **tkw: _U[_FP.Call]) -> Self:
        """Public attributes + standard calling/context/iterator dunders"""
        return cls(**_resolve_call(**tkw))

    @classmethod
    def calling(cls, **tkw: _U[_FP.Call]) -> Self:
        """Public attributes + direct invocation dunders (__call__, __getitem__)"""
        # AI_QUESTION: this below AnnotationPresets.CALLING, looks fine right?
        # CALLING: set[str] = {
        #     "__call__",
        #     "__getitem__",
        #     "__iter__",
        #     "__enter__",
        #     "__exit__", }
        return cls(**_resolve_call(**tkw))

    @classmethod
    def resolve(
        cls, filter: May[Self] = VOID, /, **tkw: _U[_FP.Resolve]
    ) -> Self:
        """Resolve AttrFilter-VOID-None into an active AttrFilter"""
        return (
            filter
            if cls.member(filter)
            else {
                VOID: cls.default(),
                None: cls.empty(),
            }[filter].evolve(**tkw)
        )

    @classmethod
    def default(cls, **tkw: _U[_FP.Basic]) -> Self:
        """Public attributes only"""
        return cls(
            include=frozenset(tkw.get("include", ())),
            exclude=frozenset(tkw.get("exclude", ())),
            invert=tkw.get("invert", False),
        )

    @classmethod
    def empty(cls, **tkw: _U[_FP.Empty]) -> Self:
        """Include everything except an explicit blacklist"""
        return cls(
            public=True,
            private=True,
            dunder=True,
            exclude=frozenset(tkw.get("exclude", ())),
            invert=tkw.get("invert", False),
        )
