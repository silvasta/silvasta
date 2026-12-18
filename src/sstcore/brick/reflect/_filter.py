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
from typing import Self, TypeIs, reveal_type
from typing import Unpack as _U  # noqa:N814

from ...port.annotate import AnnotationPresets as _AP  # noqa:N814
from ...port.annotate import FilterParams as _FP  # noqa:N814
from ...port.empty import VOID, May
from ...port.structures import CachedDataclassMeta
from ._check import Visibility


@dataclass(frozen=True, slots=True)
class AttrFilter(metaclass=CachedDataclassMeta):
    # class AttrFilter(metaclass=CachedDataclassMeta[_FP.Evolve]):
    # class AttrFilter(metaclass=CachedDataclassMeta[_FP.Evolve, "AttrFilter"]):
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

    # AI: this here didn't work very well
    # if TYPE_CHECKING:
    #     __init__: _FP.Init[Self]

    # LATER:
    # TASK: figure out how to parametrize the AttrFilter(...)
    # - coerce the values before __post_init__!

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
    def member(cls, target: object, /) -> TypeIs[Self]:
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
    def protocol(cls, **tkw: _U[_FP.Proto]) -> Self:
        """Extract Protocol or Stubs, public + designated interface dunders"""
        dunders: Iterable[str] = {
            VOID: _AP.DUNDERS,
            None: (),
        }.get(include := tkw.get("include_dunders", VOID), include)  # ty:ignore
        return cls(
            public=True,
            private=False,
            dunder=False,
            include=frozenset((*dunders, *tkw.get("add_include", ()))),
            exclude=frozenset(tkw.get("exclude", ())),
            invert=tkw.get("invert", False),
        )

    @classmethod
    def forge(cls, **tkw: _U[_FP.Call]) -> Self:
        """Public attributes + standard calling/context/iterator dunders"""
        return cls(**_resolve_call(dunders=_AP.CALL, **tkw))

    @classmethod
    def calling(cls, **tkw: _U[_FP.Call]) -> Self:
        """Public attributes + direct invocation dunders (__call__, __getitem__)"""
        return cls(**_resolve_call(dunders=_AP.CALLING, **tkw))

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
            }[filter]
        ).evolve(**tkw)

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
        cls()
        reveal_type(type(cls).__call__)
        return cls(
            public=True,
            private=True,
            dunder=True,
            exclude=frozenset(tkw.get("exclude", ())),
            invert=tkw.get("invert", False),
        )


AttrFilter()  # REMOVE: after tests


def _resolve_call(dunders: Iterable[str], **tkw: _U[_FP.Call]):
    call: _FP.Basic = {
        "include": frozenset((*dunders, *tkw.get("add_include", ()))),
        "exclude": frozenset(tkw.get("exclude", ())),
        "invert": tkw.get("invert", False),
    }
    return call


def _resolve_basic(**tkw: _U[_FP.Basic]):
    basic: _FP.Basic = {
        "include": frozenset(tkw.get("include", ())),
        "exclude": frozenset(tkw.get("exclude", ())),
        "invert": tkw.get("invert", False),
    }
    return basic
