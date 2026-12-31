"""
Prepare Functors, 1 per DTO

- add optional safe mode
- handle stacked functions

               DependencyLevel.sstcore.forge.view.render[c.2.4.0.1]
"""

__all__: list[str] = [
    "LogDtoVisualizer",
    "CliDtoVisualizer",
    "PanelDtoVisualizer",
    "MarkdownDtoVisualizer",
    "LineDtoVisualizer",
    "TableDtoVisualizer",
]

from pathlib import Path
from typing import Any, Literal, Protocol, Self

from rich.console import Group
from rich.markdown import Markdown
from rich.panel import Panel
from rich.pretty import Pretty
from rich.styled import Styled
from rich.table import Table
from rich.text import Text

from ....brick.color import colorize
from ....brick.color.box import Colors
from ....forge.func import SafeFunctor
from ....port import functorial
from ....port.color import Color
from ....port.event import EventTypes, _dto
from ....port.event import _param as _p
from ....port.link import portlink
from ....port.zero import PydanticModel, Richable, RichConsolable, RichView
from ._log import render_log


class _Richable(Protocol):
    def __rich__(self): ...
    def __rich_console__(self, console, options):
        """Just extend the Renderable type"""


@portlink(_Richable)
class _RichDummy(RichView, RichConsolable):
    """Ensure the distributed view types match Richable"""


@portlink(functorial.MountableFunctor)
class DtoVisualizer[DTO: _dto.EventDTO = _dto.EventDTO](
    SafeFunctor[[DTO], Richable]
):
    """Visualize the DTO - handle variations"""

    dto_name: EventTypes.DtoNames

    def __init__(self, colors: Colors, **kwargs: Any):
        """Use Colors (ColorBox implementation) Inside"""
        self.colors: Colors = colors
        super().__init__(**kwargs)

    @classmethod
    def __mount__(cls, host: Any, /, *, name: str = "", **kwargs: Any) -> Self:
        return cls(colors=host.colors, name=name, **kwargs)

    def normalize(self, target: Any, /) -> Richable:
        match target:
            case RichView() | RichConsolable() | str():
                return target
            case PydanticModel():
                return Pretty(target)  # CHECK:
            case tuple() | list() as items:
                if not items:
                    return ""
                if len(items) == 1:
                    return self.normalize(items[0])
                return Group(*(self.normalize(i) for i in items))
            case Path() as path:
                return colorize.path(path)
            case type():
                return colorize.modules(target)
            case _:
                return str(target)

    def _paint(self, target, /, default: Color = Color.AZURE):
        """Provide corresponding Painer of target or target.color"""
        return self.colors.paint(
            target
            if isinstance(target, Color)
            # FIX:
            else Color.resolve(getattr(target, "color", default), default)
        )

    def build_panel(
        self, content: Any, frame: _p.FrameSpec, color: Color
    ) -> Panel:
        """Wrap any renderable in a FrameSpec-configured Rich Panel."""
        topic: str | None = (
            # NEXT: check topic loss
            self.colors(frame.topic, frame.topic_color)  #
            if frame.topic
            else None
        )
        _content = (  # TASK: LATER: better application of this!
            f"[bold white]{content}[/]"
            if isinstance(content := self.normalize(content), str)
            else content
        )

        return Panel(
            renderable=_content,
            title=topic,
            title_align="right",
            border_style=self._paint(color),
            # LATER: padding=dto.padding,
            # LATER: expand=dto.expand,
            box=frame.box.option,
        )

    def apply_header(
        self, main_renderable: Richable, /, header: _p.HeaderSpec, color: Color
    ) -> Richable:
        """If HeaderSpec has a title, stack a header Panel above the main content."""
        if not header.title:
            return main_renderable

        header_panel: Panel = self.build_panel(
            content=Text(header.title, style="bold white"),
            frame=header.frame,
            color=color,
        )
        return Group(header_panel, main_renderable)


#  LINE: -- Log and Cli Base -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class LogDtoVisualizer(DtoVisualizer[_dto.LogDTO]):
    dto_name = "log"

    def __call__(
        self, target: _dto.LogDTO, /, index: Literal[0, 1, 2] = 0
    ) -> Richable:
        return render_log(target, select=index)


class CliDtoVisualizer(DtoVisualizer[_dto.CliDTO]):
    dto_name = "cli"

    def __call__(self, target: _dto.CliDTO, /) -> Richable:
        renderable: Richable = self.normalize(target.content)

        if not hasattr(target, "color"):
            return renderable

        style: str = self._paint(target)
        if isinstance(renderable, str):
            # FIX: very weird application of color...
            return Text.from_markup(renderable, style=style)
        return Styled(renderable, style=style)


#  LINE: -- Cli Specifications -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PanelDtoVisualizer(DtoVisualizer[_dto.PanelDTO]):
    dto_name = "panel"

    def __call__(self, target: _dto.PanelDTO, /) -> Richable:
        body: Panel = self.build_panel(
            target.content,
            target.frame,
            target.color,
        )
        return self.apply_header(body, target.header, target.color)


class LineDtoVisualizer(DtoVisualizer[_dto.LineDTO]):
    dto_name = "line"

    def __call__(self, target: _dto.LineDTO, /) -> Richable:
        if not target.content:
            bg_style = f"on {self._paint(target)}"
            body: Richable = Text(" ", style=bg_style, justify="full")
        else:
            body: Richable = self.normalize(target.content)
            if target.stat is not None:
                stat_line = Text(
                    target.stat(target.content), style=self._paint(target)
                )
                body = Group(body, stat_line)
        return self.apply_header(body, target.header, target.color)


class MarkdownDtoVisualizer(DtoVisualizer[_dto.MarkdownDTO]):
    dto_name = "markdown"

    def __call__(self, target: _dto.MarkdownDTO, /) -> Richable:
        content = Markdown(str(target.content))
        if target.frame.topic:
            return self.build_panel(content, target.frame, target.color)
        return content


class TableDtoVisualizer(DtoVisualizer[_dto.TableDTO]):
    dto_name = "table"

    def __call__(self, target: _dto.TableDTO, /) -> Richable:
        topic: str | None = (
            self.colors(target.frame.topic, target.frame.topic_color)
            if target.frame.topic
            else None
        )
        has_headers: bool = bool(target.col_names or target.corner)
        table = Table(
            title=topic,
            border_style=self._paint(target),
            box=target.frame.box.option,
            expand=True,
            show_header=has_headers,
        )

        # TODO: remove hardcoded params, how to expose?
        if target.row_names:
            table.add_column(target.corner, style=self.colors.teal)  # PARAM:
        for col in target.col_names:
            table.add_column(str(col), style=self.colors.azure)  # PARAM:

        for idx, row in enumerate(target.content):
            cells: list[Richable] = [self.normalize(c) for c in row]
            if target.row_names and idx < len(target.row_names):
                cells.insert(0, f"{target.row_names[idx]}")
            table.add_row(*cells)

        return self.apply_header(table, target.header, target.color)
