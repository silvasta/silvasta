"""
Provide Container for Files and Tools for FileSystem Operations

                                                       DependencyLevel[0]
"""

# TASK: test this, together with ListVault, inside sachmis

__all__: list[str] = [
    "FileSyncMixin",
]


from collections.abc import Hashable
from functools import singledispatchmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

from loguru import logger
from pydantic import BaseModel

from ...error import NotImplementedDispatchError
from ...port.empty import Ghost
from ...port.files import File, PathS, SyncMode, SyncRegister
from ...port.link import portlink
from ...util.path.guard import PathGuard
from ...util.path.guard._operate import Copy, Rotate, TransferStrategy
from ._scan import FileScanMixin

_SyncBase = FileScanMixin if TYPE_CHECKING else Ghost


@portlink(SyncRegister)
class FileSyncMixin[FileT: File, K: Hashable = Path](_SyncBase[FileT, K]):
    """Execute File System Operations supported by PathGuard"""

    mode: PathGuard.SyncMode = SyncMode.IGNORE  # LATER: PolicyField?

    def mirror_from_path(
        self, source: PathS, mode: SyncMode = SyncMode.IGNORE
    ) -> list[FileT]:
        """Copy external files from into local_root and add to registry"""
        self.mode: SyncMode = SyncMode.resolve(mode)
        return self._sync_external_files(
            source,
            transfer_strategy=TransferStrategy(
                func=PathGuard.copy, name="Copy"
            ),
        )

    def absorb_from_path(
        self, source: PathS, mode: SyncMode = SyncMode.IGNORE
    ) -> list[FileT]:
        """Move external files from into local_root and add to registry"""
        self.mode: SyncMode = SyncMode.resolve(mode)
        return self._sync_external_files(
            source,
            transfer_strategy=PathGuard.rotate,  # LATER:
        )

    def mirror_from_registry(
        self, external: Self, mode: SyncMode = SyncMode.IGNORE
    ) -> list[FileT]:
        """Copy files of external registry into local_root and attach"""
        self.mode: SyncMode = SyncMode.resolve(mode)
        return self._sync_registry(external, transfer_strategy=Copy)

    def absorb_from_registry(
        self, external: Self, mode: SyncMode = SyncMode.INCREMENT
    ) -> list[FileT]:
        """Move files of external registry into local_root and attach"""
        self.mode: SyncMode = SyncMode.resolve(mode)
        return self._sync_registry(external, transfer_strategy=Rotate)  # LATER:

    ### -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- --
    ### Workers
    ### -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- --

    @singledispatchmethod
    def _sync_external_files(
        self,
        source: Path | list[Path],
        transfer_strategy: TransferStrategy,
    ) -> list[FileT]:
        """Mirror or Absorb external file source, dispatch file or dir"""
        raise NotImplementedDispatchError(source, transfer_strategy)

    @_sync_external_files.register
    def _(
        self,
        source: list,
        transfer_strategy: TransferStrategy,
    ) -> list[FileT]:
        """Concat multiple file sources"""
        return [
            file
            for path in source
            for file in self._sync_external_files(
                source=path,
                transfer_strategy=transfer_strategy,
            )
        ]

    @_sync_external_files.register
    def _(
        self,
        source: Path,
        transfer_strategy: TransferStrategy,
    ) -> list[FileT]:
        """Mirror or Absorb external file source, dispatch file or dir"""

        if source.is_dir():
            temp_registry: Self = self.clone_empty_registry(source)
            temp_registry.attach_local_files()
            return self._sync_registry(
                external=temp_registry,
                transfer_strategy=transfer_strategy,
            )
        if source.is_file():
            if file := self._fetch_external_file(
                source,
                transfer_strategy=transfer_strategy,
            ):
                return [file]

        action: str = getattr(transfer_strategy, "__name__", "Task")
        logger.error(f"Nothing to do for {action}! Invalid path: {source=}")
        return []

    def _sync_registry(
        self,
        external: Self,
        transfer_strategy: TransferStrategy,
    ) -> list[FileT]:
        """Attach data from external registry"""
        new_files: list[FileT] = [
            new_file
            for file in external.files
            if (
                new_file := self._fetch_external_file(
                    source=external.root_dir / file.path,
                    new_local_path=file.path,
                    transfer_strategy=transfer_strategy,
                )
            )
        ]
        logger.info(f"Files attached: {len(new_files)=}")
        return new_files

    def _fetch_external_file(
        self,
        source: Path,
        transfer_strategy: TransferStrategy,
        new_local_path: Path | str | None = None,
    ) -> FileT | None:
        """Copy or Move file into local_root and load new File into registry"""
        # CHECK: something looks strange... SyncMode still needed?

        target: Path = self.root_dir / (new_local_path or source.name)

        if result := transfer_strategy.synced(source, target, mode=self.mode):
            if self.mode == SyncMode.OVERRIDE:
                self.clear(result)
            return self.attach_from_path(result)

        if self.mode == SyncMode.IGNORE:
            logger.debug(f"skipping existing file: {target.name}")
            return None

        if self.mode == SyncMode.OVERRIDE:
            self.clear(target)

        return self.attach_from_path(target)

    #  LINE: -- clone -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def clone_empty_registry(
        self,
        root_dir: Path,
        /,
        *,
        exclude: set[str] | None = None,
        add_to_exclude: set[str] | None = None,
        exclude_unset=False,
    ) -> Self:
        """Get registry with same configuration, new local_root and No files"""

        # TODO: clean up

        if isinstance(self, BaseModel):
            base_exclude = {"vault", "files", "root_dir"}
            effective_exclude = (
                base_exclude if exclude is None else set(exclude)
            )
            if add_to_exclude:
                effective_exclude |= add_to_exclude

            cloned_data: dict[str, Any] = self.model_dump(
                exclude=effective_exclude,
                exclude_unset=exclude_unset,
                mode="python",
            )
            cloned: Self = type(self)(root_dir=root_dir, **cloned_data)
        else:
            cloned: Self = type(self)(root_dir=root_dir)  # ty: ignore
            cloned.mode = self.mode

        cloned.policy = self.policy
        cloned.ident = self.ident
        if (filter := self.__dict__.get("_filter")) is not None:
            cloned.filter = filter
        return cloned
