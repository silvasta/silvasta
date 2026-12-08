"""
Govern the Shape and Structure of the Strict and Reliable Container

                     DependencyLevel.sstcore.port.structures[0.3:2]
"""

__all__: list[str] = [
    "SstEnumMeta",
    "EnumError",
    # types
    "EnumId",
    "EnumRelation",
    # helper
    "WalkZero",
    "from_zero",
    # view
    "EnumStr",
    "EnumRepr",
    # more views
    "EnumStr1",
    "EnumStr2",
    "EnumRepr1",
    #
    "EnumMemberMap",
    "EnumFieldMap",
    "EnumFieldLoader",
    "EnumField",
]


import typing as _typing
from collections.abc import Iterable, Iterator, Mapping
from enum import Enum, EnumDict, EnumMeta, IntFlag
from typing import Any, NamedTuple, Self

from .._error import SstError
from ..empty import MayNot
from ..modulepath import ModulePath
from ..primitives import ExplainedTuple, FormatGate
from ..primitives._zero import _rich_colorize as _c
from ._gate import GateRaiser, LazyMap, MapGate
from ._loader import Loader, Loading

type EnumId[EnumT: Enum] = EnumT | str | int

type EnumRelation[T: Enum] = tuple[type[T], T] | tuple[type[T]] | tuple[()]

type EnumType = type[Enum] | SstEnumMeta


class SstEnumMeta(EnumMeta):
    """Tune Enum Meta with some Features"""

    _walk_for_zero: bool = False
    _zero_indexed: bool = False
    _enum_fields_: EnumFieldMap

    @classmethod
    def __prepare__(
        metacls,  # noqa:N804
        cls: str,
        bases: tuple[type, ...],
        zero=False,
        walk=False,
        **kwds,
    ) -> EnumDict:
        _ = metacls

        enum_dict: EnumDict = super().__prepare__(cls, bases, **kwds)

        if WalkZero.resolve(walk, zero, bases).zero:
            enum_dict["_generate_next_value_"] = staticmethod(from_zero)

        return enum_dict

    def __new__(
        metacls,
        cls: str,
        bases: tuple[type, ...],
        classdict: EnumDict,
        *,
        zero=False,
        walk=False,
        **kwds: Any,
    ):
        """Destroy all custom kwargs and attach Zero"""

        resolved: WalkZero = WalkZero.resolve(walk, zero, bases)

        new_enum_cls = super().__new__(metacls, cls, bases, classdict, **kwds)
        new_enum_cls._zero_indexed = resolved.zero
        new_enum_cls._walk_for_zero = resolved.walk
        if issubclass(new_enum_cls, Enum):
            new_enum_cls._enum_fields_ = EnumFieldMap(new_enum_cls)

        return new_enum_cls

    def membership(cls, target, /) -> EnumRelation:
        """Check with EnumCls if Target is (Sub-)Class or Member"""
        if isinstance(target, cls):
            return (type(target), target)
        if isinstance(target, EnumMeta) and issubclass(target, cls):
            return (target,)
        return ()

    @classmethod
    def classify(metacls, target: Any, /) -> EnumRelation:  # noqa: N804
        """Check with SstEnumMeta if Target is (Sub-)Class or Member"""
        if isinstance(target, metacls):
            return (target,)
        if isinstance(type(target), metacls) and isinstance(target, Enum):
            return (type(target), target)
        return ()

    def resolve(cls, identifier: EnumId, /, default=None):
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


class WalkZero(NamedTuple):
    walk: bool
    zero: bool

    @classmethod
    def resolve(cls, walk: bool, zero: bool, bases: tuple[type, ...]) -> Self:
        """Resolve inherited walk and zero flags from kwargs and bases"""
        walked_walk: bool = walk or any(
            getattr(base, "_walk_for_zero", False) for base in bases
        )
        zero_or_walked_zero: bool = zero or (
            walk
            and any(getattr(base, "_zero_indexed", False) for base in bases)
        )
        return cls(walked_walk, zero_or_walked_zero)


def from_zero(name, start, count, last_values):
    """Start from Index Zero"""
    _, _, _ = name, start, last_values
    return count


class EnumError(SstError, TypeError):
    """Temporary Resolve the SstEnumMeta blinding"""

    def __init__(
        self, member_or_cls: Enum | type[Enum], /, reason="", *args, **kwargs
    ) -> None:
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


#  LINE: -- views -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class EnumStr1(Enum):
    def __str__(self) -> str:
        return f"{self.name.capitalize()}"


class EnumStr2(Enum):
    def __str__(self):
        return self.name


class EnumRepr1(Enum):
    def __repr__(self) -> str:
        return f"{type(self).__name__}[{self.value}]::{self}"


EnumStr = EnumStr2
EnumRepr = EnumRepr1


class ExplainedIntFlag(IntFlag):
    """Base View and Formatting for IntFlags"""

    # NEXT: sinc with primitives._format

    explain: EnumField[ExplainedTuple] | ExplainedTuple

    @property
    def bits(self) -> str:
        """Provide the Bit Representation (with Zeros and Ones)"""
        return f"{self:0{len(type(self))}b}"

    def __str__(self) -> str:
        return f"{type(self).__name__}[{self.bits}]::{self.name}[{self.value}]"

    def __rich__(self) -> Any:
        return self.explain.__rich__()

    def __format__(self, format_spec: str) -> str:
        # MOVE: close to ExplainedTuple.__format__? at least somewhere hidden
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


#  LINE: -- Map and Field -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@_typing.runtime_checkable
class EnumFieldLoader[E: Enum, Value: Any](_typing.Protocol):
    def __call__(self) -> Mapping[E, Value]:
        """Prepare Enum Data for Field"""


class EnumMemberMap[E: Enum, V](LazyMap[E, V]):
    """Store not shared Data for single Enum Member per Field or BoundField"""

    def __init__(
        self,
        owner: type[E],
        name: str = "",
        *,
        source: MayNot[Loading[[], Mapping[Any, V]]] = None,
        fallback: MayNot[Loading[[E], V]] = None,
        cache_fallback: bool = False,
        **tkw: _typing.Unpack[Loader.Input[V]],
    ) -> None:
        super().__init__(
            source=source,
            fallback=fallback,
            cache_fallback=cache_fallback,
            **tkw,
        )
        self.owner: type[E] = owner
        self.name: str = name
        self.label: str = f"{owner.__name__}.{name}" if name else owner.__name__

    def locksmith(self, key: Any) -> E:
        if isinstance(key, self.owner):
            return key
        if isinstance(key, str):
            try:
                return self.owner._member_map_[key]  # ty:ignore
            except KeyError as error:
                raise GateRaiser.enum_member(self.label, key) from error
        raise GateRaiser.enum_type(
            self.label, self.owner.__name__, type(key).__name__
        )

    def bind_loader(self, fn: EnumFieldLoader[E, V]) -> EnumFieldLoader[E, V]:
        """Attach or replace the bulk lazy loader (usable as a decorator)."""
        return self.source.bind(fn)

    def validate(self, *, strict: bool = False) -> None:
        """
        Hydrate and verify Member coverage - unknown keys always raise

        - Missing members raise unless a fallback or default is configured
          (pass strict=True to enforce 1-to-1 coverage).

        """
        self.hydrate()
        allowed: set[E] = set(self.owner._member_map_.values())  # ty:ignore
        actual: set[E] = set(self._data)

        if extra := {
            member
            for member in (actual - allowed)
            if not isinstance(member, self.owner)
        }:
            raise GateRaiser.enum_extra(self.label, _join(extra))

        if strict or not self.fallback.is_ready:
            required: set[E] = set(self.owner)
            if missing := required - actual:
                raise GateRaiser.enum_missing(
                    self.label, _join(missing, lambda x: x.name or f"{x}")
                )


def _join(members: Iterable, fmt=lambda x: f"{x}", /) -> str:
    # LATER: use __format__
    return ", ".join(fmt(member) for member in members)


def _iter_concrete_enums(root: type[Any]) -> Iterator[type[Enum]]:
    """Yield concrete Enum subclasses (len > 0) reachable from root."""
    stack: list[type[Any]] = [root]
    seen: set[type[Any]] = set()
    while stack:
        cls = stack.pop()
        if cls in seen:
            continue
        seen.add(cls)
        if issubclass(cls, Enum) and len(cls) > 0:
            yield cls
        stack.extend(cls.__subclasses__())


class EnumField[T]:
    """Setup independent Descriptor per EnumCls with Lazy data binding"""

    _owners: _typing.ClassVar[set[type[Any]]] = set()

    def __init__(
        self,
        *,
        source: MayNot[
            Loader[[], Mapping[Any, T]] | EnumFieldLoader[Any, T]
        ] = None,
        fallback: MayNot[Loading[[Any], T]] = None,
        cache_fallback: bool = False,
        **tkw: _typing.Unpack[Loader.Input[T]],
    ) -> None:
        self._source: Loader[[], Mapping[Any, T]] = Loader.loading(source)
        self._fallback: Loader[[Any], T] = Loader.loading(fallback, **tkw)
        self._cache_fallback: bool = cache_fallback
        self._name: str = ""
        self._owner: type[Any] = Enum

        self._slots: LazyMap[type[Enum], EnumMemberMap[Any, T]] = LazyMap(
            self._make_slot,
            mode="item",
            cache_fallback=True,
        )

    def __set_name__(self, owner: type[Any], name: str) -> None:
        self._owner: type[Any] = owner
        self._name: str = name
        self._owners.add(owner)

    def __str__(self):
        return f"{self._owner.__name__}.{self._name}"

    def __rich__(self):
        return f"{_c(self._owner.__name__)}.{_c(self._name, 'bold green')}"

    def _make_slot[E: Enum](self, owner: type[E]) -> EnumMemberMap[E, T]:
        return EnumMemberMap(
            owner=owner,
            name=self._name,
            source=self._source.clone(),
            fallback=self._fallback.clone(),
            cache_fallback=self._cache_fallback,
        )

    @_typing.overload
    def __get__[E: Enum](
        self, member: None, owner: type[E]
    ) -> EnumMemberMap[E, T]: ...
    @_typing.overload
    def __get__(self, member: Enum, owner: type[Any]) -> T: ...
    def __get__[E: Enum](
        self, member: E | None, owner: type[E]
    ) -> EnumMemberMap[E, T] | T:
        """Return EnumMemberMap on class access, or resolve member value."""
        slot: EnumMemberMap[E, T] = self._slots[owner]
        return slot if member is None else slot[member]

    @classmethod
    def imports(
        cls,
        path: ModulePath,
        *,
        call_it: bool = True,
        fallback: MayNot[Loading[[Any], T]] = None,
        cache_fallback: bool = False,
        **tkw: _typing.Unpack[Loader.Input[T]],
    ) -> Self:
        """Create lazy field via deferred 'module.path:Attr' resolution."""
        return cls.lazy(
            path.lazy_loader(call_if_callable=call_it),
            fallback=fallback,
            cache_fallback=cache_fallback,
            **tkw,
        )

    @classmethod
    def lazy(
        cls,
        loader: Loader[[], Mapping[Any, T]] | EnumFieldLoader[Any, T],
        *,
        fallback: MayNot[Loading[[Any], T]] = None,
        cache_fallback: bool = False,
        **tkw: _typing.Unpack[Loader.Input[T]],
    ) -> Self:
        """Create lazy field backed by a zero-arg bulk table loader."""
        return cls(
            source=loader,
            fallback=fallback,
            cache_fallback=cache_fallback,
            **tkw,
        )


class EnumFieldMap[E: Enum](MapGate[str, EnumMemberMap[E, Any]]):
    """Per-EnumCls map of field_name -> EnumMemberMap with global registry."""

    _registry: _typing.ClassVar[LazyMap[type[Enum], EnumFieldMap[Any]]]

    def __init__(self, owner: type[E], /) -> None:
        self.owner: type[E] = owner
        super().__init__(
            {
                name: getattr(owner, name)
                for base in reversed(owner.__mro__)
                for name, attr in vars(base).items()
                if isinstance(attr, EnumField)
            }
        )
        if self and len(owner) > 0:
            self._registry[owner] = self

    @classmethod
    def for_enum[M: Enum](cls, owner: type[M]) -> EnumFieldMap[M]:
        """Return (or lazily build) the EnumFieldMap for any Enum/IntFlag."""
        return cls._registry[owner]

    @property
    def is_ready(self) -> bool:
        return all(slot.is_loaded for slot in self.values())

    def validate(self, *, strict: bool = False) -> None:
        """Hydrate and validate all EnumMemberMaps attached to this Enum class."""
        for slot in self.values():
            slot.validate(strict=strict)

    @classmethod
    def validate_all(cls, *, strict: bool = False) -> None:
        """Hydrate and validate every registered EnumField across sstcore."""
        for owner in list(EnumField._owners):
            for enum_cls in _iter_concrete_enums(owner):
                _ = cls._registry[enum_cls]

        for field_map in cls._registry.values():
            if field_map and len(field_map.owner) > 0:
                field_map.validate(strict=strict)


EnumFieldMap._registry = LazyMap(
    EnumFieldMap,
    mode="item",
    cache_fallback=True,
)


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
