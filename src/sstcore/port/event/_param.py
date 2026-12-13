"""
Define the Event DTOs for Log and Print

Schema:
X --- --- --- --- --- --- --- --- --- --- [ topic: FileScan ] --- X
| title: Frame with Title on top of the Content                   |
X --- --- --- --- --- --- --- --- --- --- --- --- --- --- --- --- X
| content: ...                 (maybe double line for transition) |
|          ...                                                    |

- No Header for title = None
- Mirror main frame topic for frame.topic = "", empty for None

                          DependencyLevel.sstcore.port.event[0.7:0]
"""

__all__: list[str] = [
    "EventParams",
    "EventTypes",
    "Boxes",
    "FrameSpec",
    "HeaderSpec",
]

import dataclasses as _dc
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from enum import auto
from typing import Any, Literal, Self

from typing_extensions import TypedDict

from .._types import Types as _T  # noqa: N814
from .._types import _CliSerial, _RichView
from ..color import Color, ColorArg
from ..empty import MayNot
from ..modulepath import ModulePath
from ..primitives import LockedClsMeta
from ..solid import EnumOption
from ..structures import EnumField, ParamSpec, SpecBase


class Boxes(EnumOption):
    """Select the Box around the Visualization"""

    option = EnumField.imports(
        path=ModulePath.parse("sstcore.util.print._boxes:load_box_table"),
    )

    CORNER = auto()  # AI: this default box is needed!
    ROUND = auto()
    UP = auto()
    DOWN = auto()
    MINI = auto()
    MINI_UP = auto()
    MINI_DOWN = auto()
    OPEN = auto()


class FrameSpec(ParamSpec):
    """Configure Main Body"""

    topic: MayNot[str] = ""
    topic_color: Color = Color.WHITE
    box: Boxes = Boxes.CORNER

    def adapt_topic(self, other: MayNot[Self]) -> Self:
        """If no topic set on self create new unite with topic from other"""
        return (
            _dc.replace(self, topic=other.topic, topic_color=other.topic_color)
            if (self.topic == "" and other is not None and other.topic)
            else self
        )


def _unlock(kwargs: _T.StrMap, destroy: bool) -> _T.MutStrMap:
    return (
        kwargs
        if (destroy and isinstance(kwargs, MutableMapping))
        else dict(kwargs)
    )


def _filter_empty_entries(key: str, /, map: _T.MutStrMap):
    if key in map and map[key] is None:
        map.pop(key)


class HeaderSpec(ParamSpec):
    """
    Configure Header above Main Content

    - No Header for title = None
    - Mirror main frame topic for frame.topic = "", empty for None
    """

    title: MayNot[str] = None
    frame: FrameSpec = _dc.field(default_factory=FrameSpec)

    @classmethod
    def absorb(
        cls,
        kwargs: _T.StrMap,
        /,
        *,
        prefix: str = "",
        destroy: bool = True,
        main_frame: MayNot[FrameSpec] = None,
        **defaults,
    ) -> Self:
        """Process depending on Main Frame Body"""

        work_map: _T.MutStrMap = _unlock(kwargs, destroy)

        if EventTypes.FRAME not in defaults:
            _filter_empty_entries(f"{prefix}header_box", map=work_map)

            header_frame: FrameSpec = FrameSpec.absorb(
                work_map,
                prefix=f"{prefix}header_",
                destroy=True,
                box=main_frame.box if main_frame is not None else Boxes.CORNER,
            )
            defaults[EventTypes.FRAME] = header_frame.adapt_topic(main_frame)

        return cls._absorb_shielded(work_map, prefix, main_frame, **defaults)

    @classmethod
    def _absorb_shielded(
        cls,
        work_map: _T.MutStrMap,
        prefix: str,
        main_frame: MayNot[FrameSpec],
        **defaults: Any,
    ) -> Self:
        if shield := (
            not prefix
            and main_frame is not None
            and work_map.get(EventTypes.FRAME) is main_frame
        ):
            work_map.pop(EventTypes.FRAME)
        try:
            return super().absorb(
                work_map, prefix=prefix, destroy=True, **defaults
            )
        finally:
            if shield:
                work_map[EventTypes.FRAME] = main_frame


class EventParams(metaclass=LockedClsMeta):
    """Define the Shape of the DTO Input and Parameter"""

    class _Info(TypedDict, total=False):
        infos: _T.Map

    class _Color(TypedDict, total=False):
        color: ColorArg

    class _Topic(TypedDict, total=False):
        topic: MayNot[str]
        topic_color: ColorArg

    class _Frame(_Topic, total=False):
        box: Boxes

    class _Title(TypedDict, total=False):
        title: MayNot[str]

    class _HeaderFrame(TypedDict, total=False):
        header_topic: MayNot[str]
        header_topic_color: ColorArg
        header_box: MayNot[Boxes]  # None = Same as Main Content

    class _Header(_Title, _HeaderFrame, total=False): ...

    class LogKeys(TypedDict, total=False):
        level: str
        metrics: _T.Map
        extra: _T.Map

    class Log(LogKeys, total=False):
        level: str

    class Cli(_Info, _Color, total=False): ...

    class Panel(Cli, _Header, _Frame, total=False): ...

    class Markdown(Cli, _Frame, total=False):
        maxlen: int

    class Line(Cli, _Header, total=False):
        stat: Callable[..., str]  # CHECK:

    class Table(Panel, total=False):
        col_names: EventTypes.Content[str]
        row_names: EventTypes.Content[str]
        corner: str

    class Merged(Table, Markdown, Line, Log, total=False):
        """Union of all DTO kwargs for @castarg discovery"""

    class Box(Cli, _Header, _Topic, total=False): ...

    class Header(Cli, _HeaderFrame, _Frame, total=False): ...

    class Status(_Info, _HeaderFrame, _Frame, total=False): ...

    class Banner(Cli, _HeaderFrame, total=False): ...

    class Rows(Panel, total=False):
        col_names: EventTypes.Content[str]
        corner: str

    class Cols(Panel, total=False):
        row_names: _T.StrSeq
        corner: str

    class Record(Panel, total=False):
        headers: MayNot[_T.StrSeq]

    class Map(Panel, total=False):
        key_col: str
        val_col: str


class _DtoBase(SpecBase):
    """Declare NameSpace for DTOs in EventTypes"""


class EventTypes(metaclass=LockedClsMeta):
    """Define the Types for the Dto-Event-View Pipeline"""

    type CliSpec = _CliSerial | _RichView | str
    type Content[V: CliSpec | tuple[CliSpec, ...]] = tuple[V, ...]
    type Vec = Content[CliSpec]
    type Grid = tuple[tuple[CliSpec, ...], ...]
    HEADER = "header"
    FRAME = "frame"
    type Matrix = Sequence[Sequence[Any]]
    type Rows = Mapping[str, Any | Sequence[Any]]
    type Cols = Mapping[str, Sequence[Any]]
    type Records = Sequence[Mapping[str, Any]]
    type Map = Mapping[str, Any]
    type DtoNames = Literal[
        "log",
        "cli",
        "panel",
        "markdown",
        "line",
        "table",
        "ctor",
    ]
    type DtoRegistry = MutableMapping[EventTypes.DtoNames, type[_DtoBase]]
    type DtoTable[DTO = _DtoBase] = Mapping[EventTypes.DtoNames, type[DTO]]
    type BoxMode = Literal["up", "down", "both"]
