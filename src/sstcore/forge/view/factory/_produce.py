"""
Prepare Functors, 1 per DTO

- add optional safe mode
- handle stacked functions

              DependencyLevel.sstcore.forge.view.factory[c.2.4.0.1]
"""

__all__: list[str] = [
    "DtoProducer",
    "LogDtoProducer",
    "CliDtoProducer",
    "PanelDtoProducer",
    "MarkdownDtoProducer",
    "LineDtoProducer",
    "TableDtoProducer",
]

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Self
from typing import Unpack as _U  # noqa:N814

from ....brick.color import colorize
from ....port import event as _event
from ....port import functorial
from ....port import represent as _rep
from ....port.event import EventTypes as _ET  # noqa:N814
from ....port.link import portlink
from ...func import SafeFunctor
from ._table import TableViewDTO


@portlink(functorial.MountableFunctor)
class DtoProducer[DTO: _event.EventDTO = _event.EventDTO](
    SafeFunctor[..., DTO]
):
    """Assemble the DTO - handle variations"""

    dto_name: _ET.DtoNames

    def __init__(self, registry: _ET.DtoTable[DTO], **kwargs):  # DTO:Any
        self._registry: _ET.DtoTable[DTO] = registry
        super().__init__(**kwargs)

    @property
    def dto_cls(self) -> type[DTO]:
        return self._registry[self.dto_name]

    @classmethod
    def __mount__(cls, host: Any, /, *, name: str = "", **kwargs) -> Self:
        return cls(registry=host._registry, name=name, **kwargs)

    @classmethod
    def to_spec(cls, target: object, /) -> _ET.CliSpec:
        """Coerce any single Python object into a strict DTO-ready CliSpec."""
        match target:
            case _rep.CliSerializable():
                return target  # ty:ignore FIX:
            case (
                _rep.RichView()  # TODO: unite earlier!
                | _rep.RichConsolable()
                | str()
                | _rep.PydanticModel()
            ):
                return target  # ty: ignore
            case _rep.LogSerializable():
                return target.__log__().message
            case Path() as path:
                return colorize.path(path)
            case type():
                return colorize.modules(target)
            case Iterable() as items if not isinstance(
                target, (bytes, Mapping)
            ):
                return "\n".join(str(cls.to_spec(i)) for i in items)
            case _:
                return str(target)

    @classmethod
    def to_vec(cls, *content) -> _ET.Vec:
        """Flatten optional single sequence and normalize all items to a tuple of CliSpec."""
        if (
            len(content) == 1
            and isinstance(content[0], Iterable)
            and not isinstance(
                content[0],
                (str, bytes, Mapping, _rep.PydanticModel, _rep.RichView),
            )
        ):
            return tuple(cls.to_spec(item) for item in content[0])
        return tuple(cls.to_spec(item) for item in content)

    @classmethod
    def to_grid(cls, grid: Sequence[Sequence], /) -> _ET.Grid:
        """Normalize a 2D sequence of arbitrary objects into a strict DTO Grid."""
        return tuple(tuple(cls.to_spec(cell) for cell in row) for row in grid)


#  LINE: -- Log and Cli Base -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class LogDtoProducer(DtoProducer[_event.LogDTO]):
    dto_name: _ET.DtoNames = "log"

    def __call__(
        self, message, /, **tkw: _U[_event.EventParams.Log]
    ) -> _event.LogDTO:
        return self.dto_cls.create(message=str(self.to_spec(message)), **tkw)


class CliDtoProducer(DtoProducer[_event.CliDTO]):
    dto_name: _ET.DtoNames = "cli"

    def __call__(
        self, *content, **tkw: _U[_event.EventParams.Cli]
    ) -> _event.CliDTO:
        return self.dto_cls.create(self.to_vec(*content), **tkw)


#  LINE: -- Cli Specifications -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PanelDtoProducer(DtoProducer[_event.PanelDTO]):
    dto_name: _ET.DtoNames = "panel"

    @portlink.tap.watch
    def __call__(
        self, *content, **tkw: _U[_event.EventParams.Panel]
    ) -> _event.PanelDTO:
        return self.dto_cls.create(self.to_vec(*content), **tkw)


class MarkdownDtoProducer(DtoProducer[_event.MarkdownDTO]):
    dto_name: _ET.DtoNames = "markdown"

    def __call__(
        self, content, /, **tkw: _U[_event.EventParams.Markdown]
    ) -> _event.MarkdownDTO:
        return self.dto_cls.create(str(self.to_spec(content)), **tkw)


class LineDtoProducer(DtoProducer[_event.LineDTO]):
    dto_name: _ET.DtoNames = "line"

    def __call__(
        self, *content, **tkw: _U[_event.EventParams.Line]
    ) -> _event.LineDTO:
        return self.dto_cls.create(self.to_vec(*content), **tkw)

    def len(
        self, name: str, *content, **tkw: _U[_event.EventParams.Banner]
    ) -> _event.LineDTO:
        items: _ET.Vec = self.to_vec(*content)
        header_title = f"{name}: {len(items)}"
        merged: dict[str, Any] = dict(tkw)
        merged.setdefault("header_topic", name)
        return self(
            *items,
            title=header_title,
            stat=lambda vec: f"{name}: {len(vec)}",
            **merged,
        )


class TableDtoProducer(DtoProducer[TableViewDTO]):
    dto_name: _ET.DtoNames = "table"

    def __call__(
        self,
        content: _ET.Matrix,
        /,
        **tkw: _U[_event.EventParams.Table],
    ) -> TableViewDTO:
        return self.dto_cls.create(self.to_grid(content), **tkw)

    def matrix(
        self,
        matrix: _ET.Matrix,
        /,
        **tkw: _U[_event.EventParams.Panel],
    ) -> TableViewDTO:
        return self.dto_cls.from_matrix(self.to_grid(matrix), **tkw)

    def rows(
        self,
        rows: _ET.Rows,
        /,
        **tkw: _U[_event.EventParams.Panel],
    ) -> TableViewDTO:
        normalized_rows: dict[str, _ET.CliSpec | Sequence[_ET.CliSpec]] = {
            k: (
                self.to_vec(v)
                if isinstance(v, Sequence) and not isinstance(v, (str, bytes))
                else self.to_spec(v)
            )
            for k, v in rows.items()
        }
        return self.dto_cls.from_rows(normalized_rows, **tkw)

    def cols(
        self, cols: _ET.Cols, /, **tkw: _U[_event.EventParams.Cols]
    ) -> TableViewDTO:
        return self.dto_cls.from_cols(cols, **tkw)

    def records(
        self, records: _ET.Records, /, **tkw: _U[_event.EventParams.Record]
    ) -> TableViewDTO:
        return self.dto_cls.from_records(records, **tkw)

    def map(
        self, mapping: _ET.Map, /, **tkw: _U[_event.EventParams.Map]
    ) -> TableViewDTO:
        return self.dto_cls.from_map(mapping, **tkw)
