"""
...

---
"""

__all__: list[str] = [
    "FireTypes",
    "TaskDTO",
    "FireSpec",
]

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, Self, Unpack

from typing_extensions import TypedDict

from ....brick import reflect
from ....brick.call.lsp import SigSpec
from ....brick.color.box import Colors
from ....brick.field._sync import SyncField
from ....brick.format import text
from ....brick.reflect import AttrFilter, Binding
from ....port.primitives import LockedClsMeta


class FireTypes(metaclass=LockedClsMeta):
    """Collect and Define the Types for Paths"""

    type TaskData = dict[str, TaskDTO]
    type DefaultOnEmpty = Literal["all", "help", "pick", "safe"]

    class Input(TypedDict):  # IDEA: unpack and forward to fire?
        safe: bool

    class ClsInput(TypedDict, total=False):
        default: FireTypes.DefaultOnEmpty
        safe: bool
        filter: AttrFilter

    class SpecInput(ClsInput, total=False):
        exclude: Iterable[str]


class FireSpec:
    """Define the Single Data Point of the Pipeline"""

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
            self.filter: AttrFilter = filter


@dataclass(frozen=True, slots=True)
class TaskDTO:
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
