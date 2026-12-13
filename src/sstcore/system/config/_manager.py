"""
Orchestrate Config and Settings

- Launch bootstrap, home setup and govern results
- Load and save Settings from and to file
- Provide access to Defaults, Names and Paths

Usage in Projects:
  - Create custom components (mainly fill Defaults, Names and Paths)
  - Launch with config_loader, collect instance if desired
  - Access by instance or global singleton, forget about this setup

                                                       DependencyLevel[2]
"""

__all__: list[str] = [
    "ConfigManager",
]

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Self, Unpack

from dotenv import load_dotenv
from loguru import logger

from ...brick import reflect
from ...brick.time import day_count
from ...forge.view import Rich, Str, view
from ...forge.view.factory import dto_factory
from ...port import config as _sstport
from ...port.config import LogData, ProjectInformation
from ...port.event._dto import CliDTO, LogDTO
from ...port.link import portlink
from ...port.system import ConfigInput, ConfigSpec
from ...util.log import LogParam, setup_logging
from ...util.path import ProjectInfo
from ._defaults import SstDefaults
from ._homes import SstHomes
from ._names import SstNames
from ._paths import SstPaths
from ._settings import SstSettings


@portlink(_sstport.Config)
@view(Rich.MODULE, Str.SHORT)
class ConfigManager[
    D: _sstport.Defaults = SstDefaults,
    N: _sstport.Names = SstNames,
    P: _sstport.Paths = SstPaths,
    S: _sstport.Settings = SstSettings,
]:
    def __init__(self, settings: S, paths: P, info: ProjectInfo):
        self._starttime: datetime = datetime.now(UTC)

        self.settings: S = settings
        self.paths: P = paths

        self.project_info: ProjectInformation = info
        self._env_loaded = False

    @classmethod
    def bootstrap(cls, **data: Unpack[ConfigInput]) -> Self:
        spec: ConfigSpec[D, N] = ConfigSpec(**data)

        info: ProjectInformation = ProjectInfo.collect(
            spec.project_name  # LATER: distribution_name?
        )
        homes: _sstport.Homes = SstHomes.from_setup(
            spec.home_setup, spec.project_root, info.name
        )

        config_file: Path = spec.setting_file or homes.config / "settings.json"
        settings_cls: type[S] = spec.settings(default=SstSettings)  # ty:ignore FIX:

        if config_file.exists():
            settings: S = settings_cls.load(file=config_file)
        else:
            settings: S = settings_cls(
                file=config_file,
                log=LogParam(log_dir=homes.log, log_file_stem=info.name),
            )
        paths_cls: type[P] = spec.paths(default=SstPaths)  # ty:ignore FIX:
        paths: P = paths_cls(settings.defaults, settings.names, homes)

        return cls(settings, paths, info)

    def save_settings(self, file: Path | None = None) -> None:
        self.settings.save(file or self.settings.file)
        logger.info(f"Settings saved to: {self.settings.file}")

    @property
    def names(self) -> N:
        return self.settings.names

    @property
    def defaults(self) -> D:
        return self.settings.defaults

    def launch_log_setup(
        self, verbose: bool = False, quiet: bool = False
    ) -> LogData:
        param: LogData = self.settings.log.evolve(verbose=verbose, quiet=quiet)
        self.log_result: LogData = setup_logging(param)
        return self.log_result

    @property
    def dom(self) -> int:
        return day_count()

    @property
    def starttime(self) -> str:
        return self._starttime.strftime(self.defaults.timestamp_format)

    @property
    def duration(self) -> timedelta:
        return datetime.now(UTC) - self._starttime

    @property
    def timestamp(self) -> str:
        return datetime.now(UTC).strftime(self.defaults.timestamp_format)

    def from_env(self, key: str, default: str | None = None) -> str:
        if not self._env_loaded:  # LATER: this as Field!??
            load_dotenv(self.paths.dot_env())
            self._env_loaded = True
        if (var := os.getenv(key)) is not None:
            return var
        if default is None:
            raise ValueError(f"Missing {key=} in os.env despite loaded .env")
        return default

    def __cli__(self) -> CliDTO:
        _header_topic = reflect.rich(self)
        return dto_factory.panel(
            *self._members(),
            title=f"{self}",
            topic=reflect.rich(self),
        )

    def _members(self):
        return [self.defaults, self.names, self.paths, self.settings]

    def __repr__(self) -> str:
        # LATER: format spec  for multiline and full repr/str of objects
        return f"{self}[{', '.join(repr(m) for m in self._members())}]"

    def __log__(self) -> LogDTO:
        # TODO: this pattern to views
        return dto_factory.log(f"Status of {self}", members=self._members())
