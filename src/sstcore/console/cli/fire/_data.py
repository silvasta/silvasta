"""
...

---
"""

__all__: list[str] = [
    "FireTypes",
    "FireDTO",
    "FireSpec",
]

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, Never, Protocol, Self, Unpack

from typing_extensions import TypedDict

from ....brick import reflect
from ....brick.call.lsp import SigSpec
from ....brick.color.box import Colors
from ....brick.field._sync import SyncField
from ....brick.format import text
from ....brick.reflect import Binding, Visibility
from ....forge.labor import AttrFilter
from ....port._types import Types as _T  # noqa:N814
from ....port.empty import VOID, MayBe
from ....port.primitives import LockedClsMeta
from ....port.structures import MapGate


class FireSpec:
    """Define the Single Data Point of the Inferno"""

    filter: SyncField[AttrFilter, frozenset[str]] = SyncField(
        base=AttrFilter.default(),
        stamp=lambda spec: frozenset(spec.exclude),
        evolve=lambda _spec, base, exclude: (  # AI: why _spec?
            base.evolve(add_exclude=exclude) if exclude else base
        ),
    )

    def __init__(self, **tkw: Unpack[FireTypes.SpecInput]) -> None:
        self.default: FireTypes.DefaultOnEmpty = tkw.get("default", "pick")
        self.safe: bool = tkw.get("safe", False)
        self.exclude: set[str] = set(tkw.get("exclude", ()))
        if (filter := tkw.get("filter")) is not None:
            self.filter = filter

    def prune(self, namespace: _T.NameSpace, /) -> _T.NameSpace:
        """Manipulate NameSpace: Remove Ignores"""
        return {  # IDEA: just do it in-place?
            key: attr
            for key, attr in namespace.items()
            # REMOVE: why "__"??!!! inclue in FILTER
            if key.startswith("__") or self.filter(key)
        }


@dataclass(frozen=True, slots=True)
class FireDTO:
    """Immutable Task Record: callable, identity, doc and binding info"""

    call: Binding.Call
    name: str
    doc: str
    sig: SigSpec
    # IDEA: params:port.primitives.Params (with default values etc)

    def __post_init__(self):
        if not self.doc:
            object.__setattr__(self, "doc", "Write a DocString...")

    @property
    def func(self) -> Callable:
        return self.sig.binding.func(self.call)

    @property
    def binding(self) -> Binding:
        return self.sig.binding

    @property
    def is_runnable(self) -> bool:
        return not bool(len(self.sig.required))

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.func(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.binding}::{self.name}"  # TEST:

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
        return self.binding.bind(self.call, owner)(*args, **kwargs)

    @classmethod
    def create(
        cls, target: Binding.Call, /, *, name: str = "", bind: bool = False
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

    # IDEA: def items()->tuple[str,FireDTO]:...
    # IDEA: def __iter__()->Iterator[tuple[str,FireDTO]]:...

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


class FireTypes(metaclass=LockedClsMeta):
    """Collect and Define the Types for the Infero-Ember-fire.Fire wrapper"""

    type DefaultOnEmpty = Literal["all", "help", "pick", "safe"]

    # TASK: unpack and forward to fire?
    class Input(TypedDict):  # for CLI
        safe: bool

    class _SpecAndMetaInput(Input):
        default: FireTypes.DefaultOnEmpty
        filter: AttrFilter

    class MetaInput(_SpecAndMetaInput, total=False, closed=True):
        prune: bool

    class SpecInput(_SpecAndMetaInput, total=False):
        exclude: Iterable[str]

    class Host(Protocol):
        __name__: str
        spec: FireSpec
