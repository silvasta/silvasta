"""
Define the Shape of the Event Bus Caller

                          DependencyLevel.sstcore.port.event[0.7:3]
"""

__all__: list[str] = [
    "Emit",
    "Emitting",
    "BoundEmit",
    #
    "Log",
    "BoundLog",
    "LogEmit",
]

from typing import Any, Protocol, Self, runtime_checkable

from ._core import EventBus
from ._factory import EventDtoFactory
from ._name import EventName


class Emitting(Protocol):
    def __call__(
        self, event: EventName, /, *, sender: str, **payload
    ) -> Any | None:
        """Default Call to EventBus"""


class Emit(Protocol):
    """Define the Structure of the Emitter"""

    @property
    def bus(self) -> EventBus: ...
    @property
    def dto(self) -> EventDtoFactory: ...
    @property
    def log(self) -> LogEmit: ...

    @classmethod
    def boot(cls, bus: EventBus, dto: EventDtoFactory) -> Self: ...

    def __call__(self, event: EventName, /, *, sender: str, **payload) -> None:
        """Fire an Event on the Bus"""

    def bind(self, event: EventName, sender: str, /) -> BoundEmit:
        """Create a pre-bound Emitter for a specific EventName and sender."""

    def make(self, event: EventName | None = None, sender: str = "") -> LogEmit:
        """Create a pre-bound LogEmitter for a specific EventName and sender."""


class BoundEmit(Protocol):
    """Pre-bound Emitter for a specific (event, sender) context."""

    @property
    def event(self) -> EventName: ...
    @property
    def sender(self) -> str: ...

    def __call__(self, **payload: Any) -> None:
        """Fire pre-bound Event with payload"""


class Log(Protocol):
    def __call__(
        self,
        message: str,
        /,
        *,
        event: EventName,
        sender: str,
        level: str = "INFO",
        metrics: dict[str, Any] | None = None,
        **extra: Any,
    ) -> None:
        """Unbound Log call to EventBus"""


class BoundLog(Protocol):
    def __call__(
        self,
        message: str,
        /,
        *,
        level: str = "INFO",
        metrics: dict[str, Any] | None = None,
        **extra: Any,
    ) -> None:
        """Pre-bound Log call to EventBus"""


@runtime_checkable
class LogEmit[Logging: Log | BoundLog](Protocol):
    """Call to Bus with predefined log emits"""

    @property
    def sender(self) -> str: ...

    @property
    def __call__(self) -> Logging: ...
    @property
    def debug(self) -> Logging: ...
    @property
    def info(self) -> Logging: ...
    @property
    def warning(self) -> Logging: ...
    @property
    def error(self) -> Logging: ...
    @property
    def success(self) -> Logging: ...
