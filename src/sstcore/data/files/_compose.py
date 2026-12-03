# /home/silvan/sstcore/src/sstcore/data/files/_compose.py
"""
Compose Plain-Python and Pydantic File Registries from Shared Core

                                                       DependencyLevel[4]
"""

__all__: list[str] = [
    "SstFilesCore",
    "SstFiles",
    "ModelFilesMixin",
    "BaseModelFiles",
]

from collections.abc import Hashable, Iterable
from pathlib import Path
from typing import Any

from pydantic import AliasChoices, BaseModel, Field, field_validator

from ...brick.field import PolicyField
from ...brick.vault import ListVault
from ...port.files import File, Files, SyncMode
from ...port.filter import PathFiltering
from ...port.link import portlink
from ...port.register import RegistryTypes as _RT  # noqa: N814
from ...port.register import VaultPolicy
from ._base import FileRegistry
from ._file import SstFile
from ._query import FileQueryMixin
from ._scan import FileScanMixin
from ._sync import FileSyncMixin


@portlink(Files)  # ty:ignore FIX:
class SstFilesCore[FileT: File = SstFile, K: Hashable = Path](
    FileSyncMixin[FileT, K],
    FileScanMixin[FileT, K],
    FileQueryMixin[FileT, K],
    FileRegistry[FileT, K],
):
    """Constructor-free, BaseModel-free composition of the full Files port"""


@portlink(Files)  # ty:ignore FIX:
class SstFiles[FileT: File = SstFile, K: Hashable = Path](
    SstFilesCore[FileT, K], ListVault[FileT, K]
):
    """Default Plain-Python Files Registry"""

    mode: SyncMode = SyncMode.IGNORE

    def _create_local_file(self, path: Path, /) -> FileT:
        return SstFile(path=path)  # ty:ignore FIX:

    def __init__(
        self,
        root_dir: Path | None = None,
        initial: Iterable[FileT | Path] | None = None,
        *,
        ident: _RT.Ident[FileT] | None = None,
        policy: VaultPolicy | None = None,
        mode: SyncMode = SyncMode.IGNORE,
        filter: PathFiltering | None = None,
    ) -> None:
        self.root_dir: Path = Path.cwd() if root_dir is None else root_dir
        self.mode: SyncMode = SyncMode.resolve(mode)
        if filter is not None:
            self.filter = filter
        super().__init__(initial, ident=ident, policy=policy)


class ModelFilesMixin:
    """Bridge ListVaultCore cleanly onto any Pydantic BaseModel"""

    policy = PolicyField(VaultPolicy)
    # mode: SyncMode = SyncMode.IGNORE

    __init__ = BaseModel.__init__

    def __setattr__(self, name: str, value: Any) -> None:
        _private_attrs = getattr(self, "__pydantic_private__", None) or ()
        if name.startswith("_") and name not in _private_attrs:
            object.__setattr__(self, name, value)
            return
        super().__setattr__(name, value)

    @field_validator("mode", mode="before", check_fields=False)
    @classmethod
    def _resolve_sync_mode(cls, value: Any) -> SyncMode:
        if isinstance(value, SyncMode):
            return value
        return SyncMode.resolve(value)


class BaseModelFiles[FileT: SstFile = SstFile, K: Hashable = Path](
    ModelFilesMixin,
    BaseModel,
    SstFilesCore[FileT, K],
):
    """Pydantic-backed Files Registry base with full ListVault + Register support"""

    root_dir: Path = Field(default_factory=Path.cwd)
    vault: list[FileT] = Field(
        default_factory=list,
        validation_alias=AliasChoices("vault", "files"),
    )
    mode: SyncMode = SyncMode.IGNORE

    def _create_local_file(self, path: Path) -> FileT:
        return SstFile(path=path)  # ty:ignore FIX:
