"""
Compose and Ensure Paths independent of system or location

- Assemble from Defaults, Names, HomeSetup and any desired input
- Use PathGuard to ensure existence, uniqueness or writability
                                                       DependencyLevel[1]
"""

__all__: list[str] = [
    "SstPaths",
]

from pathlib import Path
from typing import Any
from typing import Unpack as _U  # noqa:N814

from ...brick import reflect
from ...forge.view import Rich, Str, view
from ...forge.view.factory import dto_factory
from ...port.config import (
    Defaults,
    Homes,
    Names,
    Paths,
)
from ...port.event._dto import CliDTO
from ...port.link import portlink
from ...util.path import ModuleTypes
from ...util.path._search import any_root
from ...util.path.guard import ModuleGuard, PathGuard
from ._defaults import SstDefaults
from ._names import SstNames

ModuleGuard.Path.parse("my.path:Attr")


@portlink(Paths)
@view(Rich.MODULE, Str.SHORT)
class SstPaths[D: Defaults = SstDefaults, N: Names = SstNames]:
    def __init__(self, defaults: D, names: N, homes: Homes):
        self._defaults: D = defaults
        self._names: N = names
        self.homes: Homes = homes

    @PathGuard.Dir
    def project_root(self) -> Path:
        return self.homes.root

    @PathGuard.Dir
    def config_dir(self) -> Path:
        return self.homes.config

    @PathGuard.Dir
    def log_dir(self) -> Path:
        return self.homes.log

    @PathGuard.Dir
    def data_dir(self) -> Path:
        return self.homes.data

    @PathGuard.Dir
    def plot_dir(self) -> Path:
        return self.project_root / self._names.plot_dir

    @PathGuard.Dir
    def state_dir(self) -> Path:
        return self.homes.state

    def dot_env(self) -> Path:
        return PathGuard.file(
            target=self.dot_env_unconfirmed,
            default_content=self._defaults.dot_env_content,
        )

    @property
    def dot_env_unconfirmed(self) -> Path:
        return self.config_dir / ".env"

    @PathGuard.unique(ensure_parent=True)
    def summary_file(self, suffix: str = "md") -> Path:
        filename: str = self._names.summary_file(suffix=suffix)
        # LATER: make this option: return self.data_dir / filename
        return any_root() / "data" / filename

    def scanner_cache(self, root: Path | None = None, suffix=".db") -> Path:
        """Work around DiskCache Folder requirement..."""
        print(f"{self.project_root=}")
        dir: Path = root or self.state_dir
        return dir / f"{self._names.scanner_cache_file}{suffix}"

    def stub_dir(self, target: Any, /, **tkw: _U[ModuleTypes.DirInput]) -> Path:
        """
        Prepare the _stubs directory for a package, module, or Path

        Ignore additional kwargs and set defaults:

        - package: None
        - subfolder: _stub
        """  # MOVE: header on port.config.Config protocol
        root: Path = ModuleGuard.root(target, tkw.get("package"))
        return PathGuard.dir(root / tkw.get("subfolder", "_stub"))

    def stub_file(
        self, target: Any, /, prefix: str, **tkw: _U[ModuleTypes.FullInput]
    ) -> Path:
        """
        Create Single StubFile Path and ensure Backup and Writable

        Forward kwargs and set default for backup: None == False
        """  # MOVE: header on port.config.Config protocol

        stub_dir: Path = self.stub_dir(target, **tkw)
        stub_name = f"_{prefix.lower()}.pyi"  # CHECK: something after prefix?
        # LATER: add stub_name to self._names
        stub_file: Path = stub_dir / stub_name

        return PathGuard.backup(stub_file) if tkw.get("backup") else stub_file

    def init_stub_file(
        self, target: Any, /, **tkw: _U[ModuleTypes.InitInput]
    ) -> Path:
        """
        Create __init__ Stub File Path and ensure Backup and Writable

        Forward kwargs and set default for backup: None == False
        """  # MOVE: header on port.config.Config protocol

        stub_dir: Path = self.stub_dir(target, subfolder="", **tkw)
        stub_file: Path = stub_dir / "__init__.pyi"

        return PathGuard.backup(stub_file) if tkw.get("backup") else stub_file

    def __cli__(self) -> CliDTO:
        # LATER: selection of (active) Paths? PathTableDTO?
        # TODO: fix self.homes, rendered flat
        return dto_factory.panel(
            reflect.cli(self.homes),
            # TODO: this pattern to views
            title=f"{self}",
            topic=reflect.rich(self),
        )

    def __repr__(self) -> str:
        # TODO: figure out which paths to print
        return f"{self}[{self.homes!r}]"

    # TODO:
    # def __log__(self) -> LogDTO:
    #     return dto_factory.log(f"Status of {self}", members=self._members())
