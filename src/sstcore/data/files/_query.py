"""
Provide Container for Files and Tools for FileSystem Operations

                                                       DependencyLevel[1]
"""

from collections.abc import Hashable

__all__: list[str] = [
    "FileQueryMixin",
]

from pathlib import Path
from typing import TYPE_CHECKING

from ...port.empty import Ghost
from ...port.files import File, QueryRegister
from ...port.link import portlink
from ._base import FileRegistry

_QueryBase = FileRegistry if TYPE_CHECKING else Ghost


@portlink(QueryRegister)
class FileQueryMixin[FileT: File, K: Hashable = Path](_QueryBase[FileT, K]):
    """Provide basic registry access and confirmation"""

    @property
    def names(self) -> list[str]:
        return [file.name for file in self.files]

    @property
    def has_duplicated_names(self) -> bool:
        return len(self.names) < len(self.files)

    @property
    def has_duplicated_paths(self) -> bool:
        return len(self.paths()) < len(self)

    def paths(self, resolve: bool = False) -> set[Path]:
        return {
            self.resolve(file) if resolve else file.path
            for file in self._iter_items()
        }

    def by_name(self, name: str, /) -> list[FileT]:
        return self.find(lambda file: file.name == name)

    def by_keywords(self, keywords: set[str], /) -> list[FileT]:
        return self.find(lambda file: bool(keywords & file.keywords))  # CHECK:

    def by_path(self, path: Path | str, /) -> list[FileT]:
        return self.find(path)

    def confirmed(self, local_dir: Path | None = None, /) -> list[FileT]:
        return self._check_file_status(local_dir, expected=True)

    def unconfirmed(self, local_dir: Path | None = None, /) -> list[FileT]:
        return self._check_file_status(local_dir, expected=False)

    def _check_file_status(
        self, local_dir: Path | None = None, *, expected: bool = True
    ) -> list[FileT]:
        """Provide Check for Existance / Non-Existance"""
        target_dir: Path = local_dir or self.root_dir
        return [
            file
            for file in self._iter_items()
            if file.confirm(target_dir) is expected
        ]
