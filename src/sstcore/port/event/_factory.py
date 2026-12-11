"""
Define the Shape of the DTO Factory

                          DependencyLevel.sstcore.port.event[0.7:2]
"""

__all__: list[str] = [
    "EventSigs",
    "EventBaseFactory",
    "EventViewFactory",
    "EventDtoFactory",
    "EventFactory",
    "EventRenderer",
]

from typing import Protocol
from typing import Unpack as _U  # noqa: N814

from .._types import _RichConsolable, _RichView
from ..color import ColorArg
from ..primitives import LockedClsMeta
from ._dto import (
    CliDTO,
    EventDTO,
    LineDTO,
    LogDTO,
    MarkdownDTO,
    PanelDTO,
    TableDTO,
)
from ._param import Boxes
from ._param import EventParams as _EP  # noqa:N814
from ._param import EventTypes as _ET  # noqa:N814


class EventSigs(metaclass=LockedClsMeta):
    """Define Callable Protocols for DtoFactory, Producers and Printer"""

    class Log(Protocol):
        def __call__(self, message, /, **tkw: _U[_EP.Log]) -> LogDTO: ...

    class Cli(Protocol):
        def __call__(self, *content, **tkw: _U[_EP.Cli]) -> CliDTO: ...

    class Panel(Protocol):
        def __call__(self, *content, **tkw: _U[_EP.Panel]) -> PanelDTO: ...

    class Markdown(Protocol):
        def __call__(
            self, content, /, **tkw: _U[_EP.Markdown]
        ) -> MarkdownDTO: ...

    class Line(Protocol):
        def __call__(self, *content, **tkw: _U[_EP.Line]) -> LineDTO: ...

        def len(
            self, name: str, /, *content, **tkw: _U[_EP.Banner]
        ) -> LineDTO: ...

    class Table(Protocol):
        def __call__(
            self, content: _ET.Matrix, /, **tkw: _U[_EP.Table]
        ) -> TableDTO: ...

        def matrix(
            self, matrix: _ET.Matrix, /, **tkw: _U[_EP.Panel]
        ) -> TableDTO: ...

        def rows(self, rows: _ET.Rows, /, **tkw: _U[_EP.Rows]) -> TableDTO: ...

        def cols(self, cols: _ET.Cols, /, **tkw: _U[_EP.Cols]) -> TableDTO: ...

        def records(
            self, records: _ET.Records, /, **tkw: _U[_EP.Record]
        ) -> TableDTO: ...

        def map(self, mapping: _ET.Map, /, **tkw: _U[_EP.Map]) -> TableDTO: ...

    class Box(Protocol):
        def __call__(
            self,
            *content,
            box: Boxes = Boxes.OPEN,
            **tkw: _U[_EP.Box],
        ) -> PanelDTO: ...

        def mini(
            self,
            *content,
            mode: _ET.BoxMode = "both",
            **tkw: _U[_EP.Box],
        ) -> PanelDTO: ...

    class Header(Protocol):
        def __call__(
            self, title: str, /, *content, **tkw: _U[_EP.Header]
        ) -> PanelDTO: ...

    class Status(Protocol):
        def __call__(
            self, title: str, /, *content, **tkw: _U[_EP.Status]
        ) -> PanelDTO: ...

    class _Dip(Protocol):
        def __call__(
            self,
            head: str,
            text: str,
            /,
            *content,
            **tkw: _U[_EP.Status],
        ) -> PanelDTO: ...

    class Dip(Protocol):
        def __call__(
            self,
            head: str,
            text: str,
            /,
            *content,
            color: ColorArg = ...,
            **tkw: _U[_EP.Status],
        ) -> PanelDTO: ...

        @property
        def azure(self) -> EventSigs._Dip: ...
        @property
        def green(self) -> EventSigs._Dip: ...
        @property
        def yellow(self) -> EventSigs._Dip: ...
        @property
        def red(self) -> EventSigs._Dip: ...
        @property
        def purple(self) -> EventSigs._Dip: ...


class EventBaseFactory(Protocol):
    """Define the Producers that Deliver the DTOs"""

    @property
    def panel(self) -> EventSigs.Panel: ...
    @property
    def md(self) -> EventSigs.Markdown: ...
    @property
    def line(self) -> EventSigs.Line: ...
    @property
    def table(self) -> EventSigs.Table: ...


class EventViewFactory(EventBaseFactory, Protocol):
    """Define the Producers that Deliver the DTOs"""

    @property
    def box(self) -> EventSigs.Box: ...
    @property
    def header(self) -> EventSigs.Header: ...
    @property
    def dip(self) -> EventSigs.Dip: ...


class EventDtoFactory(EventBaseFactory, Protocol):
    """Combine Producer for all DTO"""

    @property
    def log(self) -> EventSigs.Log: ...
    @property
    def cli(self) -> EventSigs.Cli: ...


class EventFactory(EventDtoFactory, EventViewFactory, Protocol):
    """Combine All"""


class EventRenderer(Protocol):
    """Contract for DtoRenderHub"""

    def __call__(
        self, target: EventDTO, /
    ) -> _RichView | _RichConsolable | str: ...
