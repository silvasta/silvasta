"""
Connect all Parts and Release the Printer

-
"""

__all__: list[str] = [
    "PrinterLayouts",
]


from typing import Any
from typing import Unpack as _U  # noqa:N814

from ...brick import reflect
from ...brick.field._functor import FunctorField, SinkField
from ...forge.view.factory import DtoFactory, dto_factory
from ...forge.view.render import DtoRenderHub
from ...port.color import Color
from ...port.event import EventParams as _EP  # noqa: N814
from ...port.event import EventSigs as _ES  # noqa: N814
from ...port.event import EventTypes as _ET  # noqa: N814
from ...port.event._dto import PanelDTO
from ...port.link import portlink
from ...port.printer import PrintLayouts
from ._base import PrinterBase
from ._functors import BoxPrintFunctor, DipPrintFunctor, HeaderPrintFunctor


@portlink(PrintLayouts)
class PrinterLayouts(PrinterBase):
    """Assemble DtoFactory, RenderHub, PrintFunctors and many Presets"""

    panel = SinkField(_ES.Panel)
    md = SinkField(_ES.Markdown)
    line = SinkField(_ES.Line)
    table = SinkField(_ES.Table)

    box = FunctorField(BoxPrintFunctor)
    header = FunctorField(HeaderPrintFunctor)
    dip = FunctorField(DipPrintFunctor)

    def __init__(self, factory: DtoFactory = dto_factory, **kwargs):
        super().__init__(**kwargs)
        self.dto: DtoFactory = factory
        self.render = DtoRenderHub(colors=self.colors)

    def title(self, title: str, /, *content, **tkw: _U[_EP.Header]) -> PanelDTO:
        merged: dict[str, Any] = dict(tkw)
        key: str = "header_topic" if content else "topic"
        merged.setdefault(key, reflect.rich(self.info))
        return self.header(title, *content, **merged)

    def success(
        self, title: str, /, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self.title(title, *content, color=Color.GREEN, **tkw)

    def warn(
        self, title: str, /, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self.title(title, *content, color=Color.YELLOW, **tkw)

    def danger(
        self, title: str, /, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self.title(title, *content, color=Color.RED, **tkw)

    def special(
        self, title: str, /, *content: _ET.CliSpec, **tkw: _U[_EP.Status]
    ) -> PanelDTO:
        return self.title(title, *content, color=Color.PURPLE, **tkw)
