"""
Specify SstError before SstError is ready

- sstcore.error[L2] Available for most of the Library
- sstcore.brick[L1] Build essential parts of the Errors
- sstcore. port[L0] Generally No Errors needed, but...
  - port._raise contains LinkRaiser for port.link, open for others

                                  DependencyLevel.sstcore.port[0:5]

"""

__all__: list[str] = [
    "SstError",
    "RaiserMeta",
    "RaiserField",
    "SstPortError",
    #
    "ErrorDTO",
    "ErrorInput",
    "ErrorSpec",
    "Raiser",
]

# NEXT: resolve FieldRaiser and move to sstcore.error

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Never, Self, TypedDict, Unpack

from sstcore.port._types import Types as _T  # noqa:N814
from sstcore.port.primitives import RaiserField, RaiserMeta
from sstcore.port.raising import SstError, SstPortError
from sstcore.port.solid import BaseEnum
from sstcore.port.structures import ParamSpec

#  LINE: -- DTO, Input and Spec -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ErrorSpec(ParamSpec, frozen=True):
    """Define the Arg Space of the Internal Pipeline"""

    reason: Raiser
    text: str = ""
    expected: dict[str, Any] | None = None
    received: dict[str, Any] | None = None

    extra: dict[str, Any] | None = None  # CHECK: can here something change?

    __pos_fields__: tuple[str, ...] = ()

    def __str__(self):
        """Show Raiser"""
        return f"{type(self).__name__}[{self.reason}]"

    def get(self, key: str, /) -> Any:
        """Extract from Extras"""
        if self.extra is not None:
            return self.extra.get(key)

    @classmethod
    def capture(
        cls, reason: Raiser, /, *args, **kwargs: Unpack[ErrorInput]
    ) -> Self:
        """Extract the ErrorInput kwargs to form the ErrorSpec"""

        _items = dict(zip(cls.__pos_fields__, args, strict=False))
        _items.update(cls.field_names().pluck(kwargs, destroy=True))
        _extra = dict(kwargs)

        if len(args) > (n_positionals := len(cls.__pos_fields__)):
            _extra["args"] = args[n_positionals:]

        return cls(reason=reason, extra=_extra or None, **_items)


@dataclass(frozen=True)
class ErrorDTO:
    """Define the Boundary of the Outgoing Message"""

    error: type[SstError]
    message: str = ""
    args: tuple[Any, ...] = ()

    def __call__(self, *args) -> SstError:
        """Assemble Exception"""
        return self.error(self.message, *self.args, *args)

    def fire(self, *args) -> Never:
        """Raise Exception"""
        raise self(*args)


class ErrorInput(TypedDict, total=False):
    # LATER: create better pairs, improve:
    # - expected={"policy": PolicyEnum},
    # - received={"policy": policy},
    #   -> only 1 key for 2 values needed, avoid duplication and mismatches!
    # - Build some kind of ErrorComparisonRegistry that accepts[ManyInput]
    """Define the Kwarg Space of the Error Pipeline"""

    text: str
    expected: Mapping
    received: Mapping


#  LINE: -- raise(r) -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class Raiser(BaseEnum, zero=True, walk=True):
    """Assemble all data and throw it with panic"""

    def __call__(self, *args: Any, **kwargs: Unpack[ErrorInput]) -> SstError:
        """Generate the DTO and instantiate the Exception"""
        return self.dto(*args, **kwargs)()

    def fire(self, *args: Any, **kwargs: Unpack[ErrorInput]) -> Never:
        """Generate the DTO, assemble and directly throw the Exception"""
        self.dto(*args, **kwargs).fire()

    def dto(self, *args: Any, **kwargs: Unpack[ErrorInput]) -> ErrorDTO:
        """Sanitize the Input, compose Error and Message and create the DTO"""
        data: ErrorSpec = self.spec.capture(self, *args, **kwargs)
        error: type[SstError] = self.compose()
        message: str = f"{self.message(data)} {data.text}".strip()
        return ErrorDTO(error, message=message, args=args)

    @property
    def spec(self) -> type[ErrorSpec]:
        """Keep and Provide the internal Error Data Specification"""
        return ErrorSpec

    @property
    def custom(self) -> type[SstError]:
        """Provide the custom Error defined for Topic and Raiser"""
        return SstError

    @property
    def builtin(self) -> type[Exception] | None:
        """Provide the builtin Error related to active Raiser"""

    @property
    def error_name(self) -> str:
        """Format the Name of the Error"""
        match len(bases := self.bases):
            case 1:
                front = f"{bases[0].__name__}"
            case 2:
                front = f"{bases[0].__name__[0:-5]}{bases[-1].__name__}"
        return f"{self.name}{front}"

    def message(self, data: ErrorSpec) -> str:
        """Format the Message of the Error"""
        return repr(data)

    @property
    def bases(self) -> _T.Errors:
        """Distribute the registered Errors [1 SstError, 0|1 Exception]"""
        sst_error: type[SstError] = self.custom
        exception: type[Exception] | None = self.builtin
        return (sst_error,) if exception is None else (sst_error, exception)

    def compose(self) -> type[SstError]:
        """Mix custom Error (MRO-left) to Builtin Exception via cached picklable weaver"""
        return self.custom.weave(
            self.builtin,
            prefix=self.name,
            module=type(self).__module__,
        )
