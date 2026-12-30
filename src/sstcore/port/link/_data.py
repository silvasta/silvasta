"""
Define the Shape and Behaviour for the Implementations

- Protocols: PortLinker, Emitter, Reflector
- Doc: snapshot of __doc__ from attribute of source
- Side: Port[Protocol] and Plug[Implementation]

- PortLinkData: Combined Docs of one Attr or Cls
- PortLinkRegistry: Track full PortLink Execution

                           DependencyLevel.sstcore.port.link[0.4:0]
"""

__all__: list[str] = [
    "LinkTypes",
    # storage
    "Doc",
    "PortDoc",
    "PlugDoc",
    "SortedDocs",
    "Side",
    # data
    "PortLinkData",
    "PortLinkStore",
    "PortLinkCollect",
    "LinkRegistry",
    "LinkError",
]


from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum, auto
from functools import partial
from types import MappingProxyType as _FixMap
from typing import NamedTuple, Protocol
from weakref import WeakKeyDictionary, WeakSet

from ..primitives import LockedClsMeta
from ..raising import SstPortError


class LinkError(SstPortError):
    def __init__(
        self,
        message: str,
        *args,
        # TODO: remove all nones, make **tkw
        text: str | None = None,
        attr: str | None = None,
        source: type | None = None,
        **kwargs,
    ):
        self.message: str = message
        self.doc_text: str | None = text
        self.attr: str | None = attr
        self.source: type | None = source
        self.kwargs: dict = kwargs
        super().__init__(*args)


class LinkTypes(metaclass=LockedClsMeta):
    """Collect the PortLink TypeAlias Definitions"""

    type Docs = Sequence[Doc]
    type DocKey = tuple[str, type]
    type DocMap = Mapping[DocKey, Doc]

    type PortDocs = Sequence[PortDoc]
    type PlugDocs = Sequence[PlugDoc]

    type WeakTypeDict = WeakKeyDictionary[type, WeakSet[type]]


class Doc(NamedTuple):
    """Store atomic __doc__ text from attributes mounted to source (owner)"""

    text: str
    attr: str
    source: type

    @property
    def key(self) -> LinkTypes.DocKey:
        return (self.attr, self.source)


class PortDoc(Doc):
    """Keep the Data for Protocols from the Port"""


class PlugDoc(Doc):
    """Keep the Data for Implementations outside Port"""


class SortedDocs(NamedTuple):
    port: LinkTypes.PortDocs
    plug: LinkTypes.PlugDocs
    fail: LinkTypes.Docs

    def port_and_plug(self) -> tuple[list[PortDoc], list[PlugDoc]]:
        return list(self.port), list(self.plug)

    def __str__(self):
        return type(self).__name__

    def __bool__(self) -> bool:
        return len(self.port) != 0 or len(self.plug) != 0 or len(self.fail) != 0

    def __repr__(self):
        port: int = len(self.port)
        plug: int = len(self.plug)
        fail: int = len(self.fail)
        total: int = port + plug + fail
        return f"{self}[{port=}, {plug=}, {fail=}, {total=}]"


class Side(StrEnum):
    """Define Rules for the PortDoc and PlugDoc DTO and provide Access"""

    PORT = auto()
    PLUG = auto()

    @classmethod
    def assess(cls, data: Doc, /) -> Side:
        """Get the corresponding Policy type"""
        match data:
            case PortDoc():
                return cls.PORT
            case PlugDoc():
                return cls.PLUG
        raise ValueError(f"{cls} got invalid side: {data}")

    @property
    def ctor(self) -> type[PortDoc | PlugDoc]:
        """Get the corresponding Doc class"""
        match self:
            case self.PORT:
                return PortDoc
            case self.PLUG:
                return PlugDoc

    def validate(self, data: Doc, /) -> bool:
        """Check if Doc is valid for selected Policy"""
        match self:
            case self.PORT:
                if not isinstance(data, PortDoc):
                    return False
                return issubclass(data.source, Protocol)
            case self.PLUG:
                if not isinstance(data, PlugDoc):
                    return False
                return not issubclass(data.source, Protocol)

    @classmethod
    def sort(cls, docs: LinkTypes.Docs, /) -> SortedDocs:
        # TODO: this as property of SortedDocs, absorbing the method, ensuring it is sorted, like it is named...
        port: LinkTypes.PortDocs = []
        plug: LinkTypes.PlugDocs = []
        fail: LinkTypes.Docs = []
        for doc in docs:
            match doc:
                case PortDoc():
                    port.append(doc)
                case PlugDoc():
                    plug.append(doc)
                case _:
                    fail.append(doc)
        return SortedDocs(port, plug, fail)


#  LINE: -- Link Data -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PortLinkData:
    """Store portlink docs, keep insertion order, unique by (attr, source)"""

    __slots__ = ("data",)

    data: Mapping[LinkTypes.DocKey, Doc]

    def __iter__(self) -> Iterator[Doc]:
        return iter(self.data.values())

    def __len__(self) -> int:
        return len(self.data)

    def __contains__(self, item: object) -> bool:
        match item:
            case Doc() as doc:
                return doc.key in self.data
            case (str() as attr, type() as source):
                return (attr, source) in self.data
            case type() as source:
                return any(doc.source is source for doc in self)
            case str() as attr:
                return any(doc.attr == attr for doc in self)
            case _:
                return False

    def __getitem__(self, access: str | type | LinkTypes.DocKey) -> list[Doc]:
        """Centralized and Error free access to key columns"""
        match access:
            case str() as attr:
                return [doc for doc in self if doc.attr == attr]
            case type() as source:
                return [doc for doc in self if doc.source is source]
            case (str() as attr, type() as source):
                return [doc] if (doc := self.data.get((attr, source))) else []
            case _:
                return []

    def __str__(self) -> str:
        return f"{type(self).__name__}[{len(self)}]"

    def __repr__(self) -> str:
        return f"{self}[{self.attrs}][{self.sources}]({self.data})"

    @property
    def attrs(self) -> frozenset[str]:
        """Get a unique set of all tracked attributes"""
        return frozenset(doc.attr for doc in self)

    @property
    def sources(self) -> frozenset[type]:
        """Get a unique set of all tracked attributes"""
        return frozenset(doc.source for doc in self)


class PortLinkStore(PortLinkData):
    """Unmutable Link Mapping for Storing the Docs"""

    __slots__ = ()

    def __init__(self, data: LinkTypes.Docs | LinkTypes.DocMap = ()):
        match data:
            case Mapping() as mapping:
                self.data: _FixMap[LinkTypes.DocKey, Doc] = _FixMap(mapping)  # ty:ignore
            case Sequence() as sequence:
                self.data: _FixMap[LinkTypes.DocKey, Doc] = _FixMap(
                    mapping={doc.key: doc for doc in sequence}
                )

    def edit(self) -> PortLinkCollect:
        """Spawn mutable BaseLinks pre-filled with this data"""
        return PortLinkCollect(self.data)


class PortLinkCollect(PortLinkData):
    """Mutable Link Mapping for Collecting the Docs"""

    __slots__ = ()

    def __init__(self, data: LinkTypes.Docs | LinkTypes.DocMap = ()):
        self.data: dict[LinkTypes.DocKey, Doc] = {}  # ty:ignore
        self.fill(data)

    def absorb(self, data: PortLinkData, /):
        for doc in data:
            self.fill(doc)

    def fill(self, data: Doc | LinkTypes.Docs | LinkTypes.DocMap, /):
        """Add new Doc Mapping entries if they are not already covered"""
        # IDEA: return True, or 1/count for added? where to measure?
        # - raise in __setitem__?? len(before)+len(data)==len(after)??
        match data:
            case Doc() as doc:
                self[doc.key] = doc
            case Mapping():
                for key, value in data.items():
                    self[key] = value
            case Sequence():
                for doc in data:
                    self[doc.key] = doc

    def __setitem__(self, access: LinkTypes.DocKey, value: Doc):
        """Simple Error free write access"""
        if not value.text:  # TODO: special error to easily filter at catch
            raise LinkError(f"Reject Empty Doc! {access=}, {value=}")
        if access not in self.data:
            self.data[access] = value

    def save(self) -> PortLinkStore:
        """Freeze the current state and return the read-only BaseLinkDocs"""
        return PortLinkStore(self.data)


#  LINE: -- Global Type Tracking -- -- - -- -- - -- -- - -- -- - -- -- - -- --

_weak_dict_field = partial(
    field, default_factory=WeakKeyDictionary, init=False, repr=False
)


@dataclass(slots=True)
class LinkRegistry:
    """
    Weak M:N topological index of (Protocol <-> Implementation) links

    - _by_port: Map Protocol -> WeakSet of Implementation
    - _by_plug: Map Implementation -> WeakSet of Protocol

    - ports/plugs: return tuple to avoid GC removes provided types

    """

    _by_port: LinkTypes.WeakTypeDict = _weak_dict_field()
    _by_plug: LinkTypes.WeakTypeDict = _weak_dict_field()

    def register(self, port: type, plug: type) -> None:
        """Record a direct @portlink(port) application on plug"""
        if port not in self._by_port:
            self._by_port[port] = WeakSet()
        self._by_port[port].add(plug)

        if plug not in self._by_plug:
            self._by_plug[plug] = WeakSet()
        self._by_plug[plug].add(port)

    def ports(self) -> tuple[type, ...]:
        """All currently alive Protocols that have at least one implementation"""
        return tuple(p for p, plugs in self._by_port.items() if len(plugs) > 0)

    def plugs(self) -> tuple[type, ...]:
        """All currently alive decorated Implementation classes"""
        return tuple(c for c, ports in self._by_plug.items() if len(ports) > 0)

    def links(self) -> Iterator[tuple[type, type]]:
        """Yield all active (port, plug) pairs"""
        for port, plugs in list(self._by_port.items()):
            for plug in tuple(plugs):
                yield (port, plug)

    def plugs_of(self, port: type) -> tuple[type, ...]:
        """Return all Implementations linked to specific Protocol"""
        plugs: WeakSet[type] | None = self._by_port.get(port)
        return tuple(plugs) if plugs is not None else ()

    def __getitem__(self, cls: type) -> tuple[type, ...]:
        result: list[type] = []
        if (plug := self._by_plug.get(cls)) is not None:
            result.extend(list(plug))
        if (port := self._by_port.get(cls)) is not None:
            result.extend(list(port))
        return tuple(result)

    def ports_of(self, plug: type) -> tuple[type, ...]:
        """Return all Protocols linked to specific Implementation"""
        ports: WeakSet[type] | None = self._by_plug.get(plug)
        return tuple(ports) if ports is not None else ()

    def __str__(self):
        return f"{type(self).__name__}[{self.stats()}]"

    def stats(self) -> dict[str, int]:  # TODO: TypedDict return
        return {
            "ports": len(self.ports()),
            "plugs": len(self.plugs()),
            "links": sum(len(plugs) for plugs in self._by_port.values()),
        }


#  LINE: -- Idea for Later - Generalize WeakRegistry -- -- - -- -- - -- -- - -- -- - -- -- - -- --


_weak_map = partial(
    field, default_factory=WeakKeyDictionary, init=False, repr=False
)


@dataclass(slots=True)
class _WeakBiMap[K: type, V: type]:
    """GC-safe M:N bidirectional index between two weak-referenceable types."""

    _forward: WeakKeyDictionary[K, WeakSet[V]] = _weak_map()
    _reverse: WeakKeyDictionary[V, WeakSet[K]] = _weak_map()

    def link(self, left: K, right: V) -> None:
        self._forward.setdefault(left, WeakSet()).add(right)
        self._reverse.setdefault(right, WeakSet()).add(left)

    def lefts(self) -> tuple[K, ...]:
        return tuple(k for k, vs in self._forward.items() if vs)

    def rights(self) -> tuple[V, ...]:
        return tuple(v for v, ks in self._reverse.items() if ks)

    def rights_of(self, left: K) -> tuple[V, ...]:
        vs = self._forward.get(left)
        return tuple(vs) if vs is not None else ()

    def lefts_of(self, right: V) -> tuple[K, ...]:
        ks = self._reverse.get(right)
        return tuple(ks) if ks is not None else ()

    def pairs(self) -> Iterator[tuple[K, V]]:
        for left, rights in list(self._forward.items()):
            for right in tuple(rights):
                yield (left, right)
