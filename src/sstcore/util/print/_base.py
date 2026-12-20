"""
Provide Engine for easy access to Rich Console setup

- Load Base with Meta, attach Modus and finally build Core

"""

from collections.abc import Generator
from contextlib import AbstractContextManager, contextmanager
from typing import Any

from ...brick.color.box._colors import Colors
from ...brick.field import LazyField
from ...port.config import ProjectInformation
from ...port.event import EventDTO
from ...port.link import portlink
from ...port.printer import PrintBase, PrintMode
from ..path import ProjectInfo


class PrinterConfiguration:
    """Control PrintMode State"""

    mode: PrintMode = PrintMode(0)  # LATER: PolicyField? MatchField?

    def mute(self) -> None:
        self.mode: PrintMode = PrintMode.NULL

    def unmute(self) -> None:
        self.mode: PrintMode = PrintMode.RICH

    def debug(self) -> None:  # LATER: split PRINT/DEBUG
        self.mode: PrintMode = PrintMode.DEBUG

    @contextmanager
    def in_mode(self, mode: PrintMode) -> Generator:
        before: PrintMode = self.mode
        try:
            self.mode: PrintMode = mode
            yield
        finally:
            self.mode: PrintMode = before

    def muted(self) -> AbstractContextManager:
        return self.in_mode(mode=PrintMode.NULL)


@portlink(PrintBase)
class PrinterBase(PrinterConfiguration):
    """Provide Base with Rich Console and Theme setup"""

    info: LazyField[ProjectInformation] = LazyField(
        # TASK: check defaults if not found
        loader=lambda _: ProjectInfo.collect(
            "sstcore", "silvasta", strict=False
        )
    )

    def show_info(self) -> EventDTO:
        return self(self.info)

    def __init__(self, **kwargs):
        """Extract and destroy final kwargs"""
        self.colors = Colors()
        if kwargs:
            self(f"{self._cb.r(f'{self}: Undestroyed Kwargs:')} {kwargs!r}")
        super().__init__()

    @property
    def _cb(self) -> Colors:
        return self.colors

    def __str__(self):
        return f"{type(self).__name__}[{self.info}]"

    def __call__(self, target: Any, /, *more, **kwargs):
        """Handle all native Prints"""
        match self.mode:
            case PrintMode.NULL:
                pass
            case PrintMode.PRINT:
                print(target, *more, **kwargs)
            case PrintMode.DEBUG:
                print(f"[DEBUG] target={target!r} more={more} kw={kwargs}")
