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
from dataclasses import dataclass, replace
from typing import Any, ClassVar, Self, TypeIs
from typing import Unpack as _U  # noqa:N814

from ...port.annoting import AnnotationInputs as _AI  # noqa:N814
from ...port.annoting import AnnotationPresets as _AP  # noqa:N814
from ...port.annoting import FilterParams as _FP  # noqa:N814
from ...port.annoting import Visibility
from ...port.empty import VOID, May
from ...port.link import portlink
from ...port.structures import (
    CachedDataclassMeta,
    TypedKwargs,
    computed_dataclass_field,
)


@portlink(_FP.MetaCall)
class CachedDataclassFilterMeta(CachedDataclassMeta, type):
    """Derive to Type the Constructor and add Coercion"""

    def __call__[C: Any](cls: type[C], /, **ckw: _U[_FP.Create]) -> C:
        return super().__call__(**ckw)


@dataclass(frozen=True, slots=True, kw_only=True)
class AttrFilter(metaclass=CachedDataclassFilterMeta):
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
    mask: Visibility = computed_dataclass_field()

    COERCERS: ClassVar[Mapping[str, Callable]] = {
        "include": frozenset,
        "exclude": frozenset,
    }

    def __post_init__(self) -> None:
        """Coerce incoming Iterables to frozenset and build Mask"""
        _mask = Visibility.combine(self.public, self.private, self.dunder)
        object.__setattr__(self, "mask", _mask)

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
        """Predicate check: True for Keep Attribute"""
        return (
            name not in self.exclude
            and (
                name in self.include
                or bool(self.mask & Visibility.classify(name))
            )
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
    def masked(cls, visibility: _AI.Vis, /, **tkw: _U[_FP.Basic]) -> Self:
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
        dunders: Iterable[str] = tkw.pop("include_dunders", _AP.DUNDERS) or ()
        return cls._preset(dunders, **TypedKwargs(_FP.Call).cast(tkw))

    @classmethod
    def _preset(cls, dunders: Iterable[str], /, **tkw: _U[_FP.Call]) -> Self:
        all_dunders: Iterable[str] = (*dunders, *tkw.pop("add_include", ()))
        return cls(include=all_dunders, **TypedKwargs(_FP.Empty).cast(tkw))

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
        match filter:
            case cls():
                base: Self = filter
            case _ if filter is VOID:
                base: Self = cls.default()
            case _:
                base: Self = cls.empty()

        return base.evolve(**tkw) if tkw else base
