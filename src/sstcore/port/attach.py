"""
Define the Shape of the Field Descriptors

- Attach attributes to Classes
                                    DependencyLevel.sstcore.port[3]
"""

__all__: list[str] = [
    "StoreMode",
    "FieldStoring",
    "NamedDescriptor",
    #
    "Descriptor",
    "ReadDescriptor",
    "WriteDescriptor",
    "DeleteDescriptor",
    "DecoDescriptor",
    #
    "ValidDescriptor",
    "TypedDescriptor",
    "LazyDescriptor",
    "FieldLoader",
    "PolicyDescriptor",
    "MatchingDescriptor",
    #
    "CallingDescriptor",
    "MorphingDescriptor",
    #
    "FieldInputs",
]


import enum as _enum
import typing as _t
from collections.abc import Callable as _Callable
from typing import Any

from typing_extensions import TypedDict as _TypedDict

from ._types import _LockedClsMeta
from .solid import PolicyEnum as _PolicyEnum


class StoreMode(_enum.StrEnum):
    """Dispatch FieldStores"""

    DICT = _enum.auto()
    SLOT = _enum.auto()
    META = _enum.auto()
    WEAK = _enum.auto()


class FieldStoring(_t.Protocol):
    """Define the Unified Access for different Stores"""

    def get(self, unit: object, name: str, /) -> Any: ...
    def set(self, unit: object, name: str, value: Any, /) -> None: ...
    def delete(self, unit: object, name: str, /) -> None: ...
    def has(self, unit: object, name: str, /) -> bool: ...


class NamedDescriptor(_t.Protocol):
    """Define the Base Contract for any Field"""

    public_name: str
    private_name: str
    # IDEA: frozen/default?

    def __set_name__(self, owner: type, name: str) -> None:
        """Define the public/private name to store the field attribute"""


#  LINE: -- Level 1 -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ReadDescriptor[T](NamedDescriptor, _t.Protocol):
    """Define the Base Getter Non-Data Descriptor"""

    @_t.overload
    def __get__(self, unit: None, owner: type) -> _t.Self: ...
    @_t.overload
    def __get__(self, unit: _t.Any, owner: type) -> T: ...
    def __get__(self, unit: _t.Any | None, owner: type | None) -> T | _t.Self:
        """Read the Field Attribute"""

    def read(self, unit: object) -> T:
        """Subhook - define the rules for attribute access"""


class WriteDescriptor[T](NamedDescriptor, _t.Protocol):
    """Define the Base Setter Data Descriptor"""

    def __set__(self, unit: _t.Any, value: T) -> None:
        """Write the Field Attribute"""

    def write(self, unit: object, value: T, /) -> None:
        """Subhook - define the rules for attribute change"""


class Descriptor[T](ReadDescriptor[T], WriteDescriptor[T], _t.Protocol):
    """The fully equipped Standard Descriptor"""


class DeleteDescriptor(NamedDescriptor, _t.Protocol):
    """Define the Base Eraser Data Descriptor"""

    def __delete__(self, unit: _t.Any) -> None:
        """Delete the Field Attribute"""

    def remove(self, unit: object) -> None:
        """Subhook - define the rules for attribute deletion"""


class DecoDescriptor[**In, Out](NamedDescriptor, _t.Protocol):
    """Define the Descriptor that Decorates"""

    def __init__(
        self,
        func: _Callable[In, Out] | None = None,
        *args: _t.Any,
        **kwargs: _t.Any,
    ):
        """Insert Initial Strategy or Bind Decorator"""

    def __call__(self, func: _Callable[In, Out]) -> _t.Self:
        """Decorate Initial Strategy for Bound Decorator"""


#  LINE: -- Extensions -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ValidDescriptor[T](WriteDescriptor[T], _t.Protocol):
    """Confirm the Value while attaching"""

    def validate(self, unit: object, value: T, /) -> T:
        """Subhook for Validation"""


class TypedDescriptor[T](ValidDescriptor[T], _t.Protocol):
    """Confirm the Type while attaching"""

    def __init__(self, types: type[T] | tuple[type, ...]):
        """Accept the allowed Type"""


class LazyDescriptor[T](ReadDescriptor, _t.Protocol):
    """Prepare Attribute for load on first call"""

    def __init__(self, loader: FieldLoader) -> None:
        """Accept the Loader"""

    loader: FieldLoader


class FieldLoader[T](_t.Protocol):  # TODO: resolve by Loader
    """Prepare the Attribute"""

    def __call__(self, _: _t.Any, /) -> T:
        """Accept the Instance of the Field"""


class PolicyDescriptor[EnumT: _PolicyEnum](
    TypedDescriptor[EnumT], ReadDescriptor[EnumT], _t.Protocol
):
    """Govern the Enum including match and dispatch"""


class MatchingDescriptor[EnumT: _PolicyEnum](
    PolicyDescriptor[EnumT], _t.Protocol
):
    """Govern the Enum including match and dispatch"""

    def match(self, state: EnumT, unit: object):  # LATER: specify
        """Launch match_func, get override or Raise"""


#  LINE: -- Strategy -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class CallingDescriptor[**In, Out](
    DecoDescriptor[In, Out],
    ValidDescriptor[_Callable[In, Out]],
    ReadDescriptor[_Callable[In, Out]],
    DeleteDescriptor,
    _t.Protocol,
):
    """Switch Callable Attribute (Method) with enforced Rules"""

    def switch(self, func: _Callable[In, Out]) -> _t.Self:
        """Install new LSP conform Method"""


class MorphingDescriptor[**In, Out](CallingDescriptor[In, Out], _t.Protocol):
    """Switch Callable Attribute (Method) with less Rules"""

    def morph(self, func: _Callable) -> _t.Self:
        """Install new Method with possible LSP Violation"""


#  LINE: -- Input,Param,Types -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class FieldInputs(metaclass=_LockedClsMeta):
    """Collect Types and Define progressive TypedKwargs for the Fields"""

    type StoreLiteral = _t.Literal["dict", "slot", "meta", "weak"]
    type FieldStoreAny = FieldStoring | type[FieldStoring]
    type StoreSpec = StoreMode | StoreLiteral | FieldStoreAny

    # Callable helper aliases
    type SelfBound[**In, Out] = _Callable[_t.Concatenate[Any, In], Out]
    type MayBind[**In, Out] = SelfBound[In, Out] | _Callable[In, Out]
    type GateFactory[G] = _Callable[..., G]
    type BoundGateFactory[G] = _Callable[_t.Concatenate[Any, ...], G]
    type StampFn[StampT] = _Callable[[Any], StampT]
    type EvolveFn[ValueT, StampT] = _Callable[[Any, ValueT, StampT], ValueT]

    #  LINE: -- Atomic Fragments (always open) -- -- - -- -- - -- --

    class _Store(_TypedDict, total=False):
        store: FieldInputs.StoreSpec

    class _Default(_TypedDict, total=False):
        default: Any

    class _Frozen(_TypedDict, total=False):
        frozen: bool

    class _Bind(_TypedDict, total=False):
        bind_to_self: bool

    class _Tolerance(_TypedDict, total=False):
        tolerance: Any  # tighten to LspViolation once imported in port
        abstract: bool

    class _Match(_TypedDict, total=False):
        enum_match: _Callable[..., Any] | None
        active: bool

    class _Gate(_TypedDict, total=False):
        bind_unit: bool
        allow_replace: bool

    #  LINE: -- Progressive Levels (open for subclass growth) -- --

    class Base(_Default, _Frozen, _Store, total=False):
        """Shared kwargs accepted by BaseField and all subclasses."""

    class Reset(_Frozen, _Store, total=False):
        """Kwargs for ResetField (default is explicit)."""

    class Typed(Base, total=False):
        """Kwargs for TypedField (types is explicit)."""

    class Call(Base, _Bind, total=False):
        """Kwargs for CallableField."""

    class Strategy(Call, _Tolerance, total=False):
        """Kwargs for StrategyField / MorphingField."""

    class Policy(Base, total=False):
        """Kwargs for PolicyFieldEngine."""

    class MatchPolicy(Policy, _Match, total=False):
        """Kwargs for MatchPolicyField."""

    class Gate(_Store, _Gate, total=False):
        """Kwargs for GateField (plus arbitrary gate_kwargs)."""

    #  LINE: -- Closed Entrypoints (optional strict terminal views) --

    class StrictBase(Base, total=False, closed=True):
        """Closed BaseField kwargs for terminal checks."""
