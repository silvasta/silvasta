"""
Create Global RenderHub that visualizes all EventDTOs

- Specialize Functors for EventDTO rendering
  - Update EventDTO.registry if needed
- Mount them reliably with DescriptorFields

                        DependencyLevel.sstcore.forge.view[c.2.4:0]
"""

from . import _visualize
from ._visualize import *

__all__: list[str] = [
    "DtoRenderHub",
    *_visualize.__all__,
]


from ....brick.field import FunctorField as _FunctorField
from ....port.color import ColorBox as _ColorBox
from ....port.event import _dto as _dto
from ....port.represent import Richable as _Richable


class DtoRenderHub:
    """Mount all DTO Visualizers and provide unified dispatch."""

    log = _FunctorField(_visualize.LogDtoVisualizer)
    cli = _FunctorField(_visualize.CliDtoVisualizer)
    panel = _FunctorField(_visualize.PanelDtoVisualizer)
    md = _FunctorField(_visualize.MarkdownDtoVisualizer)
    line = _FunctorField(_visualize.LineDtoVisualizer)
    table = _FunctorField(_visualize.TableDtoVisualizer)

    def __init__(self, colors: _ColorBox) -> None:
        """Prepare Registry for dispatch by EventDTO Name"""

        self.colors: _ColorBox = colors  # CHECK: just Colors?
        self._dispatch: dict[str, _visualize.DtoVisualizer[_dto.EventDTO]] = {
            "log": self.log,
            "cli": self.cli,
            "panel": self.panel,
            "markdown": self.md,
            "line": self.line,
            "table": self.table,
        }

    def __call__(self, target: _dto.EventDTO) -> _Richable:
        """Get the corresponding renderer"""
        if renderer := self._dispatch.get(target.name):
            return renderer(target)

        raise TypeError(f"No renderer registered for DTO '{target.name}'")
