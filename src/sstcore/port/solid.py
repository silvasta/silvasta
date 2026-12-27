"""
Define the Shape and Behaviour of the Solid Objects

- Collect ideas for Concepts and possible Bases

                                  DependencyLevel.sstcore.port[0:4]
"""

__all__: list[str] = [
    "EnumError",
    "SstEnumMeta",
    "is_sstenum",
    "is_baseenum",
    "BaseEnum",
    # enumfield
    "EnumMemberMap",
    "EnumFieldMap",
    "EnumFieldLoader",
    "EnumField",
    # views
    "EnumView",
    "EnumRepr",
    "EnumStr",
    # types
    "EnumId",
    "EnumRelation",
    "EnumError",
    "iter_concrete_enums",
    # common
    "EnumZero",
    "PolicyEnum",
    "ExplainedIntFlag",
    "EnumMachine",
    "EnumOption",
    "MixinCatalog",
]

import typing as _t
from enum import Enum, EnumDict, EnumMeta
from typing import Unpack as _U  # noqa:N814

from . import primitives as _prim
from ._types import Types as _T  # noqa:N814
from .raising import SstError
from .structures import (
    EnumField,
    EnumFieldLoader,
    EnumFieldMap,
    EnumId,
    EnumMemberMap,
    EnumRelation,
    EnumRepr,
    EnumStr,
    IntFlagView,
    MetaInput,
    WalkZero,
    classify_enum_member,
    detect_enum_membership,
    from_zero,
    iter_concrete_enums,
    resolve_enum_member,
)


class SstEnumMeta(EnumMeta, type):
    """Tune Enum Meta with some Features"""

    _walk_for_zero: bool = False
    _zero_indexed: bool = False
    _enum_fields_: EnumFieldMap

    @classmethod
    def __prepare__(
        _metacls,  # noqa:N804
        cls: str,
        bases: _T.Bases,
        **ckw: _U[MetaInput],
    ) -> EnumDict:
        """TODO: find the SstEnumBlueprint with docs"""

        resolved: WalkZero = WalkZero.resolve_and_filter(ckw, bases)
        enum_dict: EnumDict = super().__prepare__(cls, bases, **ckw)

        if resolved.zero:
            enum_dict["_generate_next_value_"] = staticmethod(from_zero)

        return enum_dict

    def __new__(
        metacls,
        cls: str,
        bases: _T.Bases,
        classdict: EnumDict,
        **ckw: _U[MetaInput],
    ) -> SstEnumMeta:  # CHECK: somehow useful?
        """Destroy all custom kwargs and attach Zero"""

        resolved: WalkZero = WalkZero.resolve_and_filter(ckw, bases)
        new_enum_cls: SstEnumMeta = super().__new__(
            metacls, cls, bases, classdict, **ckw
        )
        new_enum_cls._zero_indexed = resolved.zero
        new_enum_cls._walk_for_zero = resolved.walk
        if issubclass(new_enum_cls, Enum):
            new_enum_cls._enum_fields_ = EnumFieldMap(new_enum_cls)

        return new_enum_cls

    def membership(cls, target, /) -> EnumRelation:
        """Check with EnumCls if Target is (Sub-)Class or Member"""
        return detect_enum_membership(cls, target)

    @classmethod
    def classify(metacls, target: object, /) -> EnumRelation:  # noqa: N804
        """Check with SstEnumMeta if Target is (Sub-)Class or Member"""
        return classify_enum_member(metacls, target)

    def resolve(cls, identifier: EnumId, /, default=None):
        # TODO:
        return resolve_enum_member(cls, identifier, default)

    def validate_fields(cls, *, strict: bool = False) -> None:
        """Validate all EnumField descriptors attached to this Enum."""
        cls._enum_fields_.validate(strict=strict)

    def fields_ready(cls) -> bool:
        """Check whether all attached EnumFields have been hydrated."""
        return cls._enum_fields_.is_ready

    @staticmethod
    def validate_all_registered(*, strict: bool = False) -> None:
        """Single test-suite hook to hydrate & validate every EnumField"""
        EnumFieldMap.validate_all(strict=strict)


def is_sstenum(target: _t.Any, /) -> _t.TypeGuard[SstEnumMeta]:
    """Is the Target an EnumCls using SstEnumMeta?"""
    return isinstance(target, SstEnumMeta)


def is_baseenum(target: _t.Any, /) -> _t.TypeGuard[BaseEnum]:
    """Is the Target a Member of some BaseEnum?"""
    return isinstance(target, BaseEnum)


class EnumError(SstError, TypeError):
    """Temporary Resolve the SstEnumMeta blinding"""

    def __init__(
        self, member_or_cls: Enum | type[Enum], reason="", /, *args, **kwargs
    ):  # TODO: improve, access on attrs, auto-report
        """Forward Args to Exception"""
        reason: str = reason or "Failed"
        match SstEnumMeta.classify(member_or_cls):
            case ():
                who = f"Unknown: {member_or_cls=}"
            case (enum_cls,):
                self.enum: SstEnumMeta = enum_cls
                who = f"BaseEnum: {enum_cls}"
            case (enum_cls, member):
                self.enum: SstEnumMeta = enum_cls
                self.member: Enum = member
                who = f"BaseEnum: {enum_cls=}, {member=}"
        super().__init__(f"{who} | {reason=}", *args, **kwargs)


class EnumView(EnumStr, EnumRepr):
    """Global Default"""


class BaseEnum(EnumView, metaclass=SstEnumMeta):
    """Provide Base with Simple View and Modified Access"""


class EnumZero(BaseEnum, zero=True):
    """Index based Enum - propagate permanently to SubClasses with walk=True"""


#  LINE: -- ... -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class PolicyEnum(EnumZero, walk=True):
    """Task and Rule Toggle"""


class ExplainedIntFlag(IntFlagView):
    """Format, Views and EnumField with ExplainedTuples per Member"""

    explain: EnumField[_prim.ExplainedTuple] | _prim.ExplainedTuple


class EnumMachine(BaseEnum):  # TODO: sketch StubMachine(Machine)
    """Task Executor"""


#  LINE: -- boundaries unclear... -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class EnumMode(BaseEnum):  # CHECK: same as Option?
    """Task Toggle"""


class EnumOption(EnumZero, walk=True):
    """Multiple Selections - Always 1 default (on zero)"""


class EnumCatalog(BaseEnum):
    """Foolproof Selection"""

    @property
    def topic(self) -> str:  # IDEA: class-def-arg? (maybe enum cls dto)
        return "SstCatalog"

    @property
    def category(self) -> str:
        return type(self).__name__.lower()

    def __str__(self) -> str:  # CHECK:
        return f"{type(self).__name__}{self.topic}[{self.name}]"


class MixinCatalog(EnumCatalog):
    """Select without Surprise"""

    @property
    def mixin(self) -> type:
        """Get the Value assigned to the current Member"""
        raise NotImplementedError


#  LINE: -- StateMachine -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class StateGraph(EnumView):
    """Static Decision Tool"""


class Transition(EnumView):
    """Dynamic Decision Tool"""
