"""
Define the Behaviour of DataClasses

- ParamSpec: Root for Input Parsing

- CachedDataclassMeta: Flyweight Cache

    Warning: Limitations & Future Pipeline Pitfalls

     1. Non-Deterministic Factories: Avoid random, UUID, or timestamp
        factories. They execute during cache key generation and again on
        instantiation, causing permanent misses and silent cache bloat.

     2. Immutability (Shared State): Fetched instances are globally shared.
        Mutating an instance post-creation corrupts the cached state for
        all subsequent retrievals.

                     DependencyLevel.sstcore.port.structures[0.1.2]
"""

__all__: list[str] = [
    "DataClass",
    "CachedDataclassMeta",
    "create_field_resolver",
    "SpecBase",
    "DataClassSpec",
    "ParamSpec",
    "ArgSpec",
]


import dataclasses as _dc
import inspect as _i
import typing as _t
from collections.abc import Mapping
from dataclasses import MISSING
from typing import Any, ClassVar, Self

from .._types import _DataClass as DataClass
from ..annotate import FilterParams as _FP  # noqa:N814
from ..empty import VOID, MayBe, MayNot
from ..primitives import FieldSet, HashedTuple
from ._gate import CacheGate

type Cache = CacheGate[CacheKey, DataClass]  # TODO: some LockedCls
type CacheKey = tuple[HashedTuple, ...]
type FieldResolver = _t.Callable[[str, Any], Any]
type CoercedIter = _t.Iterator[tuple[str, Any]]


class CachedDataclassMeta(type):
    """Intercept DataClass Init to Coerce and provide Flyweight Cache"""

    if _t.TYPE_CHECKING:
        __dataclass_fields__: ClassVar[dict[str, _dc.Field[Any]]]

    def __init__(cls, name: str, bases: tuple, namespace: dict[str, Any]):
        """Setup Cache and lazy load Signature to avoid import-time overhead"""
        super().__init__(name, bases, namespace)

        cls._sig: MayNot[_i.Signature] = None
        cls._cache_max: MayNot[int] = namespace.get(
            "__cache_max__", getattr(cls, "__cache_max__", None)
        )
        cls._cache: MayNot[Cache] = None

    def __call__(cls, *args, **kwargs):
        """
        Bypass __init__ on cached hits and avoid dataclass FrozenInstanceError

        - Map Arg/Kwargs using the DataClass Signature
        - Build Hashable CacheKey by normalizing unhashable list/set/maps
        - Provide fetched unique Instance, create and cache if needed

        """

        bound: _i.BoundArguments = cls.__signature__.bind(*args, **kwargs)
        resolver: FieldResolver = create_field_resolver(cls, bound)
        cache_key: CacheKey = tuple(
            HashedTuple(name, resolver(name, value))
            for name, value in bound.arguments.items()
        )
        return cls.cache.fetch(
            cache_key,
            factory=lambda: super(CachedDataclassMeta, cls).__call__(
                *bound.args, **bound.kwargs
            ),
        )

    def __call__1(cls, *args, **kwargs):
        bound: _i.BoundArguments = cls.__signature__.bind(*args, **kwargs)
        return cls.cache.fetch(
            key=tuple(HashedTuple(n, v) for n, v in resolve_fields(cls, bound)),
            factory=lambda: super(CachedDataclassMeta, cls).__call__(
                *bound.args, **bound.kwargs
            ),
        )

    def coerce(cls, _name: str, value: Any, /) -> Any:
        """Subhook: overwrite to prepare value before creation"""
        return value

    @property
    def cache(cls) -> CacheGate[CacheKey, DataClass]:
        """Public class-level gate: e.g. AttrFilter.cache.hits or print(AttrFilter.cache)"""
        if cls._cache is None:
            cls._cache: Cache = CacheGate[CacheKey, DataClass](
                owner=_t.cast(type[DataClass], cls),
                max_size=cls._cache_max,
            )
        return cls._cache

    @property
    def __signature__(cls) -> _i.Signature:
        """Expose DataClass.__init__ signature instead of Meta.__call__"""
        if cls._sig is None:
            sig: _i.Signature = _i.signature(cls.__init__)
            cls._sig: _i.Signature = sig.replace(
                parameters=tuple(sig.parameters.values())[1:]
            )
        return cls._sig


def create_field_resolver(
    cls: _FP.Coercing, bound: _i.BoundArguments
) -> FieldResolver:
    """Pre-load dataclass fields to resolve missing defaults"""

    fields: dict[str, Any] = getattr(cls, "__dataclass_fields__", {})
    provided_args: set[str] = set(bound.arguments.keys())
    bound.apply_defaults()

    def resolve(name: str, value: Any) -> Any:
        field: MayBe = fields.get(name, VOID)
        if name not in provided_args and field is not VOID:
            if field.default_factory is not MISSING:
                value: Any = field.default_factory()
            if field.default is not MISSING:
                value: Any = field.default
        bound.arguments[name] = (coerced := cls.coerce(name, value))
        return coerced

    return resolve


def resolve_fields(cls: _FP.Coercing, bound: _i.BoundArguments) -> CoercedIter:
    """Pre-load dataclass fields to resolve missing defaults"""

    fields: dict[str, Any] = getattr(cls, "__dataclass_fields__", {})
    provided_args: set[str] = set(bound.arguments.keys())
    bound.apply_defaults()

    for name, value in bound.arguments.items():
        field: MayBe = fields.get(name, VOID)
        if name not in provided_args and field is not VOID:
            if field.default_factory is not MISSING:
                value: Any = field.default_factory()
            if field.default is not MISSING:
                value: Any = field.default
        bound.arguments[name] = (coerced := cls.coerce(name, value))
        yield coerced


def ___create_field_resolver(cls: _FP.Coercing, args: set[str]):
    """Pre-load dataclass fields to resolve missing defaults"""

    fields: dict[str, Any] = getattr(cls, "__dataclass_fields__", {})

    def resolve(name: str, value: Any) -> Any:
        if name not in args and (field := fields.get(name, VOID)) is not VOID:
            if field.default_factory is not MISSING:
                value: Any = field.default_factory()
            if field.default is not MISSING:
                value: Any = field.default

        return cls.coerce(name, value)

    return resolve


#  LINE: -- Specs -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SpecBase:
    """Collect Utils for DataClasses and Specs"""

    if _t.TYPE_CHECKING:
        __dataclass_fields__: ClassVar[dict[str, _dc.Field[Any]]]

    def evolve(self, **changes: Any) -> Self:
        """Provide new instance with updated fields"""
        return _dc.replace(self, **changes)

    def to_dict(self):
        """Extract all fields into dict without deepcopy"""
        return self.field_names().pull(self)

    @classmethod
    def field_names(cls, prefix: str = "") -> FieldSet:
        """Cached set of dataclass field names."""
        return FieldSet.absorb(cls, prefix=prefix)

    @classmethod
    def is_unit(cls, target: object, /) -> _t.TypeIs[Self]:
        return isinstance(target, cls)

    @classmethod
    def absorb(
        cls,
        kwargs: Mapping[str, Any],
        /,
        *,
        prefix: str = "",
        destroy: bool = True,
        **defaults: Any,
    ) -> Self:
        """Extract matching fields from kwargs to create new instance"""
        # TASK: test this!!!
        # IMPORTANT:
        _plucked = cls.field_names(prefix=prefix).pluck(kwargs, destroy=destroy)
        return cls(**(defaults | _plucked))

    @classmethod
    def merge(cls, *specs: DataClass, **overrides: Any) -> Self:
        """Merge multiple partial specs shallowly into a composite spec."""
        return cls(**(cls.field_names().pull(*specs) | overrides))

    def extract[S: SpecBase](self, target_cls: type[S], **overrides) -> S:
        """Project matching fields from self into a target Spec class."""
        return target_cls.merge(self, **overrides)


#  LINE: -- Spec Origin -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@_t.dataclass_transform(kw_only_default=True, frozen_default=True)
class DataClassSpec(SpecBase):
    """Base for Input-Sanitizing dataclass Specs"""

    def __init_subclass__(
        cls,
        *,
        kw_only: bool = True,
        frozen: bool | None = None,
        abstract: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init_subclass__(**kwargs)
        if not abstract:
            if frozen is None:
                frozen: bool = _has_frozen_base(cls)
            _dc.dataclass(kw_only=kw_only, frozen=frozen)(cls)


def _has_frozen_base(cls) -> bool:
    return any(
        getattr(base, "__dataclass_params__", None) is not None
        and base.__dataclass_params__.frozen
        for base in cls.__mro__[1:]
    )


#  LINE: -- Applied Specs -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ParamSpec(DataClassSpec, abstract=True):
    """Confirm Input and apply Defaults - Pair with TypedDict"""


class ArgSpec[T](DataClassSpec, frozen=True):
    """Single-Target Validation with ArgCast"""

    target: T

    @classmethod
    def ok(cls, target: MayBe[_t.Any] = VOID, /, **kwargs) -> T:
        """Execute all Steps and provide confirmed Target"""
        return cls.normalize(target, **kwargs).validate()

    @classmethod
    def normalize(cls, target: MayBe[_t.Any] = VOID, /) -> _t.Self:
        """Create ArgSpec with confirmed Input"""
        raise NotImplementedError(target)

    def validate(self) -> T:
        """Execute all Checks that the Target must fulfill"""
        return self.target
