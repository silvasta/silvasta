"""
Define the Atomic Components of the Fields

- NamedField: root

- WriteField: __set__
- ReadOnlyField: raise
- ReadField: __get__
- DeleteField: __del__
                                                 DependencyLevel[1]
"""

__all__: list[str] = [
    "NamedField",
    "BaseField",
    "WriteField",
    "ReadOnlyField",
    "ReadField",
    "DeleteField",
]

from enum import StrEnum, auto
from typing import Any, Literal, Never, Self, overload
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...port import attach
from ...port.empty import VOID, MayNot
from ...port.link import portlink
from ...port.primitives import Kwargs, LockedClsMeta
from .. import reflect
from ._raise import FieldRaiser


@portlink(attach.Descriptor)
class NamedField:
    """Provide Name for all Fields"""

    raiser: type[FieldRaiser] = FieldRaiser

    def __set_name__(self, owner: type, name: str) -> None:
        _ = owner
        self.public_name: str = name
        self.private_name: str = f"_{name}"

    def __repr__(self) -> str:  # LATER: use __format__ for multiline
        return f"{self}[\n{Kwargs.vars(self):nv}\n]"

    def __str__(self) -> str:
        name: str = getattr(self, "public_name", "FIELD")
        return f"{reflect.clsname(self)}.{name}"


class FieldParams(metaclass=LockedClsMeta):
    """Collect and Define the Inputs for the Fields"""

    class Base(TypedDict, total=False):
        default: Any
        frozen: bool

    class Input(Base, total=False, closed=True):
        """Final Kwargs (rest is ignored, derive from FieldParams.Base)"""

    class Call(Base, total=False, closed=True):
        """Input for CallableField"""

        bind_to_self: bool


@portlink(attach.Descriptor)
class BaseField(NamedField):
    """Provide Utils for all Fields"""  # TODO: improve

    def __init__(self, **tkw: _U[FieldParams.Input]):
        """Close the chain: super()"""
        self.default: Any = tkw.get("default", VOID)
        self.frozen: bool = tkw.get("frozen", False)
        super().__init__()

    def _get_val(self, unit: object, /) -> Any:
        return unit.__dict__[self.private_name]

    # AI_QUESTION: so far already 3 modes here, others in sstcore.port and more will come,
    # - how to make the _set|get|has|del_val easily changeable?
    # one mixin per mode works very well here, but the combinatorial explosion should be avoided
    # - best case is like using a flag in a subclass: class Field(WriteField,ReadField mode="...")
    # - as well quite good could be just a flag in __init__, and all this functions here do:
    #   match self.mode: case "..":...
    # - the mode could be an Enum that has all 4 methods and depening on self it executes the right one, see example below

    def _set_val(self, unit: object, value: Any, /) -> None:
        if isinstance(unit, type):  # TODO: split somehow else
            # AI: this was recently added for Class Fields
            type.__setattr__(unit, self.private_name, value)
        else:
            unit.__dict__[self.private_name] = value

    def _del_val(self, unit: object, /) -> None:
        if isinstance(unit, type):  # TODO: split somehow else
            type.__delattr__(unit, self.private_name)
        else:
            del unit.__dict__[self.private_name]

    def _has_val(self, unit: object, /) -> bool:
        return self.private_name in unit.__dict__


def _access_mode_as_func_input():
    class FieldAccessMode(StrEnum):
        DICT = auto()
        SETTR = auto()
        SLOT = auto()

        def get[T](self, unit: object, name: str, /) -> T:
            # NOTE: T probably useless, not possible on Enum (with reasobale effore)
            # - otherwise, BaseField._get_val retuns Any, so the ReadField will handle it probably
            match self:
                case self.DICT:
                    return unit.__dict__[name]
                case self.SETTR:
                    return unit.__dict__[name]  # CHECK: really?
                case self.SLOT:
                    return object.__getattribute__(unit, name)

    def _test_enum(_arg: FieldAccessMode, /): ...

    _test_enum(FieldAccessMode.DICT)
    _test_enum("dict")  # ty:ignore FIX: should be that short...

    # NOTE: even with StrEnum a simple short typed input looks bad...
    type Modes = Literal[
        "dict",
        "slot",
        "settr",
    ]

    def _test_literal(value: FieldAccessMode | Modes, /):
        _confirmed_mode: FieldAccessMode = FieldAccessMode(value)

    _test_literal("dict")
    _test_literal("dikt")  # ty:ignore # NOTE: perfect!
    # NOTE: just keep Enum/Literal in sync and this might work best!


# AI: this was an idea that recently was collected when thinking about __slots__ (so far unused,but definitely not useless)
class _SlotBaseField(NamedField):
    # TASK: wire this
    # - use mode:Literal["dict","slots"]
    # - maybe runtime toggle?
    def __init__(
        self, *args, default: Any = VOID, frozen: bool = False, **kwargs
    ):
        self.default: Any = default
        self.frozen: bool = frozen
        super().__init__(*args, **kwargs)

    def _get_val(self, unit: object) -> Any:
        return object.__getattribute__(unit, self.private_name)

    def _set_val(self, unit: object, value: Any) -> None:
        object.__setattr__(unit, self.private_name, value)

    def _del_val(self, unit: object) -> None:
        object.__delattr__(unit, self.private_name)

    def _has_val(self, unit: object) -> bool:
        try:
            object.__getattribute__(unit, self.private_name)
            return True
        except AttributeError:
            return False


@portlink(attach.WriteDescriptor)
class WriteField[FieldT](BaseField):
    # TODO: __doc__
    def __set__(self, unit: object, value: FieldT) -> None:
        self.write(unit, value)

    def write(self, unit: object, value: FieldT, /) -> None:
        if self.frozen and self._has_val(unit):
            raise self.raiser.ReadOnly(self, unit)
        self._set_val(unit, value)


class ReadOnlyField(BaseField):  # IDEA: block read and delete field?
    # TODO: __doc__
    def __set__(self, unit: object, value: Never) -> Never:
        raise self.raiser.ReadOnly(self, unit, value=value)

    def __delete__(self, unit: object) -> Never:
        raise self.raiser.ReadOnly(self, unit, attr=self.public_name)


@portlink(attach.ReadDescriptor)
class ReadField[FieldT](BaseField):
    # TODO: __doc__
    @overload
    def __get__(self, unit: None, owner: type | None) -> Self: ...
    @overload
    def __get__(self, unit: object, owner: type | None) -> FieldT: ...
    # AI_QUESTION: is owner ever None? should always be a Cls right?
    def __get__(
        self, unit: MayNot[object], owner: type | None = None
    ) -> FieldT | Self:
        """Dispatch by Caller: unit=instance or owner=type(instance)"""
        _ = owner
        return self if unit is None else self.read(unit)

    def read(self, unit: object) -> FieldT:
        if not self._has_val(unit):
            if self.default is not VOID:
                return self.default
            raise self.raiser.ReadMissing(self, unit)
        return self._get_val(unit)


@portlink(attach.DeleteDescriptor)
class DeleteField(BaseField):
    # TODO: __doc__
    def __delete__(self, unit: object) -> None:
        self.remove(unit)

    def remove(self, unit: object) -> None:
        if self._has_val(unit):
            self._del_val(unit)
