"""
Inspect arbitrary objects and safely pull out specific attributes

- Extract Type Information from Protocols and Classes for Stub Generation
- Execute functional stack together with Class Builder and Meta Constructors

                         DependencyLevel.sstcore.brick.reflect[1.1]
"""  # MOVE: latest when CachedDataclassMeta arrives in forge.engine

__all__: list[str] = [
    "AttrFilter",
]

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, ClassVar, Self, TypeIs
from typing import Unpack as _U  # noqa:N814

from ...brick.reflect import Visibility
from ...brick.reflect._typehint import confirm as confirm_tkw
from ...port.annotate import AnnotationPresets as _AP  # noqa:N814
from ...port.annotate import FilterParams as _FP  # noqa:N814
from ...port.empty import VOID, May, MayNot
from ...port.link import portlink
from ...port.structures import CachedDataclassMeta

type Vis = Visibility | int  # LATER: when Visibility -> port: Vis -> _FP


@portlink(_FP.MetaCall)
class CachedDataclassFilter(CachedDataclassMeta, type):
    """Derive to Type the Constructor and add Coercion"""

    def __call__[C: Any](cls: type[C], /, **ckw: _U[_FP.Create]) -> C:
        return super().__call__(**ckw)

    def coerce(cls, name: str, value: Any, /) -> Any:
        return frozenset(value) if name in ("include", "exclude") else value


def _show_signature(ide_view: type[AttrFilter]):  # REMOVE: after test
    from typing import reveal_type

    reveal_type(ide_view())
    reveal_type(ide_view.__call__)
    reveal_type(type(ide_view).__call__)
    AttrFilter()


@dataclass(frozen=True, slots=True, kw_only=True)
class AttrFilter(metaclass=CachedDataclassFilter):
    """
    Immutable Flyweight-cached Attribute Acceptance Filter

    - Deduplicat Instances globally from CachedDataclassMeta
    - Cache Constructor or Evolver with equivalent parameters
    - Resolve repeated calls to the same instance in memory

    """

    public: bool = True
    private: bool = False
    dunder: bool = False
    include: frozenset[str] = frozenset()
    exclude: frozenset[str] = frozenset()
    invert: bool = False
    mask: Visibility = field(init=False, repr=False, compare=False)

    COERCERS: ClassVar[Mapping[str, Callable]] = {
        # AI: frozenset is cheap and filters are cached
        "include": frozenset,
        "exclude": frozenset,
    }

    def __post_init__(self) -> None:
        """Coerce incoming Iterables to frozenset and build Mask"""
        object.__setattr__(self, "mask", Visibility.combine(*self._flags))

    @classmethod
    def coerce(cls, name: str, value: Any, /) -> Any:
        return fn(value) if (fn := cls.COERCERS.get(name)) else value

    @classmethod
    def member(cls, target: object, /) -> TypeIs[Self]:
        """Is the Target an Instance of the Cls?"""
        return isinstance(target, cls)

    @property
    def _flags(self) -> tuple[bool, bool, bool]:
        return self.public, self.private, self.dunder

    def __call__(self, name: str, /) -> bool:
        # AI_TASK: any good idea how to do this without messing something up?
        """Dispatch Single or Multi Tasks"""
        raise NotImplementedError

    def multi(self, *names: str) -> Iterator[bool]:
        for name in names:
            yield self.single(name)

    def single(self, name: str, /) -> bool:
        """Predicate check: True for Keep Attribute"""
        if name in self.exclude:
            hit = False
        elif name in self.include:
            hit = True
        else:
            hit = bool(self.mask & Visibility.classify(name))
        return hit ^ self.invert

    def _single2_backup(self, name: str, /) -> bool:
        """Predicate check: True for Keep Attribute"""
        hit: bool = (
            (name not in self.exclude)
            and (name in self.include)
            or (bool(self.mask & Visibility.classify(name)))
        )
        return hit ^ self.invert

    def _single2(self, name: str, /) -> bool:
        """Predicate check: True for Keep Attribute"""
        hit: bool = (
            name not in self.exclude
            and name in self.include
            or bool(self.mask & Visibility.classify(name))
        )
        return hit ^ self.invert

    # AI: this looks absolutely the best. short, clear, is it correct?
    def _single1(self, name: str, /) -> bool:
        """Predicate check: True for Keep Attribute"""
        return (
            name not in self.exclude
            and name in self.include
            or bool(self.mask & Visibility.classify(name))
        ) ^ self.invert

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
    def masked(cls, visibility: Vis, /, **tkw: _U[_FP.Basic]) -> Self:
        """Construct an AttrFilter directly from a Visibility bitmask"""
        vis: Visibility = Visibility.resolve(visibility)
        return cls(
            public=bool(vis & Visibility.PUBLIC),
            private=bool(vis & Visibility.PRIVATE),
            dunder=bool(vis & Visibility.DUNDER),
            **tkw,
        )

    @classmethod
    def default(cls, **tkw: _U[_FP.Basic]) -> Self:
        """Public attributes only"""
        return cls(**tkw)

    @classmethod
    def empty(cls, **tkw: _U[_FP.Empty]) -> Self:
        """Include everything except an explicit blacklist"""
        return cls(public=True, private=True, dunder=True, **tkw)

    @classmethod
    def protocol(cls, **tkw: _U[_FP.Proto]) -> Self:
        """Extract Protocol or Stubs, public + designated interface dunders"""
        include: MayNot[Iterable[str]] = tkw.pop("include_dunders", _AP.DUNDERS)
        dunders: Iterable[str] = () if include is None else include
        return cls._preset(dunders, **confirm_tkw(_FP.Call, **tkw))

    @classmethod
    def _preset(cls, dunders: Iterable[str], /, **tkw: _U[_FP.Call]) -> Self:
        add_include: Iterable[str] = tkw.pop("add_include", ())
        all_dunders: Iterable[str] = (*dunders, *add_include)
        return cls(include=all_dunders, **confirm_tkw(_FP.Empty, **tkw))

    @classmethod
    def forge(cls, **tkw: _U[_FP.Call]) -> Self:
        """Public attributes + standard calling/context/iterator dunders"""
        return cls._preset(_AP.CALL, **tkw)

    @classmethod
    def calling(cls, **tkw: _U[_FP.Call]) -> Self:
        """Public attrs and direct invocation dunder: __call__, __getitem__"""
        return cls._preset(_AP.CALLING, **tkw)

    @classmethod
    def resolve(cls, filter: May[Self] = VOID, /, **tkw: _U[_FP.Delta]) -> Self:
        """Resolve AttrFilter-VOID-None into an active AttrFilter"""
        return (
            filter
            if cls.member(filter)
            else {
                VOID: cls.default(),
                None: cls.empty(),
            }[filter]
        ).evolve(**tkw)
