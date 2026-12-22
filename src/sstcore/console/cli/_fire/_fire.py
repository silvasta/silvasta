"""
...

---
"""

__all__: list[str] = [
    "FireSpec",
    "FireDTO",
    "FireGate",
    "FireTag",
    "FireTypes",
]

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, Never, Protocol, Self, Unpack
from weakref import WeakSet

from typing_extensions import TypedDict

from ....brick import reflect
from ....brick.call.lsp import SigSpec
from ....brick.color.box import Colors
from ....brick.field._sync import SyncField
from ....brick.format import text
from ....forge.labor import AttrFilter
from ....port._types import Types as _T  # noqa:N814  # noqa:N814
from ....port.annotate import Visibility
from ....port.empty import VOID, MayBe
from ....port.inspecting import Binding
from ....port.inspecting import InspectParams as _IP  # noqa:N814  # noqa:N814
from ....port.primitives import LockedClsMeta
from ....port.structures import MapGate


class FireSpec:
    """Define the Single Data Point of the Inferno"""

    filter: SyncField[AttrFilter, frozenset[str]] = SyncField(
        base=AttrFilter.default(),
        stamp=lambda spec: frozenset(spec.exclude),
        evolve=lambda _spec, base, exclude: (
            base.evolve(add_exclude=exclude) if exclude else base
        ),
    )

    def __init__(self, **tkw: Unpack[FireTypes.SpecInput]):
        self.default: FireTypes.DefaultOnEmpty = tkw.get("default", "pick")
        self.safe: bool = tkw.get("safe", False)
        self.exclude: set[str] = set(tkw.get("exclude", ()))
        self._base_filter: AttrFilter | None = tkw.get("filter")
        if self._base_filter is not None:
            self.filter: AttrFilter = self._base_filter

    def evolve(self, **tkw: Unpack[FireTypes.SpecInput]) -> Self:
        """Create an isolated copy with subclass overrides merged in."""
        merged_exclude: set[str] = set(self.exclude)
        if extra := tkw.get("exclude"):
            merged_exclude.update(extra)

        params: FireTypes.SpecInput = {
            "default": tkw.get("default", self.default),
            "safe": tkw.get("safe", self.safe),
            "exclude": merged_exclude,
        }
        base_filter: AttrFilter | None = tkw.get("filter", self._base_filter)
        if base_filter is not None:
            params["filter"] = base_filter
        return type(self)(**params)

    def prune(self, namespace: _T.NameSpace, /) -> _T.NameSpace:
        """Strip excluded attributes and keep dunders and private internals"""
        return self.filter.showing(
            Visibility.DUNDER | Visibility.PRIVATE
        ).mapped(namespace)


@dataclass(frozen=True, slots=True)
class FireDTO:
    """Immutable Task Record: callable, identity, doc and binding info"""

    call: _IP.Bindable
    name: str
    doc: str
    sig: SigSpec

    def __post_init__(self):
        if not self.doc:
            object.__setattr__(self, "doc", "Write a DocString...")

    @property
    def func(self) -> Callable:
        return reflect.sig.unwrap(self.call)

    @property
    def binding(self) -> Binding:
        return self.sig.binding

    @property
    def is_runnable(self) -> bool:
        return not bool(len(self.sig.required))

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.func(*args, **kwargs)

    def __str__(self) -> str:
        return f"{type(self).__name__}[{self.binding.name}::{self.name}]"

    def __rich__(self) -> str:
        name: str = Colors()(self.name, self.binding.color)
        return f"{name} - {self.doc}"

    def label(self, maxlen: int = 63) -> str:
        """Trim the doc depending on length of name"""
        title: str = self.doc.splitlines()[0]
        doc: str = text.ansi.truncate(title, width=maxlen - len(self.name))
        return f"{self.name} - {doc}"

    def invoke(self, owner: Any, /, *args, **kwargs) -> Any:
        """Bind (if needed) to Owner and Execute"""
        return reflect.sig.bind(self.call, owner)(*args, **kwargs)

    @classmethod
    def create(
        cls, target: _IP.Bindable, /, *, name: str = "", bind: bool = False
    ) -> Self:
        return cls(
            call=target,
            name=name or reflect.funcname(target),
            doc=reflect.attr.doc(target),
            sig=SigSpec.detect(target, bind_to_self=bind),
        )


class FireGate(MapGate[str, FireDTO]):
    """Registry gate enforcing public visibility, spec filtering, and uniqueness."""

    def __init__(self, owner: FireTypes.Host) -> None:
        self.owner: FireTypes.Host = owner
        super().__init__()

    @property
    def host(self) -> str:
        return self.owner.__name__

    def __merging__(self, lock: str, data: MayBe[FireDTO] = VOID, /) -> Never:
        """Subhook overwrite: Handle access on existing Entry"""
        raise ValueError(f"Ex: {{{lock!r}: {data!r}}} on {self.owner.__name__}")

    def locksmith(self, key: Any) -> str:
        """Subhook overwrite: Handle raw_key -> key"""
        name: str = key if isinstance(key, str) else reflect.funcname(key)
        if Visibility.classify(name) is not Visibility.PUBLIC:
            raise ValueError(f"Task name must be public: {name!r}")
        if not self.owner.spec.filter(name):
            raise ValueError(f"Task {name!r} excluded by {self.host}.spec")
        return name

    def refine(self, value: Any) -> FireDTO:  # CHECK: when needed?
        return value if isinstance(value, FireDTO) else FireDTO.create(value)


class FireTag:
    """Reusable WeakSet-backed decorator tagger (zero setattr pollution)"""

    def __init__(self) -> None:
        self._marked: WeakSet[Any] = WeakSet()

    def __call__[T](self, target: T, /) -> T:
        self._marked.add(reflect.sig.unwrap(target))
        return target

    def __repr__(self):
        _m = "\n".join(f"{reflect.objname(m)}::{m}" for m in self._marked)
        return f"{type(self).__name__}[{f'\n{_m}\n' if _m else '...'}]"

    def __contains__(self, target: object, /) -> bool:
        try:
            return reflect.sig.unwrap(target) in self._marked
        except TypeError, ValueError:
            return False

    def collect(self, namespace: _T.NameSpace, /) -> set[str]:
        return {name for name, attr in namespace.items() if attr in self}


class FireTypes(metaclass=LockedClsMeta):
    """Collect and Define the Types for the Infero-Ember-fire.Fire wrapper"""

    type DefaultOnEmpty = Literal["all", "help", "pick", "safe"]

    class CliInput(TypedDict, total=False):
        safe: bool

    class _SpecAndMetaInput(CliInput, total=False):
        default: FireTypes.DefaultOnEmpty
        filter: AttrFilter
        exclude: Iterable[str]

    class MetaInput(_SpecAndMetaInput, total=False, closed=True):
        prune: bool

    class SpecInput(_SpecAndMetaInput, total=False): ...

    class Host(Protocol):
        __name__: str
        spec: FireSpec
