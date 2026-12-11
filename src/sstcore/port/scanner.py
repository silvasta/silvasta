"""
Scan Folders, Files, ... parsed with(out) syntax and context grouping

                                  DependencyLevel.sstcore.port[0:5]
"""

__all__: list[str] = [
    "FolderScanning",
    "FileScanning",
    "ScanMode",
    # IDEAS:
    # "AstExtract",
    # "CstExtract",
    # "MarkdownExtract",
    # "PdfExtract",
    "ScanCaching",
    "ScanData",
]

import collections.abc as _cabc
import enum as _enum
import typing as _typing
from datetime import datetime as _datetime
from pathlib import Path as _Path

from . import primitives as _prim
from ._types import _Stringable
from .filter import PathFiltering as _PathFiltering
from .tree import PathTree as _PathTree

type _Paths = _cabc.Iterable[_Path]


class ScanMode(_enum.StrEnum):  # TASK: setup that works for all scanner
    """Govern the execution modes of FileScanningner"""

    READ = _enum.auto()
    AST = _enum.auto()
    FST = _enum.auto()  # file system tree


class FolderScanning(_typing.Protocol):
    """Scans a directory with a PathFilter/ProjectFilter"""

    scan_root: _Path
    filter: _PathFiltering

    def get_files(self) -> list[_Path]:
        """Collect and Sort the walked Paths"""

    def walk(self) -> _cabc.Iterator[_Path]:
        """Yield File Paths that match the attached Filter"""

    def tree(self) -> _PathTree:
        """Build Connected Nodes from walked Paths"""


class FileScanning(_typing.Protocol):
    """Define the Shape of the File extraction Engine"""

    def __call__(self, path: _Path) -> _Stringable:
        """Provide str or container object that produces str"""


class _ScannedTuple(_typing.NamedTuple):
    """Define the Tuple Values"""

    name: str
    paths: tuple[_Path, ...]
    updated_at: _datetime


class ScanData(_ScannedTuple, _prim.TupleBase):
    """Define the General Attributes"""

    sep = _prim.UnitField[str](" · ")
    format_frame = _prim.FormatFrame.BADGE

    LAST: _typing.ClassVar[str] = "__last__"
    HIST_PREFIX: _typing.ClassVar[str] = "__hist__"
    STAMP_FMT: _typing.ClassVar[str] = "%Y%m%d_%H%M%S_%f"
    TIME_FMT: _typing.ClassVar[str] = "%Y-%m-%d %H:%M"


@_typing.runtime_checkable
class ScanCaching(_typing.Protocol):
    """Store and Provide Scanner Path-Selections and Presets"""

    LAST: _typing.ClassVar[str] = ScanData.LAST
    HIST_PREFIX: _typing.ClassVar[str] = ScanData.HIST_PREFIX

    @property
    def scan_root(self) -> _Path:
        """Cache Location in FileSystem"""

    @property
    def tag(self) -> str:
        """Cache Partition Identifier"""

    @property
    def names(self) -> _cabc.Sequence[str]:
        """Available preset names (named A-Z, then history newest-first)"""

    @property
    def presets(self) -> _cabc.Mapping[str, ScanData]:
        """Full preset records mapped by preset key"""

    @property
    def choices(self) -> dict[str, str]:
        """Build {cache_key: rich_label} for ListSelectorApp"""

    def keys(self) -> _cabc.Sequence[str]:
        """Storage names. ``**cache`` unpacks these, not ``__iter__``."""

    def __getitem__(self, name: str, /) -> ScanData:
        """Fetch raw stored record by preset name or raise KeyError"""

    def __iter__(self) -> _cabc.Iterator[ScanData]:
        """Yield all Records"""

    def __len__(self) -> int:
        """How many Records?"""

    def __contains__(self, item: object, /) -> bool:
        """Check if Preset  exists for current scan_root"""

    def load(self, name: str = LAST, /) -> list[_Path]:
        """Load existing Preset if exists and readable"""

    def save(
        self, selected: _Paths, name: str = "", /, *, touch: bool = True
    ) -> None:
        """Save Path Selection (as next default for touch=True)"""

    def find(self, name: str | None = LAST, /) -> ScanData | None:
        """Reject None, apply LAST for empty string, and rehydrate record."""

    def rename(
        self, old_name: str, new_name: str, /, *, overwrite: bool = False
    ) -> bool:
        """Rename a preset or promote a history entry, preserving its timestamp."""

    def trim(self) -> int:
        """Delete oldest auto-saved history records exceeding MAX_HISTORY."""

    def prune(self) -> int:
        """Drop missing paths, delete empty presets, and trim excess history"""

    def clear(self) -> int:
        """Delete all presets and count"""

    def delete(self, name: str, /) -> bool:
        """Delete one preset by name and confirm success"""

    def close(self) -> None:
        """Release any underlying resources"""

    def __enter__(self) -> _typing.Self:
        """Ensure everything ready"""

    def __exit__(self, _type, error: BaseException | None, _tb) -> bool | None:
        # LATER: change None if ever intended to handle something
        """Ensure everything saved and released"""
