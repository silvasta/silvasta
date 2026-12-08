"""
Provide Container for Files and Tools for FileSystem Operations

                                                       DependencyLevel[0]
"""

__all__: list[str] = [
    "FileScanMixin",
]

from collections.abc import Hashable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Self

from loguru import logger

from ...port.empty import Ghost
from ...port.files import File, ScanRegister
from ...port.filter import PathFiltering
from ...port.link import portlink
from ...port.scanner import FolderScanning
from ...port.tree import PathTree
from ...util.filter import ProjectFilter
from ...util.scan import FolderScanner
from ...util.tree import build_path_tree
from ._query import FileQueryMixin

_ScanBase = FileQueryMixin if TYPE_CHECKING else Ghost

SCANNER: str = "_scanner"  # LATER: setup proper fields
FILTER: str = "_filter"  # LATER: setup proper fields


@portlink(ScanRegister)
class FileScanMixin[FileT: File, K: Hashable = Path](_ScanBase[FileT, K]):
    """Setup scanner, load directories and build tree"""

    @property
    def scanner(self) -> FolderScanning:
        if SCANNER not in self.__dict__:
            # LATER: check congruence of root_dir?
            # if getattr(scn, "scan_root", None) != self.root_dir:
            self.scanner: FolderScanning = self._create_scanner()
        return self.__dict__[SCANNER]

    @scanner.setter
    def scanner(self, value: FolderScanning) -> None:
        self.__dict__[SCANNER] = value

    # TODO: Field for Scanner + Filter

    @property
    def filter(self) -> PathFiltering:
        if FILTER not in self.__dict__:
            self.filter: PathFiltering = self._create_path_filter()
        return self.__dict__[FILTER]

    @filter.setter
    def filter(self, value: PathFiltering) -> None:
        """Set new Filter and reset Scanner"""
        self.__dict__[FILTER] = value
        self.__dict__.pop(SCANNER, None)

    def _create_scanner(
        self, path_filter: PathFiltering | None = None
    ) -> FolderScanning:
        """Subhook for default Scanner creation"""
        if path_filter is not None:
            self.filter: PathFiltering = path_filter
        return FolderScanner(scan_root=self.root_dir, filter=self.filter)

    def _create_path_filter(self) -> PathFiltering:
        """Subhook for default Filter creation"""
        return ProjectFilter()

    #  LINE: -- SyncRegister Methods -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def scan_local_dir(self) -> list[Path]:
        return self.scanner.get_files()

    def walk_from_root(self) -> Iterator[Path]:
        yield from self.scanner.walk()

    @classmethod
    def sprout_at(cls, scan_root: Path) -> Self:
        """Establish Registry at target dir and create with all files scanned"""
        registry: Self = cls(root_dir=scan_root)  # ty:ignore
        registry.attach_local_files()
        return registry

    def attach_local_files(self, *, clear: bool = False) -> list[FileT]:
        """Scan nested root dir and attach new files, delete all with clear"""
        if clear:
            removed: list[FileT] = self.clear()
            logger.debug(f"Deleted {len(removed)} files")
        existing_paths: set[Path] = self.paths()
        return [
            self.attach_from_path(path)
            for path in self.walk_from_root()
            if self.relative_to_root(path, strict=False) not in existing_paths
        ]

    def tree(self, root_name: str = "") -> PathTree:  # LATER:  SstFileTree?
        return build_path_tree(
            paths=self.filter(self.paths()),
            root_name=root_name or self.root_dir.name,
        )
