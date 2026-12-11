"""
Create loader for System and collect loader of all Components

- System
  + plus Mixin for easy application
- ConfigManager
- EventBus
                                                       DependencyLevel[3]
"""

from ..system.config._paths import SstPaths
from ..system.config._settings import SstSettings

__all__: list[str] = [
    "sst_config_loader",
    "sst_bus_loader",
    "sst_system_loader",
    "SystemMixin",
]


from pathlib import Path
from typing import Protocol, Unpack

from ..port.config import Config, Defaults, Names, Paths, Settings
from ..port.event import BusRegistration, EventBus
from ..port.event._emit import Emit, LogEmit
from ..port.event._name import EventName
from ..port.link import portlink
from ..port.printer import Print
from ..port.system import (
    BusInput,
    BusLoader,
    CliSystem,
    CliSystemInput,
    ConfigLoader,
    SystemLoader,
    _ConfigLateInput,
)
from ._core import System
from .config import ConfigManager, HomeSetup
from .event import Bus

type S[D: Defaults, N: Names] = type[Settings[D, N]]
type P[D: Defaults, N: Names] = type[Paths[D, N]]


def sst_config_loader[D: Defaults, N: Names](
    # TASK: Apply ParamSpec for input parsing?
    settings_cls: S[D, N] | None = None,
    paths_cls: P[D, N] | None = None,
    project_name: str = "sstcore",
    project_root: Path | None = None,
    home_setup: HomeSetup = HomeSetup.PROJECT,
) -> ConfigLoader:
    """Prepare Loader function ready to setup ConfigManager"""
    _settings_cls = settings_cls or SstSettings
    _paths_cls = paths_cls or SstPaths

    def config_loader(  # CLI input
        **spec: Unpack[_ConfigLateInput],
    ) -> Config:  # LATER: narrow by outer input...
        spec.setdefault("home_setup", home_setup)
        return ConfigManager.bootstrap(
            settings_cls=_settings_cls,
            paths_cls=_paths_cls,
            project_name=project_name,
            project_root=project_root,
            **spec,
        )

    return config_loader


def sst_bus_loader(
    bus_registration: BusRegistration | None = None,
    use_default_registration=True,
) -> BusLoader:
    """Prepare Loader function ready to setup EventBus"""

    def bus_loader(**spec: Unpack[BusInput]) -> EventBus:
        return Bus.ready(  # LATER: narrow by outer input...
            **BusInput(
                **spec,  # no args in inner loader intended...
                bus_registration=bus_registration,
                use_default_registration=use_default_registration,
            )
        )

    return bus_loader


def sst_system_loader(**spec: Unpack[CliSystemInput]) -> SystemLoader:
    """Prepare Loader function ready to setup System"""

    def system_loader(**cli_args: Unpack[CliSystemInput]) -> CliSystem:
        return System.boot(**{**spec, **cli_args})

    return system_loader


class _SystemMixing(Protocol):
    @property
    def config(self) -> Config: ...
    @property
    def print(self) -> Print: ...
    @property
    def emit(self) -> Emit: ...
    @property
    def log(self) -> LogEmit: ...


@portlink(_SystemMixing)
class SystemMixin[C: Config = Config, E: Emit = Emit]:
    """Exfiltrate and Provide the Core Tools of the System"""

    def __init__(
        self,
        system: CliSystem[C, E],
        # IMPORTANT: make event optional!
        event: EventName,  # TODO: EventPattern
        sender: str = "",
        /,
    ):
        """Install the System abilities for the target class"""
        self.system: CliSystem[C, E] = system
        self.log: LogEmit = self.emit.make(
            event=event,
            sender=sender or type(self).__name__,
        )

    @property
    def config(self) -> C:
        """Provide the project specific ConfigManager"""
        return self.system.config

    @property
    def emit(self) -> E:
        """Provide the project specific Emitter"""
        return self.system.emitter

    @property
    def print(self) -> Print:
        """Provide the (project specific) Printer"""
        return self.system.printer
