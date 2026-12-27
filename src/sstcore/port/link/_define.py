"""
Define the Shape and Behaviour for the Implementations

- Protocols: PortLinker, Emitter, Reflector
- Doc: snapshot of __doc__ from attribute of source
- Side: Port[Protocol] and Plug[Implementation]

- PortLinkData: Combined Docs of one Attr or Cls
- PortLinkRegistry: Track full PortLink Execution

                           DependencyLevel.sstcore.port.link[0.4:1]
"""

__all__: list[str] = [
    "PortLinker",
    "PortPrinter",
    "PortEmit",
    # operate
    "Reflecting",
    "Detecting",
    "Collecting",
    "Projecting",
    "Redacting",
    "DocMerging",
    "DunderStore",
    # config
    "LinkSupport",
    "LinkConfiguring",
    "RenderTheme",
    "DefaultTheme",
    "LinkInputs",
    # raise
    "LinkRaiser",
    "LinkError",
]


from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Protocol

from typing_extensions import TypedDict

from ..empty import MayNot
from ..primitives import Args, CliChannel, LockedClsMeta, PresetMeta, RaiserMeta
from ..raising import SstPortError
from ._data import LinkRegistry, PortLinkCollect, SortedDocs
from ._data import LinkTypes as _LT  # noqa:N814


class PortLinker[C, P](Protocol):
    def __call__(self, cls: type[C & P]) -> type[C]:  # ty:ignore (type intersection)
        """Accept class C iff C implements P and return C unchanged"""


#  LINE: -- Reflecting Pipeline -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class Reflecting(Protocol):
    def __call__(self, target: Any, attr: str, /) -> Any:
        """Extract the attribute value from the target"""

    @property
    def detector(self) -> Detecting: ...

    @property
    def collector(self) -> Collecting: ...

    @property
    def projector(self) -> Projecting: ...

    @property
    def redactor(self) -> Redacting: ...


class Detecting(Protocol):
    def __call__(self, target: Any, attr: str, /) -> Any:
        """Extract the attribute value from the target"""


class Projecting(Protocol):
    def __call__(self, target: Any, value: Any, /, attr: str) -> str:
        """Attach the new attribute value into the target"""


class Collecting(Protocol):
    def __call__(self, port: type, plug: type, attr: str, /) -> PortLinkCollect:
        """Harvest data in both sides MRO pipeline"""


class Redacting(Protocol):
    def __call__(self, docs: _LT.Docs, /) -> str:
        """Govern the formatting Process"""


class DocMerging(Protocol):
    def __call__(self, port: _LT.PortDocs, plug: _LT.PlugDocs) -> list[str]:
        """Format and Render Protocol and Implementation Docs"""


class DunderStore(Protocol):
    def __init__(self, dunders: Iterable[str] = ()): ...
    def __call__(self, name: str, /, *args, **kwargs) -> str | None:
        """Provide the Dunder if Name matches the Condition"""


#  LINE: -- Emitting Pipeline -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PortEmit[**P](Protocol):
    def __call__(self, *args, sender: Any = None, **kwargs) -> None:
        """Define the message structure of port internal events"""


class PortPrinter(Protocol):
    def __call__(self, *args, **kwargs): ...
    def line(self, *targets, color): ...
    def panel(self, content, /, title=None, color="cyan"): ...
    def table(
        self,
        target: dict,
        show_key_type: bool = False,
        show_value_type: bool = True,
        /,
        color: str = "green",
    ) -> None: ...
    def show_sort_result(self, docs: SortedDocs, level=2): ...
    def overview(self, portlink: Any, registry: LinkRegistry, /): ...


#  LINE: -- Config -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class LinkSupport(Protocol):
    """Tap: The Parts needed for operators"""

    @property
    def emit(self) -> PortEmit: ...
    @property
    def printer(self) -> PortPrinter: ...
    @property
    def merge(self) -> DocMerging: ...
    @property
    def dunders(self) -> frozenset[str]: ...
    def watches(self, target: Any, /) -> bool: ...
    def show_result(self, docs: SortedDocs, /): ...


class RenderTheme(TypedDict, total=False):
    """Sub-config for Redactor/Printer panel colors."""

    stat: str
    fail: str
    port: str
    plug: str


@dataclass(slots=True)
class DefaultTheme:  # TODO: Spec? use Tuple!
    stat: str = "cyan"
    fail: str = "orange_red1"
    port: str = "purple"
    plug: str = "green"

    def __str__(self):
        return f"({Args.slots(self):b})"


class LinkConfiguring(Protocol):
    """LinkConfig: The Parts needed for helpers"""

    @property
    def flag_channel(self) -> CliChannel: ...
    @property
    def use_loguru(self) -> MayNot[bool]: ...
    @property
    def use_rich(self) -> MayNot[bool]: ...


class LinkInputs(metaclass=LockedClsMeta):
    """Define the progressive TypedKwargs for the Link"""

    class _Scoped(TypedDict, total=False):
        sender: Any
        scope: Any

    class _Frames(TypedDict, total=False):
        skip_internal: bool
        skip_frozen: bool
        reverse: bool
        depth: int

    #  LINE: -- Closed -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class FormatFrame(_Frames, total=False, closed=True): ...

    class Frames(_Frames, _Scoped, total=False, closed=True):
        limit: int

    class Evolve(TypedDict, total=False, closed=True):
        """replace / Tap.configure / Tap.evolve. No sentinels."""

        merge: DocMerging
        flag_channel: CliChannel
        meta_channel: CliChannel
        theme: DefaultTheme
        dunders: frozenset[str]
        apply_merge: bool
        trace_init: bool
        use_rich: bool
        use_loguru: bool
        use_printer: bool
        report: int

    class Config(TypedDict, total=False, closed=True):  # NEXT: update!
        env_var: str
        toggle: Iterable[str]
        trace_init: bool | None
        use_loguru: bool | None
        report: int
        theme: RenderTheme
        merge: DocMerging
        dunders: frozenset[str]


#  LINE: -- Raiser: todo -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class LinkRaiser(metaclass=RaiserMeta):
    """Fast V2 Raiser for port.link operations."""


class LinkPresets(metaclass=PresetMeta):  # MOVE: back to link
    DUNDERS: set[str] = {
        "__doc__",
        "__func__",
        "__portlinks__",
    }
    REFLECT: set[str] = {"detect", "collect", "project", "redact"}
    INIT: list[str] = ["__post_init__", "__init__"]

    # RENAME: config flags
    META_FLAGS = ("log", "report", "init", "rich", "printer", "merge")
    LINK_FLAGS = ("link", "port.link")


class LinkError(SstPortError):
    def __init__(
        self,
        message: str,
        *args,
        # TODO: remove all nones, make **tkw
        text: str | None = None,
        attr: str | None = None,
        source: type | None = None,
        **kwargs: Any,
    ):
        self.message: str = message
        self.doc_text: str | None = text
        self.attr: str | None = attr
        self.source: type | None = source
        self.kwargs: dict = kwargs
        super().__init__(*args)
