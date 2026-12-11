"""
How to track Files with composed Registries?

                                    DependencyLevel.sstcore.port[6]

"""

__all__: list[str] = [
    "SyncMode",
    #
    "File",
    "Files",
    "FileRegister",
    "QueryRegister",
    "SyncRegister",
    "ScanRegister",
]

import collections.abc as _cabc
import enum as _enum
from pathlib import Path as _Path
from typing import Protocol as _Protocol
from typing import Self as _Self

from .filter import Filter as _Filter
from .filter import PathFiltering as _PathFiltering
from .register import ListRegister as _ListRegister
from .scanner import FolderScanning as _FolderScanning
from .solid import PolicyEnum as _PolicyEnum
from .tree import PathTree as _PathTree

type PathS = _Path | _cabc.Sequence[_Path]


class SyncMode(_PolicyEnum):
    """Conflict Resolution Strategy for PathGuard File Transfers"""

    INCREMENT = _enum.auto()
    OVERRIDE = _enum.auto()
    IGNORE = _enum.auto()


class File(_Protocol):
    """Track File Location and Status"""

    @property
    def name(self) -> str:
        """Filename including suffix"""

    @property
    def keywords(self) -> set[str]:
        """Provide Identifier for filtering and information"""

    @property
    def path(self) -> _Path:
        """Locate the File inside Local Dir (depending on purpose, global)"""

    def confirm(self, root_dir: _Path, /) -> bool:
        """Check Local Status of File for resolved Path"""


class FileFiltering[FileT: File](_Filter[str, FileT], _Protocol):
    def _fulfill(self, target: FileT) -> bool:
        """Filter Registry Files by their Keyword Sets"""


class FileRegister(_Protocol):
    """Govern Files in Registry and on Disk"""

    @property
    def root_dir(self) -> _Path:
        """Define the Source of all Files"""

    @property
    def files(self) -> list[File]:
        """Provide alias for registry.items"""

    def _create_local_file(self, path: _Path, /) -> File:
        """Subhook for derived Registry: File Constructor"""

    def ensure_path(self, path: _Path, /) -> _Path:
        """Confirm path exists and is inside root_dir"""

    def create_local_file(self, path: _Path, /, *, strict: bool = True) -> File:
        """Ensure valid File ready to attach is created"""

    def attach_from_path(self, path: _Path, /, *, strict: bool = True) -> File:
        """Attach File that is already inside root_dir"""

    def relative_to_root(self, path: _Path, /, *, strict: bool = True) -> _Path:
        """Calculate Relative Path to Root (ignore if already relative)"""

    def resolve(self, file: File | _Path, /) -> _Path:
        """Ensure Path (of File) is inside root_dir and provide full disk path"""


class QueryRegister(_Protocol):
    """Govern Files in Registry and on Disk"""

    @property
    def names(self) -> list[str]:
        """Collect all file names (inkl. suffix)"""

    def paths(self, resolve: bool = False) -> set[_Path]:
        """List all Local Paths inside Local Dir, resolve to global Path"""

    def by_name(self, name: str, /) -> list[File]:
        """Filter by Name"""

    def by_path(self, path: _Path, /) -> list[File]:
        """Filter by Path"""

    def confirmed(self, local_dir: _Path | None = None, /) -> list[File]:
        """Check Status on Disk and provide confirmed Files"""

    def unconfirmed(self, local_dir: _Path | None = None, /) -> list[File]:
        """Check Status on Disk and provide unconfirmed Files"""


class ScanRegister(_Protocol):
    """Setup scanner, load directories and build tree"""

    scanner: _FolderScanning
    filter: _PathFiltering

    def scan_local_dir(self) -> list[_Path]:
        """Launch FolderScanner and scan all Files under local Root"""

    def walk_from_root(self) -> _cabc.Iterator[_Path]:
        """Launch FolderScanner and yield all Files under local Root"""

    @classmethod
    def sprout_at(cls, scan_root: _Path) -> _Self:
        """Establish Registry at target dir and create with all files scanned"""

    def attach_local_files(self, *, clear: bool = False) -> list[File]:
        """Scan nested root dir and attach new files, delete all with clear"""

    def tree(self, root_name: str = "") -> _PathTree:
        """Apply Filter to Paths, create Nodes and build Tree"""


class SyncRegister(_Protocol):
    """Execute File System Operations supported by PathGuard"""

    mode: SyncMode

    def mirror_from_path(
        self, source: PathS, mode: SyncMode = SyncMode.IGNORE
    ) -> list[File]:
        """Copy external files from into local_root and add to registry"""

    def absorb_from_path(
        self, source: PathS, mode: SyncMode = SyncMode.IGNORE
    ) -> list[File]:
        """Move external files from into local_root and add to registry"""

    def mirror_from_registry(
        self, external: _Self, mode: SyncMode = SyncMode.IGNORE
    ) -> list[File]:
        """Copy files of external registry into local_root and attach"""

    def absorb_from_registry(
        self, external: _Self, mode: SyncMode = SyncMode.INCREMENT
    ) -> list[File]:
        """Move files of external registry into local_root and attach"""

    def clone_empty_registry(
        self,
        root_dir: _Path,
        /,
        *,
        exclude: set[str] | None = None,
        add_to_exclude: set[str] | None = None,
        exclude_unset: bool = False,
    ) -> _Self:
        """Get registry with same configuration, new local_root and No files"""


class Files[FileT: File = File, K: _cabc.Hashable = _Path](
    SyncRegister,
    ScanRegister,
    QueryRegister,
    FileRegister,
    _ListRegister[FileT, K],
    _Protocol,
):
    """Define the Shape of the FileSystem tracking Files"""
