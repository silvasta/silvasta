"""
Interactive PrintFunctors mounted on PrinterLayouts.

-
"""  # TODO:

__all__: list[str] = [
    "PrintFunctor",
    "LinePrintFunctor",
    "BoxPrintFunctor",
    "TablePrintFunctor",
    "HeaderPrintFunctor",
    "DipPrintFunctor",
]

from typing import Any, Self
from typing import Unpack as _U  # noqa:N814

from ...forge.func import SafeFunctor
from ...forge.view.factory._table import TableViewDTO
from ...port import functorial
from ...port.color import Color, ColorArg
from ...port.event import EventDTO, LineDTO, PanelDTO
from ...port.event import EventParams as _EP  # noqa: N814
from ...port.event import EventSigs as _ES  # noqa: N814
from ...port.event import EventTypes as _ET  # noqa: N814
from ...port.link import portlink
from ._boxes import Boxes


@portlink(functorial.MountableFunctor)
class PrintFunctor[DTO: EventDTO = EventDTO](SafeFunctor[..., DTO]):
    """Base Functor bound to the Printer instance."""

    def __init__(self, host: Any, **kwargs):
        self.host: Any = host
        super().__init__(**kwargs)

    @classmethod
    def __mount__(cls, host: Any, /, *, name: str = "", **kwargs: Any) -> Self:
        return cls(host=host, name=name, **kwargs)


@portlink(functorial.MountableFunctor)
@portlink(_ES.Line)
class LinePrintFunctor(PrintFunctor[LineDTO]):
    """
    Handle single separator lines, sequential lines, and counted line blocks.

    Examples:
        printer.line()                            # Empty line with bg color
        printer.lines("a", "b", title="Items")    # Sequential lines with header
        printer.lines.len("Files", file_list)     # Header "Files: 12" + lines
    """

    def __call__(self, *content, **tkw: _U[_EP.Line]) -> LineDTO:
        return self.host(self.host.dto.line(*content, **tkw))

    def len(self, name: str, /, *content, **tkw: _U[_EP.Banner]) -> LineDTO:
        return self.host(self.host.dto.line.len(name, *content, **tkw))


@portlink(functorial.MountableFunctor)
@portlink(_ES.Box)
class BoxPrintFunctor(PrintFunctor[PanelDTO]):
    """Mid-level structural functor for Box variations."""

    def __call__(
        self, *content: object, box: Boxes = Boxes.OPEN, **tkw: _U[_EP.Box]
    ) -> PanelDTO:
        return self.host.panel(*content, box=box, **tkw)

    def open(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.OPEN, **tkw)

    def round(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.ROUND, **tkw)

    def corner(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.CORNER, **tkw)

    def up(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.UP, **tkw)

    def down(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.DOWN, **tkw)

    def mini(
        self,
        *content: object,
        mode: _ET.BoxMode = "both",
        **tkw: _U[_EP.Box],
    ) -> PanelDTO:
        box_map: dict[str, Boxes] = {
            "up": Boxes.MINI_UP,
            "down": Boxes.MINI_DOWN,
            "both": Boxes.MINI,
        }
        return self(*content, box=box_map[mode], **tkw)

    def mini_up(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.MINI_UP, **tkw)

    def mini_down(self, *content: object, **tkw: _U[_EP.Box]) -> PanelDTO:
        return self(*content, box=Boxes.MINI_DOWN, **tkw)


@portlink(functorial.MountableFunctor)
@portlink(_ES.Table)
class TablePrintFunctor(PrintFunctor[TableViewDTO]):
    """Exposes all TableDtoProducer builders directly on `printer.table.*`."""

    def __call__(
        self, content: _ET.Matrix, /, **tkw: _U[_EP.Table]
    ) -> TableViewDTO:
        return self.host(self.host.dto.table(content, **tkw))

    def matrix(
        self, matrix: _ET.Matrix, /, **tkw: _U[_EP.Panel]
    ) -> TableViewDTO:
        return self.host(self.host.dto.table.matrix(matrix, **tkw))

    def rows(self, rows: _ET.Rows, /, **tkw: _U[_EP.Rows]) -> TableViewDTO:
        return self.host(self.host.dto.table.rows(rows, **tkw))

    def cols(self, cols: _ET.Cols, /, **tkw: _U[_EP.Cols]) -> TableViewDTO:
        return self.host(self.host.dto.table.cols(cols, **tkw))

    def records(
        self, records: _ET.Records, /, **tkw: _U[_EP.Record]
    ) -> TableViewDTO:
        return self.host(self.host.dto.table.records(records, **tkw))

    def map(self, mapping: _ET.Map, /, **tkw: _U[_EP.Map]) -> TableViewDTO:
        return self.host(self.host.dto.table.kv(mapping, **tkw))


@portlink(functorial.MountableFunctor)
@portlink(_ES.Header)
class HeaderPrintFunctor(PrintFunctor[PanelDTO]):
    def __call__(self, title: str, *content, **tkw: _U[_EP.Header]) -> PanelDTO:
        if not content:
            styled_title = self.host.colors(title, Color.WHITE)
            return self.host.panel(styled_title, **tkw)
        return self.host.panel(*content, title=title, **tkw)


@portlink(functorial.MountableFunctor)
@portlink(_ES.Dip)
class DipPrintFunctor(PrintFunctor[PanelDTO]):
    def __call__(
        self,
        head: str,
        text: str,
        /,
        *content,
        color: ColorArg = Color.AZURE,
        **tkw: _U[_EP.Status],
    ) -> PanelDTO:
        colored_head: str = self.host.colors(head, color)
        white_text: str = self.host.colors(text, Color.WHITE)
        banner = f"{colored_head} {white_text}"
        if not content:
            return self.host.panel(banner, color=color, **tkw)
        return self.host.panel(*content, title=banner, color=color, **tkw)

    def azure(
        self, head: str, text: str, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self(head, text, *content, color=Color.AZURE, **tkw)

    def green(
        self, head: str, text: str, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self(head, text, *content, color=Color.GREEN, **tkw)

    def yellow(
        self, head: str, text: str, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self(head, text, *content, color=Color.YELLOW, **tkw)

    def red(
        self, head: str, text: str, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self(head, text, *content, color=Color.RED, **tkw)

    def purple(
        self, head: str, text: str, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self(head, text, *content, color=Color.PURPLE, **tkw)
