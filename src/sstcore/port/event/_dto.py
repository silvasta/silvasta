"""
Define the Event DTOs for Log and Print

                          DependencyLevel.sstcore.port.event[0.7:1]
"""

__all__: list[str] = [
    "DtoBase",
    "EventDTO",
    "sanitize_kwargs",
    # dtos
    "LogDTO",
    "CliDTO",
    "PanelDTO",
    "MarkdownDTO",
    "LineDTO",
    "TableDTO",
]

import dataclasses as _dc
import typing as _typing
from collections.abc import Callable
from typing import Self, Unpack

from ...port.link import portlink
from ...port.zero import _T, May
from ..color import Color
from ..primitives import FieldSet
from ._param import EventParams as _EP  # noqa: N814
from ._param import EventTypes as _ET  # noqa: N814
from ._param import FrameSpec, HeaderSpec, _DtoBase


@_typing.dataclass_transform(kw_only_default=True)
class DtoBase(_DtoBase):
    """Establish DTO Registry and auto-transform all Member to SpecClass"""

    @property
    def registry(self) -> _ET.DtoTable:
        """Provide View on Class Registry"""
        return self._registry

    _registry: _ET.DtoRegistry = {}  # LATER: ClsRegistry
    name: _typing.ClassVar[_ET.DtoNames]

    def __init_subclass__(cls, name: _ET.DtoNames, kw_only=True, **kwargs):
        """Register and Auto-Convert to DataClass"""

        super().__init_subclass__(**kwargs)
        cls._registry[name] = cls
        cls.name = name

        _dc.dataclass(kw_only=kw_only, **kwargs)(cls)

    def __str__(self):
        """Show ClsName[registry_name]"""
        return f"{type(self).__name__}[{self.name}]"


@portlink.tap.trace
class EventDTO(DtoBase, name="ctor"):
    """Define the Root for all transfered Event Data"""

    @classmethod
    def create(cls, *args, **kwargs) -> _typing.Self:
        """Resolve ParamSpec Structure and Produce latest registered DTO"""
        target_cls: type[_typing.Self] = cls._registry.get(cls.name, cls)  # ty:ignore
        sanitized: _T.StrDict = target_cls._sanitize_kwargs(**kwargs)
        return target_cls(*args, **sanitized)

    @classmethod
    def _sanitize_kwargs(cls, **kwargs: Unpack[_EP.Merged]) -> _T.StrDict:
        """Pack nested ParamSpec and resolve Annotated types"""
        return sanitize_kwargs(fields=cls.field_names(), **kwargs)


def sanitize_kwargs(fields: FieldSet, **kwargs) -> _T.StrDict:
    """Pack flat kwargs into nested ParamSpec without cross-polluting kwargs"""

    if _ET.FRAME in fields and not FrameSpec.is_unit(kwargs.get(_ET.FRAME)):
        kwargs[_ET.FRAME] = FrameSpec.absorb(kwargs)

    if _ET.HEADER in fields and not HeaderSpec.is_unit(kwargs.get(_ET.HEADER)):
        kwargs[_ET.HEADER] = HeaderSpec.absorb(
            kwargs, main_frame=kwargs.get(_ET.FRAME)
        )

    return kwargs


#  LINE: -- DTO Branches -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class LogDTO(EventDTO, name="log", kw_only=False):
    """Root (and only Member) of the Log Pipeline"""

    message: str
    level: str = "INFO"
    metrics: _T.Map = _dc.field(default_factory=dict)
    extra: _T.Map = _dc.field(default_factory=dict)

    def metainfo(self) -> _T.StrDict:  # LATER: here or in derived?
        """Combine Metrics and Extras"""
        return {**self.extra, **self.metrics}


@_typing.runtime_checkable
class LogSerializable[LogDTO_covariant: LogDTO = LogDTO](_typing.Protocol):
    """Message the Event for Traceability"""

    def __log__(self) -> LogDTO_covariant:
        """Provide DTO that at minimum fulfills LogDTO requirements"""


class CliDTO[Content = _ET.Content](EventDTO, name="cli", kw_only=False):
    """Root of the Cli Pipeline"""

    content: Content
    color: May[Color] = None
    infos: _T.Map = _dc.field(default_factory=dict)

    def __cli__(self) -> Self:
        """Allow for easy Stacking"""
        return self


@_typing.runtime_checkable
class CliSerializable[CliDTO_covariant: CliDTO = CliDTO](_typing.Protocol):
    """Snapshot the Target for Visualization"""

    def __cli__(self) -> CliDTO_covariant:
        """Provide DTO that at minimum fulfills CliDTO requirements"""


#  LINE: -- Cli Specifications -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PanelDTO(CliDTO[_ET.Vec], name="panel"):
    """Store Spec to Render in Box"""

    color: Color = Color.AZURE
    header: HeaderSpec = _dc.field(default_factory=HeaderSpec)
    frame: FrameSpec = _dc.field(default_factory=FrameSpec)


class MarkdownDTO(CliDTO[_ET.CliSpec], name="markdown"):
    """Store one Formatted Markdown SpecPoint"""

    color: Color = Color.TEAL
    frame: FrameSpec = _dc.field(default_factory=FrameSpec)
    maxlen: int = 400


class LineDTO(CliDTO[_ET.Vec], name="line"):
    """Store Lines for Sequential unboxed Rendering."""

    color: Color = Color.GREEN
    header: HeaderSpec = _dc.field(default_factory=HeaderSpec)
    stat: May[Callable[[_ET.Vec], str]] = None


class TableDTO(CliDTO[_ET.Grid], name="table"):
    """
    Store Table Spec in Grid of Rows and Columns

     corner  | col_name | col_name | col_name |
    --- --- -X- --- --- --- --- --- --- --- ---
    row_name | content  | content  | content  |
    row_name | content  | content  | content  |
    """

    color: Color = Color.BLUE
    col_names: _ET.Content[str] = _dc.field(default_factory=tuple)
    row_names: _ET.Content[str] = _dc.field(default_factory=tuple)
    corner: str = ""

    header: HeaderSpec = _dc.field(default_factory=HeaderSpec)
    frame: FrameSpec = _dc.field(default_factory=FrameSpec)
