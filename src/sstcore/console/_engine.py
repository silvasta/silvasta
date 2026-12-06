"""
Extend typer.Typer

- Provide Typer setup with Config, Log, EventBus and Error handling

"""

import sys
from typing import Unpack

import typer
from loguru import logger

from ..error.catch import ErrorHandler, ErrorRegistry
from ..forge.view import view
from ..port.system import CliSystem, CliSystemInput
from ..system.boot import System, SystemLoader, sst_system_loader
from ..system.config import HomeSetup
from . import _args as args
from .cli import _scroll as scroll


@view.safe_typer
class SafeTyper(typer.Typer):
    """
    Lead the CLI execution and distribute the booted System

    - Provide Framework with callback dispatch and scroll prints
    - Prepare System with EventBus for main app
    - Load Config from json or provide Defaults
    - Ensure Loguru is ready and loaded with custom settings
    - Register ErrorHandler and protect CLI display from spam

    """

    system: System

    def __init__(
        self,
        system_loader: SystemLoader | None = None,
        error_registry: ErrorRegistry | None = None,
        default_home: HomeSetup = HomeSetup.PROJECT,
        **kwargs,
    ):
        """Load Typer and prepare custom setup"""

        kwargs.setdefault("no_args_is_help", True)
        super().__init__(**kwargs)

        self._system_loader: SystemLoader | None = system_loader
        self._error_registry: ErrorRegistry | None = error_registry
        self._default_home: HomeSetup = default_home

        self._attach_internal_callback()

    @property
    def errors(self) -> ErrorRegistry:
        if self._error_registry is None:
            self._error_registry = ErrorRegistry()
        return self._error_registry

    def _attach_internal_callback(self):
        """Dispatch callback for Main or Subapp"""

        @self.callback()
        def dispatcher(
            ctx: typer.Context,
            verbose: args.Verbose = False,
            quiet: args.Quiet = False,
            settings: args.SettingFile = None,
            home: args.Home = self._default_home,
        ):
            """Route and provide CLI args for Main app"""
            if ctx.parent is None:
                self._run_main_callback(
                    ctx,
                    verbose=verbose,
                    quiet=quiet,
                    settings=settings,
                    home=home,
                )
            else:
                self._run_sub_callback(ctx)

    def _run_main_callback(
        self,
        ctx: typer.Context,
        **cli_args: Unpack[CliSystemInput],
    ):
        """Setup Config and Logging and show Status"""

        loader: SystemLoader = self._system_loader or sst_system_loader()
        self.system: CliSystem = loader(**cli_args)
        self._update_system_context(ctx)

        # NEXT: activate
        # if self.system.config.defaults.shield_typer:  # PARAM:
        #     self.errors.use_default_shield()

        self.errors.wire(emit=self.system.emitter.make())
        # LATER: split quiet: scroll prints, subapps, general, ...
        # if not quiet:
        #     scroll.safe_typer.intro(ctx.info_name)
        #     scroll.safe_typer.setup(self.system.config, loader)

    def _update_system_context(
        self, ctx: typer.Context, system: CliSystem | None = None
    ) -> None:
        ctx.obj = ctx.obj or {}
        system: CliSystem = system or self.system
        system_context: dict = {
            "system": system,
            "config": system.config,
            "printer": system.printer,
            "bus": system.bus,
            "emitter": system.emitter,
        }
        ctx.obj.update(system_context)

    def _run_sub_callback(self, ctx: typer.Context):
        """Print Nice subapp title"""
        scroll.safe_typer.sub_callback(ctx.info_name or "subapp")

    def print_setup_status(self, show_all_exceptions=False):
        """Print summary of status after assembly"""
        scroll.safe_typer.status(self, self.errors, show_all_exceptions)

    def __call__(self, *args, **kwargs):
        """Run Typer app as usual but intercept critical Errors"""
        try:
            return super().__call__(*args, **kwargs)

        except Exception as error:
            if error in self.errors:
                handler: ErrorHandler = self.errors[error]
                handler(error)
                sys.exit(handler.exit_code)

            logger.exception("CLI Execution: Critical Failure...")
            sys.exit(1)
