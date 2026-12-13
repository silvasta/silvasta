"""
Define the Shape of the System

- Central Layer of the Core Orchestration

Combine Boot, Interface and Distribution:
- Bus: Handler and Emit
- Config: Settings and Paths
- Print: Nice UX and DX

System: The sst Director
                                   DependencyLevel.sstcore.port[10]
"""

__all__: list[str] = [
    "SstSystem",
    "CliSystem",
    "SystemLoader",
    "SystemLoading",
    #
    "CliSystemInput",
    "SystemLoaderInput",
    "SystemBootParam",
    "CliSystemSpec",
    "CliSystemComponents",
    "SystemBootSpec",
    # config
    "ConfigLoader",
    "ConfigLoading",
    "ConfigSetupInput",
    "ConfigInput",
    "ConfigSpec",
    # bus
    "BusLoader",
    "BusInput",
    "BusSpec",
]


import typing as _typing
from pathlib import Path as _Path
from typing import Unpack as _U  # noqa:N814

from . import config as _config
from .config import Config as _Config
from .event import BusRegistration as _BusRegistration
from .event import EventBus as _EventBus
from .event._emit import Emit as _Emit
from .printer import Print as _Print
from .structures import ParamSpec as _ParamSpec


class SstSystem(_typing.Protocol):
    """Any System must fulfill: ___"""

    @property
    def bus(self) -> _EventBus:
        """Provide Global Wiring"""

    @classmethod
    def boot(cls) -> _typing.Self:
        """Boot without Input"""


class CliSystem[Config: _Config, Emit: _Emit](SstSystem, _typing.Protocol):
    """The SstSystem provides ..."""

    @property
    def config(self) -> Config:
        """Provide the local ConfigManager"""

    @property
    def emitter(self) -> Emit:
        """Provide the local Emitter"""

    @property
    def printer(self) -> _Print:
        """Provide the Visualizer"""

    @classmethod
    def boot(cls, **data: _U[SystemBootParam]) -> _typing.Self:
        """Accept Changes and Provide the full Infrastructure"""


#  LINE: -- Loader -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SystemLoader[SysT: SstSystem](_typing.Protocol):
    """Boot the System with or without provided args"""

    def __call__(self, **param: _U[CliSystemInput]) -> SysT:
        """Accept the predefined TypedKwargs"""


class SystemLoading[SysT: CliSystem](_typing.Protocol):
    """Bind the tools to the system and make it ready to boot"""

    def __call__(self, **spec: _U[SystemLoaderInput]) -> SystemLoader[SysT]:
        """Accept the predefined TypedKwargs"""


class ConfigLoader[Config: _Config](_typing.Protocol):
    """Prepare the Configmanager bootstrap with all 4 components"""

    def __call__(self, **options: _U[ConfigInput]) -> Config:
        """Accept the predefined TypedKwargs"""


class ConfigLoading[
    Defaults: _config.Defaults,
    Names: _config.Names,
    Paths: _config.Paths,
    Settings: _config.Settings,
](_typing.Protocol):
    """Bind Static Project Config and Provide CLI-ready ConfigLoader"""

    def __call__(
        self,
        **setup: _U[ConfigSetupInput[Defaults, Names]],
    ) -> ConfigLoader[_Config[Defaults, Names, Paths, Settings]]:
        """Assign Parametrization for custom fragments implementation"""


class BusLoader(_typing.Protocol):
    """Prepare the Bus - Ready to Launch with all Subscribers"""

    def __call__(self, **options: _U[BusInput]) -> _EventBus:
        """Accept the predefined TypedKwargs"""


#  LINE: -- Typed Kwarg Input -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class CliSystemInput(_typing.TypedDict, total=False):
    """Define the TypedKwargs for the System Cli Input"""

    verbose: bool
    quiet: bool
    settings: _Path | None
    home: _config.HomeSetup


class SystemLoaderInput(_typing.TypedDict, total=False):
    """Define the TypedKwargs for the System Components"""

    config_loader: ConfigLoader
    bus_loader: BusLoader
    printer: _Print


class SystemBootParam(SystemLoaderInput, CliSystemInput):
    """Define the TypedKwargs for the full System Setup"""


class ConfigSetupInput[D: _config.Defaults, N: _config.Names](
    _typing.TypedDict, total=False
):
    """Define the TypedKwargs for the Config Cli Input"""

    settings_cls: type[_config.Settings[D, N]]
    paths_cls: type[_config.Paths[D, N]]
    project_name: str
    project_root: _Path | None


class _ConfigLateInput(_typing.TypedDict, total=False):
    # NEXT: split this proper!!!
    setting_file: _Path | None
    home_setup: _config.HomeSetup


class ConfigInput[D: _config.Defaults, N: _config.Names](
    _ConfigLateInput, ConfigSetupInput[D, N], total=False
):
    # NEXT: proper split!!
    """Define the TypedKwargs for the Config XXX Input"""

    setting_file: _Path | None
    home_setup: _config.HomeSetup


class BusInput(_typing.TypedDict, total=False):
    """Define the TypedKwargs for the Bus Setup"""

    bus_registration: _BusRegistration | None
    use_default_registration: bool


#  LINE: -- ParamSpec DataClass Input Parser and DTOs -- -- - -- -- - -- -- - --


class CliSystemSpec(_ParamSpec, kw_only=False):
    """Evaluate the TypedKwargs for the System Cli Input"""

    verbose: bool = False
    quiet: bool = False
    settings: _Path | None = None
    home: _config.HomeSetup = _config.HomeSetup.PROJECT

    @property
    def config_input(self) -> ConfigInput:  # REMOVE:
        """Map CLI arguments to ConfigInput"""
        return {
            "setting_file": self.settings,
            "home_setup": self.home,
        }


class CliSystemComponents(_ParamSpec, kw_only=False):
    """Evaluate the TypedKwargs for the System Components"""

    config_loader: ConfigLoader | None = None
    bus_loader: BusLoader | None = None
    printer: _Print | None = None


class SystemBootSpec(CliSystemSpec, CliSystemComponents, kw_only=False):
    """Evaluate the TypedKwargs for the full System Setup"""

    @classmethod
    def from_layers(  # NEXT: what is this???
        cls,
        tools: CliSystemComponents | None = None,
        cli: CliSystemSpec | None = None,
        **overrides: _U[SystemBootParam],
    ) -> _typing.Self:
        """Accept Cli Input or Defaults"""
        return cls.merge(tools, cli, **overrides)  # ty:ignore

    @property
    def cli_data(self) -> CliSystemSpec:
        """Provide separated CLI input data"""
        # CHECK:
        return self.extract(CliSystemSpec)

    @property
    def cli_tools(self) -> CliSystemComponents:
        """Provide separated Tool Loaders"""
        # CHECK:
        return self.extract(CliSystemComponents)


class ConfigSpec[D: _config.Defaults, N: _config.Names](
    _ParamSpec, kw_only=False
):
    """Evaluate the TypedKwargs for the Config Setup"""

    settings_cls: type[_config.Settings[D, N]] | None = None
    paths_cls: type[_config.Paths[D, N]] | None = None
    setting_file: _Path | None = None
    project_name: str = ""  # LATER: distribution_name?
    project_root: _Path | None = None
    home_setup: _config.HomeSetup = _config.HomeSetup.GLOBAL

    def paths(
        self, default: type[_config.Paths[D, N]]
    ) -> type[_config.Paths[D, N]]:
        """Provide the (derived) Paths Cls"""
        # CHECK:
        return default if self.paths_cls is None else self.paths_cls

    def settings(
        self, default: type[_config.Settings[D, N]]
    ) -> type[_config.Settings[D, N]]:
        """Provide the (derived) Settings Cls"""
        # CHECK:
        return default if self.settings_cls is None else self.settings_cls


class BusSpec(_ParamSpec, kw_only=False):
    """Evaluate the TypedKwargs for the Bus Setup"""

    bus_registration: _BusRegistration | None = None
    use_default_registration: bool = True
