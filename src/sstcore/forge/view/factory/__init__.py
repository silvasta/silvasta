"""
Create Global Factory that produces all EventDTOs

- Specialize Functors for EventDTO assemble
  - Update EventDTO.registry if needed
- Mount them reliably with DescriptorFields

                        DependencyLevel.sstcore.forge.view[c.2.4.0]
"""

__all__: list[str] = [
    "dto_factory",
    "DtoFactory",
    # functors
    "LogDtoProducer",
    "CliDtoProducer",
    "PanelDtoProducer",
    "MarkdownDtoProducer",
    "LineDtoProducer",
    "TableDtoProducer",
    # updated dtos
    "TableViewDTO",
]

from ....brick.field import FunctorField as _FunctorField
from ....port import event as _event
from ....port.event import EventTypes as _ET  # noqa: N814
from ....port.link import portlink as _portlink
from ._produce import (
    CliDtoProducer,
    LineDtoProducer,
    LogDtoProducer,
    MarkdownDtoProducer,
    PanelDtoProducer,
    TableDtoProducer,
)
from ._table import TableViewDTO  # ensure module loaded


@_portlink(_event.EventDtoFactory)
class DtoFactory:
    """Mount all DTO Producer"""

    log = _FunctorField(LogDtoProducer)
    cli = _FunctorField(CliDtoProducer)
    panel = _FunctorField(PanelDtoProducer)
    md = _FunctorField(MarkdownDtoProducer)
    line = _FunctorField(LineDtoProducer)
    table = _FunctorField(TableDtoProducer)

    def __init__(self, registry: _ET.DtoTable) -> None:
        """Reference to the BaseEventDTO subclass registry"""
        self._registry: _ET.DtoTable = registry


dto_factory = DtoFactory(_event.EventDTO._registry)  # LATER: wire into System
