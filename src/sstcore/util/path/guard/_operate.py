"""
File System Operations

- Transfer: from source to target
- Delete: from target to ...

                 DependencyLevel.sstcore.util.path.guard[c.4.3.0.3]
"""


# TODO: create tests for this!
# - when everything works, run _atomic on them

__all__: list[str] = [  # LATER: what about Rotate,Trash,.. functor instances?
    "TransferStrategy",
    "check_sync_mode",
    "DeleteStrategy",
    # transfer
    "rotate",
    "copy",
    "hardlink",
    "symlink",
    # delete
    "remove",
    "trash",
    "prune",
]

from pathlib import Path
from typing import Never

from loguru import logger

from ....brick.call import castarg
from ....brick.field import StrategyField
from ....brick.reflect import clsname
from ....error import PathGuardError, PathGuardReason
from ....forge.func import SafeFunctor
from ....port.files import SyncMode
from ....port.functorial import ErrorPolicy
from ....port.inspecting import LspViolation
from ....port.link import portlink
from ....port.modulepath import DotPath
from .._pathcast import PathArg
from .._pathcast import PathTypes as _PT  # noqa:N814
from . import _ensure, _increment


def check_sync_mode(target: _PT.TargetPath, mode: SyncMode) -> Path:
    """Provide SyncMode Path that is valid to write or Raise"""

    if not target.exists():
        _ensure._dir_logic(target.parent)
        return target

    match mode:
        case SyncMode.OVERRIDE:
            return target

        case SyncMode.INCREMENT:
            return _increment.unique_candidate(target, ensure_parent=True)

        case SyncMode.IGNORE:
            raise PathGuardError(PathGuardReason.SYNC, target=target)
    raise


#  LINE: -- Functors -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PathStrategy[**Args, Result](SafeFunctor[Args, Result]):
    """Intermediate Base"""

    def _format_name(self, name: str = "") -> str:
        return f"PathGuard::{name or super()._format_name()}"


@portlink.tap.trace
class TransferStrategy(PathStrategy[[Path, Path], Path]):
    """Execute Transfer Operation in Safe Environment"""

    def synced(self, source: Path, target: Path, mode: SyncMode) -> Path:
        """Apply SyncMode and Transfer Source to confirmed Target"""
        return self(source, check_sync_mode(target, mode))


@portlink.tap.trace
class DeleteStrategy(PathStrategy[[Path], bool]):
    """Execute Delete Operation in Safe Environment"""

    @StrategyField(bind_to_self=True, tolerance=LspViolation.ZERO)
    # @StrategyField(bind_to_self=True, tolerance=LspViolation.FUNCTOR_SLOT)
    def _catch(self, error: Exception, target: PathArg) -> bool:
        logger.warning(f"{self.__name__}: {clsname(error)}", error, target)
        return False


#  LINE: -- Function Primitives -- -- - -- -- - -- -- - -- -- - -- -- - -- --


#  INFO: -- transfer -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _rotate(source: Path, target: Path) -> Path:
    """Move Source to Target and if reset: Create empty File or Dir"""
    return source.rename(target)


def _copy(source: Path, target: Path) -> Path:
    """Copy Source to Target"""
    return source.copy(target)


def _symlink(source: Path, target: Path) -> Path:
    """Create Absolute Symlink at Target Pointing to Source"""
    target.symlink_to(source)
    return target


def _hardlink(source: Path, target: Path) -> Path:
    """Create Hardlink at Target Pointing to Source"""
    target.hardlink_to(source)
    return target


def _handle_hardlink(error: Exception, source: Path, target: Path) -> Never:
    if isinstance(error, OSError):
        raise PathGuardError(
            PathGuardReason.HARDLINK,
            source=source,
            target=target,
            caught=error,
        ) from error
    else:
        raise error


#  INFO: -- delete -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _remove(path: Path):
    if path.is_dir():
        import shutil  # LATER: upgrade with pathlib?

        shutil.rmtree(path)
    else:
        path.unlink()
    return True


def _trash(path: Path):
    from send2trash import send2trash

    send2trash(path)


#  LINE: -- Functor Instantiation -- -- - -- -- - -- -- - -- -- - -- -- - -- --


#  INFO: -- transfer -- -- - -- -- - -- -- - -- -- - -- -- - -- --


Symlink = TransferStrategy(
    name="Simlink",
    call=_symlink,
    policy=ErrorPolicy.RE_RAISE,
)
Copy = TransferStrategy(
    name="Copy",
    call=_copy,
    policy=ErrorPolicy.RE_RAISE,
)
Rotate: TransferStrategy = TransferStrategy(
    name="Rotate",
    call=_rotate,
    policy=ErrorPolicy.RE_RAISE,
)
Hardlink = TransferStrategy(
    name="Hardlink",
    call=_hardlink,
    catch=_handle_hardlink,  # AI: here the error gets lost...
    policy=ErrorPolicy.RE_RAISE,
)


#  INFO: -- delete -- -- - -- -- - -- -- - -- -- - -- -- - -- --


Remove = DeleteStrategy(
    name="Remove",
    call=_remove,
    policy=ErrorPolicy.LOG_AND_CONTINUE,
)
Trash = DeleteStrategy(
    name="Trash",
    call=_trash,
    policy=ErrorPolicy.LOG_AND_CONTINUE,
)


#  LINE: -- Assemble -- -- - -- -- - -- -- - -- -- - -- -- - -- --

# TASK: collapse this even more, castarg on functor, functor on PathGuard

#  INFO: -- transfer -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@castarg
def rotate(
    source: _PT.SourcePath,
    target: _PT.TargetPath,
    mode: SyncMode = SyncMode.INCREMENT,
    reset: bool = False,  # LATER: accept default file
) -> Path:

    is_directory: bool = source.is_dir()  # store for reset logic
    transferred: Path = Rotate.synced(source, target, mode=mode)

    if reset:
        if is_directory:
            source.mkdir()
        else:
            source.touch()

    return transferred


@castarg
def copy(
    source: _PT.SourcePath,
    target: _PT.TargetPath,
    mode: SyncMode = SyncMode.INCREMENT,
) -> Path:
    return Copy.synced(source, target, mode=mode)


def backup(target: Path, /, suffix: str = ".bak") -> Path:
    # CHECK: new function, add to stub
    if not target.exists():  # CHECK: how does it behave without?
        return target

    suffix: DotPath | str = DotPath.merge(*target.suffixes, suffix)
    return copy(
        source=target,
        target=target.with_suffix(suffix),  # CHECK: covers multi suffixes?
        mode=SyncMode.INCREMENT,
    )


@castarg
def symlink(
    source: _PT.ResolvedSource,
    target: _PT.TargetPath,
    mode: SyncMode = SyncMode.INCREMENT,
) -> Path:
    return Symlink.synced(source, target, mode=mode)


@castarg
def hardlink(
    source: _PT.SourcePath,
    target: _PT.TargetPath,
    mode: SyncMode = SyncMode.INCREMENT,
) -> Path:
    return Hardlink.synced(source, target, mode=mode)


#  INFO: -- delete -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@castarg
def remove(target: _PT.TargetPath) -> bool:
    """Remove file or folder at target location"""
    return Remove(target)


@castarg
def trash(target: _PT.TargetPath) -> bool:
    """Move file or folder at target location to system trash"""
    return Trash(target)


@castarg
def prune(
    base_target: _PT.TargetPath, remaining: int = 5, *, use_trash: bool = False
) -> list[Path]:
    """Prune files of incremental PathName Sequence until remaining"""

    if len(sequence := _increment.find_sequence(base_target)) <= remaining:
        return []

    _prune_strategy = trash if use_trash else remove

    return [
        path  #
        for path in sequence[remaining:]
        if _prune_strategy(path)
    ]
