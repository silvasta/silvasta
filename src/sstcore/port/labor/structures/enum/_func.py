"""
Govern the Shape and Structure of the Strict and Reliable Container

              DependencyLevel.sstcore.port.structures.enum[0.3.1:1]
"""

__all__: list[str] = [
    "iter_concrete_enums",
    "from_zero",
    "WalkZero",
    "classify_enum_member",
    "detect_enum_membership",
    "resolve_enum_member",
]

from collections.abc import Iterator
from enum import Enum, EnumMeta
from typing import NamedTuple, Self

from ..._types import Types as _T  # noqa:N814
from ..map import GateRaiser
from ._view import EnumId, EnumRelation, MetaInput


def from_zero(name, start, count, last_values):
    """Start from Index Zero: Enum._generate_next_value_"""
    _, _, _ = name, start, last_values
    return count


def detect_enum_membership(cls, target, /) -> EnumRelation:
    """Check with EnumCls if Target is (Sub-)Class or Member"""
    if isinstance(target, cls):
        return (type(target), target)
    if isinstance(target, EnumMeta) and issubclass(target, cls):
        return (target,)
    return ()


def classify_enum_member(metacls, target: object, /) -> EnumRelation:  # noqa: N804
    """Check with SstEnumMeta if Target is (Sub-)Class or Member"""
    if isinstance(target, metacls):
        return (target,)
    if isinstance(type(target), metacls) and isinstance(target, Enum):
        return (type(target), target)
    return ()


def resolve_enum_member(cls, identifier: EnumId, /, default=None):
    try:
        match identifier:
            case cls():
                return identifier
            case int() as index:
                return cls(index)
            case str() as name:
                for member_name, member in cls._member_map_.items():
                    if name.lower() == member_name.lower():
                        return member
                raise GateRaiser.enum_member(cls.__name__, identifier)
            case _:
                raise GateRaiser.enum_type("Resolve", cls, identifier)
    except ValueError, KeyError, TypeError:
        if default is None:
            raise
    return default


def iter_concrete_enums[E: Enum](root: type[E]) -> Iterator[type[E]]:
    """Yield Enum subclasses with Member (len > 0) reachable from root"""
    stack: list[type[E]] = [root]
    seen: set[type[E]] = set()
    while stack:
        if (cls := stack.pop()) not in seen:
            seen.add(cls)
            if issubclass(cls, Enum) and len(cls) > 0:
                yield cls
            stack.extend(cls.__subclasses__())


class WalkZero(NamedTuple):
    walk: bool
    zero: bool

    @classmethod
    def resolve_and_filter(cls, ckw: MetaInput, bases: _T.Tuple[type]) -> Self:
        """Filter typed class kwargs in-place and resolve Zero"""
        zero: bool = ckw.pop("zero", False)
        walk: bool = ckw.pop("walk", False)
        return cls.resolve(walk, zero, bases)

    @classmethod
    def resolve(cls, walk: bool, zero: bool, bases: _T.Tuple[type]) -> Self:
        """
        Resolve inherited walk and zero flags from kwargs and bases

        - walk: check entire mro, it is set if any superclass activated it
        - zero: only check the mro if walk is active otherwise current value
        """
        walked_walk: bool = walk or any(
            getattr(base, "_walk_for_zero", False) for base in bases
        )
        zero_or_walked_zero: bool = zero or (
            walk
            and any(getattr(base, "_zero_indexed", False) for base in bases)
        )
        return cls(walked_walk, zero_or_walked_zero)
