"""
Govern the Shape and Structure of the Strict and Reliable Container

                     DependencyLevel.sstcore.port.structures[0.3:3]
"""

__all__: list[str] = [
    "MetaInput",
    # types
    "EnumId",
    "EnumRelation",
    # view
    "EnumStr",
    "EnumRepr",
    "IntFlagView",
]

from enum import Enum, IntFlag
from typing import Any

from typing_extensions import TypedDict

from ...primitives import FormatGate, Kwargs
from ...primitives.format import fmt

_c = fmt.rich_colorize

# TODO: EnumParams
type EnumId[EnumT: Enum] = EnumT | str | int
type EnumRelation[E: Enum] = tuple[type[E], E] | tuple[type[E]] | tuple[()]


# TODO: EnumParams
class MetaInput(TypedDict, total=False):
    zero: bool
    walk: bool


#  LINE: -- views -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class EnumStr(Enum):
    def __str__(self) -> str:
        return f"{type(self).__name__}[{self.name.capitalize()}::{self.value}]"


class EnumRepr(Enum):
    def __repr__(self) -> str:
        return f"{self}{Kwargs.vars(self)}"  # TEST:


class IntFlagView(IntFlag):  # CHECK: connect to SstEnumMeta?
    explain: Any

    @property
    def bits(self) -> str:
        """Provide the Bit Representation (with Zeros and Ones)"""
        return f"{self:0{len(type(self))}b}"

    def __str__(self) -> str:
        return f"{type(self).__name__}[{self.bits}]::{self.name}[{self.value}]"

    def __rich__(self) -> Any:
        return self.explain.__rich__()

    def __format__(self, format_spec: str) -> str:
        # TASK: sync with primitives._format
        # - connect with ExplainedTuple.__format__
        match format_spec:
            case "b":
                return self.bits
            case spec if FormatGate().accepts(spec):
                return self.explain.__format__(spec)
            case _:
                if (
                    any(c in format_spec for c in "<>^")
                    and format_spec[-1] not in "bcdoxXn"
                ):
                    return format(str(self), format_spec)
                return super().__format__(format_spec)


if __name__ == "__main__":
    #  IDEA: -- DTO Injection -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    from dataclasses import dataclass
    from enum import Enum
    from typing import ClassVar, Protocol

    class HasRouting(Protocol):
        prefix: str
        routing_key: str

    @dataclass(frozen=True)
    class RabbitDTO:
        prefix: str
        routing_key: str
        exchange: str

    class RootEnum(Enum):
        config: ClassVar[object]  # Generic or broad baseline

        def __init_subclass__(cls, config: object, **kwargs):
            super().__init_subclass__(**kwargs)
            cls.config = config

    class QueueEnum(
        RootEnum, config=RabbitDTO("app.", "orders.#", "amq.direct")
    ):
        config: ClassVar[HasRouting]

        ORDERS = "orders"

    print(QueueEnum.config.routing_key)
