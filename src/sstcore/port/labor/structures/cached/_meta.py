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

            DependencyLevel.sstcore.port.structures.cached[0.3.1:0]
"""

__all__: list[str] = [
    "CachedDataclassMeta",
    "computed_dataclass_field",
]


import dataclasses as _dc
import inspect as _i
import typing as _t
from dataclasses import MISSING
from typing import Any, ClassVar

from ....annotate import FilterParams as _FP  # noqa:N814
from ....zero._announce import _DataClass
from ....zero.empty import VOID, MayBe, MayNot
from ...primitives import HashedTuple
from ..map import CacheGate

type Cache = CacheGate[CacheKey, _DataClass]
type CacheKey = tuple[HashedTuple, ...]
type FieldResolver = _t.Callable[[str, Any], Any]


def computed_dataclass_field():
    """Predefine Parameter for Immutable Computed DataClass Field"""
    return _dc.field(init=False, repr=False, compare=False)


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
        return cls.cache.fetch(
            key=tuple(HashedTuple(n, v) for n, v in cls._resolve_fields(bound)),
            factory=lambda: super(CachedDataclassMeta, cls).__call__(
                *bound.args, **bound.kwargs
            ),
        )

    def coerce(cls, _name: str, value: Any, /) -> Any:
        """Subhook: overwrite to prepare value before creation"""
        return value

    @property
    def cache(cls) -> CacheGate[CacheKey, _DataClass]:
        """Public class-level gate: e.g. AttrFilter.cache.hits or print(AttrFilter.cache)"""
        if cls._cache is None:
            cls._cache: Cache = CacheGate[CacheKey, _DataClass](
                owner=_t.cast(type[_DataClass], cls),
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

    def _resolve_fields(
        cls: _FP.Coercing, bound: _i.BoundArguments
    ) -> _t.Iterator[tuple[str, Any]]:
        """Pre-load dataclass fields to resolve missing defaults"""

        fields: dict[str, Any] = getattr(cls, "__dataclass_fields__", {})
        provided_args: set[str] = set(bound.arguments.keys())
        bound.apply_defaults()

        for name, value in bound.arguments.items():
            field: MayBe = fields.get(name, VOID)
            if name not in provided_args and field is not VOID:
                if field.default_factory is not MISSING:
                    value: Any = field.default_factory()
                elif field.default is not MISSING:
                    value: Any = field.default
            bound.arguments[name] = (coerced := cls.coerce(name, value))
            yield name, coerced
