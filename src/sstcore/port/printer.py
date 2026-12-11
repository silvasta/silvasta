"""
Sketch the Structure of the Printer

                                    DependencyLevel.sstcore.port[9]
"""

__all__: list[str] = [
    "PrintBase",
    "PrintMode",
    "PrintLayouts",
    "Printing",
    "Print",
]


import collections.abc as _cabc
import contextlib as _contextlib
import enum as _enum
import typing as _typing
from string.templatelib import Template as _Template
from typing import Any as _Any
from typing import Unpack as _U  # noqa:N814

from . import color as _color
from ._types import _Stringable
from .config import ProjectInformation as _ProjectInformation
from .event import dto as _dto
from .event import factory as _factory
from .event.dto import EventInputs as _EI  # noqa:N814
from .event.dto import EventTypes as _ET  # noqa:N814
from .solid import EnumMode as _EnumMode


class PrintMode(_EnumMode):
    """Define the Execution Mode"""

    RICH = _enum.auto()
    DEBUG = _enum.auto()
    PRINT = _enum.auto()
    NULL = _enum.auto()


#  LINE: -- Input -- -- - -- -- - -- -- - -- -- - -- -- - -- --

# AI: maybe move this section with the Inputs somewhere else?


class LinePrinting(_typing.Protocol):
    def __call__(self, *content, **tkw: _U[_EI.Line]) -> _dto.LineDTO: ...

    def len(
        self, name: str, /, *content, **tkw: _U[_EI.Banner]
    ) -> _dto.LineDTO: ...


class _Boxing(_typing.Protocol):
    def __call__(self, *content, **tkw: _U[_EI.Box]) -> _dto.PanelDTO: ...


class BoxPrinting(_typing.Protocol):
    def __call__(
        self,
        *content,
        box: _dto.Boxes = _dto.Boxes.OPEN,
        **tkw: _U[_EI.Box],
    ) -> _dto.PanelDTO: ...

    open: _Boxing
    round: _Boxing
    corner: _Boxing
    up: _Boxing
    down: _Boxing

    def mini(
        self, *content, mode: _ET.BoxMode = "both", **tkw: _U[_EI.Box]
    ) -> _dto.PanelDTO: ...

    mini_up: _Boxing
    mini_down: _Boxing


class HeaderPrinting(_typing.Protocol):
    def __call__(
        self, title: str, /, *content, **tkw: _U[_EI.Header]
    ) -> _dto.PanelDTO: ...


class _Dipping(_typing.Protocol):
    def __get__(self) -> _dto.EventDTO: ...
    def __call__(
        self, head: str, text: str, /, *content, **tkw: _U[_EI.Status]
    ) -> _dto.PanelDTO:
        """Print with predefined Color"""


class DipPrinting(_typing.Protocol):
    def __call__(
        self,
        head: str,
        text: str,
        /,
        *content,
        color: _color.ColorArg = ...,
        **tkw: _U[_EI.Status],
    ) -> _dto.PanelDTO: ...

    # FIX: mutable fails but property as well...
    # azure: _Dipping
    # yellow: _Dipping
    # red: _Dipping
    # purple: _Dipping


#  LINE: -- Construction Plan -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PrintBase(_typing.Protocol):
    """Define the Base of the Printer"""

    info: _ProjectInformation
    mode: PrintMode

    @property
    def colors(self) -> _color.ColorBox:
        """Hold ColorBox instance"""

    @property
    def project_info(self) -> str:
        """Style the top right title of printer.title Panel"""

    @_typing.overload
    def __call__[DTO: _dto.EventDTO](self, target: DTO, /, **kwargs) -> DTO: ...
    @_typing.overload
    def __call__(self, target: _Any, /, *more, **kwargs) -> _dto.EventDTO: ...
    def __call__(self, target: _Any, /, **kwargs) -> _Any:
        """Print the target and return the manual"""

    def mute(self) -> None:
        """Send all prints to nowhere"""

    def unmute(self) -> None:
        """Switch to regular Printer setup"""

    def debug(self) -> _Any:
        """Switch to Python standard print()"""

    @_contextlib.contextmanager
    def in_mode(self, mode: PrintMode) -> _cabc.Generator:
        """Temporary Pperate in given Mode"""

    def muted(self) -> _contextlib.AbstractContextManager:
        """Temporary Mute in Context"""


class PrintLayouts(_typing.Protocol):
    """Define the 4 Layout types"""

    @property
    def lines(self) -> LinePrinting:
        """Render one or multiple lines without any frame"""

    @property
    def box(self) -> BoxPrinting:
        """Render Framed Panel"""

    @property
    def table(self) -> _factory.DtoDelivering.Table:
        """Render Table"""

    @property
    def header(self) -> HeaderPrinting:
        """Render Panel as Title"""

    @property
    def dip(self) -> DipPrinting:
        """Render Panel with colored 'nose'"""

    def panel(self, *content, **tkw: _U[_EI.Panel]) -> _dto.PanelDTO:
        """Render Panel with full configuration."""

    def md(
        self, content: _Stringable, /, **tkw: _U[_EI.Markdown]
    ) -> _dto.MarkdownDTO:
        """Render Markdown."""

    def title(
        self, title: str, /, *content, **tkw: _U[_EI.Header]
    ) -> _dto.PanelDTO:
        """Single Slim Panel with Semantic Coloring"""

    # TODO: make 1 out of the 4 below
    def success(
        self, title: str, /, *content, **tkw: _U[_EI.Status]
    ) -> _dto.PanelDTO:
        """TODO: make as Stacking"""

    def warn(
        self, title: str, /, *content, **tkw: _U[_EI.Status]
    ) -> _dto.PanelDTO:
        """TODO: make as Stacking"""

    def danger(
        self, title: str, /, *content, **tkw: _U[_EI.Status]
    ) -> _dto.PanelDTO:
        """TODO: make as Stacking"""

    def special(
        self, title: str, /, *content, **tkw: _U[_EI.Status]
    ) -> _dto.PanelDTO:
        """TODO: make as Stacking"""


class Print(PrintLayouts, PrintBase, _typing.Protocol):
    """Define Minimal functionality for Optimal Workflow"""

    @property
    def dto(self) -> _factory.EventDtoFactory:
        """DtoFactory with Producer for all DTOs"""

    @property
    def render(self) -> _cabc.Callable[[_dto.EventDTO], _Any]:
        """DtoRenderHub with Visualizer for all DTOs"""


# LATER:
class TuiPrinter(Print):
    """Future Development..."""


class Printing(_typing.Protocol):
    """Define the Printers Print"""

    def __call__(
        self, target: object, /, *more: object, **spec: _U[PrintInput]
    ) -> _dto.CliDTO:
        """Accept one (or multiple (later)) targets"""


# LATER:
class StdPrintInput(_typing.TypedDict, total=False):
    sep: str
    end: str


# LATER:
class SstPrintInput(_typing.TypedDict, total=False):
    content: str
    color: _color.ColorId


# LATER:
class PrintInput(StdPrintInput, SstPrintInput):
    """Define the Input Space of the Printers Print"""


# LATER:
class TemplatePrint(_typing.Protocol):  # TASK: TemplateEngine!
    def __call__(self, target: _Template, /, **tkwargs) -> _dto.CliDTO: ...
