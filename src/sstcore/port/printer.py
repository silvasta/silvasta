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
from .config import ProjectInformation as _ProjectInformation
from .event import EventParams as _EP  # noqa:N814
from .event import _dto as _dto
from .event import _factory as _factory
from .solid import EnumMode as _EnumMode


class PrintMode(_EnumMode, zero=True):
    """Define the Execution Mode"""

    RICH = _enum.auto()
    DEBUG = _enum.auto()
    PRINT = _enum.auto()
    NULL = _enum.auto()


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


class PrintLayouts(_factory.EventViewFactory, _typing.Protocol):
    """Define the 4 Layout types"""

    @property
    def lines(self) -> _factory.EventSigs.Line:
        """Render one or multiple lines without any frame"""

    def title(
        self, title: str, /, *content, **tkw: _U[_EP.Header]
    ) -> _dto.PanelDTO:
        """Single Slim Panel with Semantic Coloring"""

    def success(  # noqa:D102
        self, title: str, /, *content, **tkw: _U[_EP.Status]
    ) -> _dto.PanelDTO: ...

    def warn(  # noqa:D102
        self, title: str, /, *content, **tkw: _U[_EP.Status]
    ) -> _dto.PanelDTO: ...

    def danger(  # noqa:D102
        self, title: str, /, *content, **tkw: _U[_EP.Status]
    ) -> _dto.PanelDTO: ...

    def special(  # noqa:D102
        self, title: str, /, *content, **tkw: _U[_EP.Status]
    ) -> _dto.PanelDTO: ...


class Print(PrintLayouts, PrintBase, _typing.Protocol):
    """Define Minimal functionality for Optimal Workflow"""

    @property
    def dto(self) -> _factory.EventDtoFactory:
        """DtoFactory with Producer for all DTOs"""

    @property
    def render(self) -> _factory.EventRenderer:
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
