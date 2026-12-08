"""
Provide Container for Files and Tools for FileSystem Operations

                                                       DependencyLevel[0]
"""

__all__: list[str] = [
    "FileRegistry",
]

from collections.abc import Hashable, Iterable
from pathlib import Path
from typing import Any

from ...brick.field import StrategyField
from ...brick.vault import ListVaultCore
from ...error import PathGuardError, RegistrySyncError
from ...port.files import File, FileRegister
from ...port.link import portlink
from ...util.path.guard import PathGuard


@portlink(FileRegister)
class FileRegistry[FileT: File, K: Hashable = Path](ListVaultCore[FileT, K]):
    """Provide basic registry access and confirmation"""

    root_dir: Path  # NEXT:

    _item_id = StrategyField(func=lambda item: item.path, bind_to_self=False)

    @property
    def files(self) -> list[FileT]:
        return self.vault

    @files.setter
    def files(self, value: Iterable[FileT | Path]) -> None:
        self.vault: list[FileT] = self._as_vault(value)

    def _create_local_file(self, *_, **__) -> FileT:
        """Derive class and override this to set file constructor"""
        raise NotImplementedError(f"Implement File Constructor for: {self}")

    #  LINE: -- FileRegister -- -- - -- -- - -- -- - -- -- - --

    def create_local_file(self, path: Path, /, *, strict: bool = True) -> FileT:
        """Ensure path is valid and create File with subhook constructor"""
        rel_path: Path = self.ensure_path(path)
        file: FileT = self._create_local_file(rel_path)
        if strict and not file.confirm(self.root_dir):
            raise RegistrySyncError("File Missing on Disk!", file=file)
        return file

    def ensure_path(self, path: Path, /) -> Path:
        """Confirm path exists inside root_dir and return its relative path."""
        target: Path = path if path.is_absolute() else self.root_dir / path
        try:
            return self.relative_to_root(target, strict=True)
        except (ValueError, PathGuardError) as error:
            raise RegistrySyncError(
                f"Invalid {path=}! Not inside {self.root_dir}!"
            ) from error

    def attach_from_path(self, path: Path, /, *, strict: bool = True) -> FileT:
        """Attach File that is already inside root_dir"""
        file: FileT = self.create_local_file(path, strict=strict)
        self.add(file)
        return file

    def relative_to_root(self, path: Path, /, *, strict: bool = True) -> Path:
        if not path.is_absolute():
            return path
        return PathGuard.relative(path, self.root_dir, strict=strict)

    def resolve(self, file: File | Path, /) -> Path:
        """Ensure Path (of File) is inside root_dir and provide full disk path"""
        relative: Path = (
            self.ensure_path(file) if isinstance(file, Path) else file.path
        )
        return self.root_dir / relative

    #  LINE: -- Path-Optimized Vault Hooks -- -- - -- -- - -- -- - -- --

    def _normalize(self, value: Any) -> FileT:
        """Allow adding Path/str directly alongside FileT instances"""
        if isinstance(value, str):
            return self.create_local_file(Path(value))
        if isinstance(value, Path):
            return self.create_local_file(value)
        return value
