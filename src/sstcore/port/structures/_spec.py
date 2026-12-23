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

                     DependencyLevel.sstcore.port.structures[0.3:4]
"""

__all__: list[str] = [
    "SpecBase",
    "DataClassSpec",
    "ParamSpec",
    "ArgSpec",
]


import dataclasses as _dc
import typing as _t
from collections.abc import Mapping
from typing import Any, ClassVar, Self

from .._types import _DataClass
from ..empty import VOID, MayBe
from ..primitives import FieldSet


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
        _plucked = cls.field_names(prefix=prefix).pluck(kwargs, destroy=destroy)
        return cls(**(defaults | _plucked))

    @classmethod
    def merge(cls, *specs: _DataClass, **overrides: Any) -> Self:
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
