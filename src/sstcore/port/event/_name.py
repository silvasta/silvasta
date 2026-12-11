"""
Define the Structure of EventNames and provide Defaults

EventNames:
- Create Event with selected Name
- Register Handler in Bus with Pattern
  (Pattern is EventName including WildCard)
- Dispatch by Bus at Runtime

  Pattern:  "{surface}.{entity}.{action}"
  Wildcard: "{surface|*}.{entity|*}.{action|*}"

                          DependencyLevel.sstcore.port.event[0.7:0]
"""

# TASK: EventName System
# - something better thant this StrEnums?
# - something like DotPath?
# - how to filter/extend??

__all__: list[str] = [
    "EventName",
    "EventPattern",
    "WildCard",
    #
    "CliEvent",
    "CoreEvent",
]

from enum import StrEnum

type EventPattern = EventName | WildCard
type WildCard = str


class EventName(StrEnum):
    """Provide clean extension point with autocomplete and typing"""


class CliEvent(EventName):
    """Use Payload (log=... or cli=...) for dispatch to Printer/Loguru"""

    # TODO:
    RENDER = "cli.render"
    INPUT = "cli.input"
    EXEC_FAIL = "cli.exec.fail"


class LogEvent(EventName):
    NONE = "log.send.empty"


class CoreEvent(EventName):
    """Small selection of default events"""  # TODO:

    BUS_READY = "core.bus.ready"
    BUS_DIAG = "core.bus.warn"
    LIFECYCLE = "core.system.lifecycle"
    FUNCTOR = "core.functor.default"
