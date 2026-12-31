# sstcore/port/labor/tkw.py
"""
Cached TypedDict Kwargs Gate with Bidirectional ParamSpec Support

                           DependencyLevel.sstcore.port.labor[0.1:4]
"""

__all__: list[str] = [
    "TypedKwargs",
    "NamedDict",
    "TypedVar",
]

import collections.abc as _cabc
import inspect as _inspect
from collections.abc import Iterator, KeysView, Mapping
from typing import Any, ClassVar, Never, Self

from ..zero import _T, VOID, May, NamedDict, is_
from ._dataclass_spec import SpecBase
from .core import _annotation as _ca
from .core._frozen import frozendict
from .format import addfmt
from .mount._field import UnitField
from .tupled import Kwargs
from .tupled.catalog import TypedVarBase
from .vault import CacheGate

type _Unwrappable = _T.StrMap | Kwargs | SpecBase

# NEXT: finish zero|labor than fix here issues
# NEXT: finish zero|labor than fix here issues
# NEXT: finish zero|labor than fix here issues
# NEXT: finish zero|labor than fix here issues
# NEXT: finish zero|labor than fix here issues


class TypedVar(TypedVarBase):
    icon = UnitField[str]("κ")
    sep = UnitField[str](": ")

    def param(
        self, *, default: Any = VOID, unwrap: bool = True
    ) -> _inspect.Parameter:
        annot = (
            _ca.unwrap_qualifiers(self.annotation)
            if unwrap
            else self.annotation
        )
        resolved = (
            (_inspect.Parameter.empty if self.required else None)
            if default is VOID
            else default
        )
        return _inspect.Parameter(
            self.name,
            kind=_inspect.Parameter.KEYWORD_ONLY,
            default=resolved,
            annotation=annot,
        )


@addfmt(icon="   ", sep=", ")
class TypedKwargs[TD: NamedDict]:
    """Compiled, flyweight-cached schema gate for a TypedDict."""

    __slots__ = (
        "tdcls",
        "items",
        "closed",
        "extra_items",
        "mapped",
        "names",
        "required",
        "optional",
        "readonly",
        "mutable",
    )

    cache: ClassVar[CacheGate[type, TypedKwargs[Any]]]

    tdcls: type[TD]
    items: tuple[TypedVar, ...]
    closed: bool
    extra_items: Any
    mapped: frozendict[str, TypedVar]
    names: frozenset[str]
    required: frozenset[str]
    optional: frozenset[str]
    readonly: frozenset[str]
    mutable: frozenset[str]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.cache = CacheGate(owner=cls)

    def __new__(cls, tdcls: type[TD], /) -> Self:
        if not is_.typed_dict(tdcls):
            raise TypeError(f"Expected TypedDict class, got {tdcls!r}")
        return cls.cache.fetch(  # ty:ignore
            key=tdcls,
            factory=lambda: cls._build(tdcls),
        )

    @classmethod
    def _build(cls, tdcls: type[TD], /) -> Self:
        if not is_.typed_dict(tdcls):
            raise TypeError(f"Expected TypedDict class, got {tdcls!r}")

        required: frozenset[str] = tdcls.__required_keys__
        readonly: frozenset[str] = tdcls.__readonly_keys__
        items = tuple(
            TypedVar(
                name,
                annotation=annotation,
                required=name in required,
                readonly=name in readonly,
            )
            for name, annotation in _ca.read_annotations(tdcls).items()
        )
        if not items:
            raise ValueError(f"TypedDict {tdcls!r} declares no fields")

        unit: Self = object.__new__(cls)
        mapped = frozendict({var.name: var for var in items})
        names = frozenset(mapped.keys())
        _set = object.__setattr__
        _set(unit, "tdcls", tdcls)
        _set(unit, "items", items)
        _set(unit, "closed", is_.typeddict_closed(tdcls))  # FIX: not predicate!
        _set(unit, "extra_items", _ca.typeddict_extra_items(tdcls))
        _set(unit, "mapped", mapped)
        _set(unit, "names", names)
        _set(unit, "required", required)
        _set(unit, "optional", names - required)
        _set(unit, "readonly", readonly)
        _set(unit, "mutable", names - readonly)
        return unit

    #  LINE: -- Flyweight Immutability & Pickling -- -- - -- -- - -- -- - --

    def __setattr__(self, name: str, _value: Any) -> Never:
        raise AttributeError(f"{type(self).__name__}.{name} is immutable")

    def __delattr__(self, name: str) -> Never:
        raise AttributeError(f"{type(self).__name__}.{name} is immutable")

    def __copy__(self) -> Self:
        return self

    def __deepcopy__(self, _memo: Any) -> Self:
        return self

    def __reduce__(self) -> tuple[Any, ...]:
        return (type(self), (self.tdcls,))

    #  LINE: -- Validation, Projection & ParamSpec Bridge -- -- - -- -- - --

    @property
    def is_strictly_closed(self) -> bool:
        """True if unknown keys are forbidden (PEP 728 closed=True)."""
        return self.closed and is_.no_extra_items(self.extra_items)

    def cast(
        self,
        data: _Unwrappable,
        /,
        *,
        strict: bool = True,
        strip_extra: bool = False,
    ) -> TD:
        """Validate mapping/Kwargs/ParamSpec against TD and return clean dict."""
        raw: _T.StrMap = self._require_map(data)
        if strict and (missing := sorted(self.required - raw.keys())):
            raise LookupError(f"{missing=} for {self:v} and {raw=}")

        extra: set[str] = raw.keys() - self.names
        if extra and strict and self.is_strictly_closed:
            raise LookupError(f"extra={sorted(extra)} for {self:v} and {raw=}")

        if extra and (strip_extra or self.is_strictly_closed):
            return {k: v for k, v in raw.items() if k in self.names}  # ty:ignore
        return dict(raw)  # ty:ignore

    def project(self, data: _Unwrappable, /, *, strict: bool = True) -> TD:
        """Narrow a superset mapping or ParamSpec down to TD keys."""
        return self.cast(self & data, strict=strict)

    def split(
        self, data: _Unwrappable, /, *, strict: bool = True
    ) -> tuple[TD, _T.StrDict]:
        """Separate data into (confirmed TD dict, leftover keys)."""
        return self.project(data, strict=strict), data - self

    def parse[S: SpecBase](
        self,
        spec_cls: type[S],
        data: _Unwrappable,
        /,
        *,
        strict: bool = True,
        **defaults: Any,
    ) -> S:
        """Validate incoming kwargs against TD and materialize a ParamSpec."""
        validated: TD = self.cast(data, strict=strict, strip_extra=not strict)
        return spec_cls.absorb(validated, destroy=False, **defaults)

    def split_parse[S: SpecBase](
        self,
        spec_cls: type[S],
        data: _Unwrappable,
        /,
        *,
        strict: bool = True,
        **defaults: Any,
    ) -> tuple[S, _T.StrDict]:
        """Split data into (materialized ParamSpec, leftover keys)."""
        matched, rest = self.split(data, strict=strict)
        return spec_cls.absorb(matched, destroy=False, **defaults), rest

    def parameters(
        self,
        *,
        defaults: May[_T.StrMap] = None,
        exclude: May[_cabc.Set[str]] = None,
        unwrap_qualifiers: bool = True,
    ) -> tuple[_inspect.Parameter, ...]:
        """Project TypedDict items into KEYWORD_ONLY inspect.Parameters."""
        defs: _T.StrMap = defaults or {}
        skip: _cabc.Set[str] = exclude or frozenset()
        return tuple(
            var.param(
                default=defs.get(var.name, VOID),
                unwrap_qualifiers=unwrap_qualifiers,
            )
            for var in self.items
            if var.name not in skip
        )

    #  LINE: -- Container, Set Algebra & FormatMixin -- -- - -- -- - -- --

    def keys(self) -> KeysView[str]:
        return self.mapped.keys()

    def joins(self) -> Iterator[TypedVar]:
        yield from self.items

    def __getitem__(self, key: str) -> TypedVar:
        return self.mapped[key]

    def __iter__(self) -> Iterator[TypedVar]:
        yield from self.items

    def __len__(self) -> int:
        return len(self.items)

    @staticmethod
    def _unwrap(other: object, /) -> May[_T.StrMap]:
        match other:
            case Kwargs():
                return other.data
            case SpecBase():
                return other.to_dict()
            case Mapping():
                return other
            case _:
                return None

    @classmethod
    def _require_map(cls, other: object, /) -> _T.StrMap:
        if (raw := cls._unwrap(other)) is None:
            raise TypeError(
                f"Expected Mapping, Kwargs, or SpecBase, got {type(other)!r}"
            )
        return raw

    @classmethod
    def _keys(cls, other: object, /) -> May[_cabc.Set[str]]:
        match other:
            case TypedKwargs():
                return other.keys()
            case _ if (raw := cls._unwrap(other)) is not None:
                return raw.keys()
            case _cabc.Set():
                return other
            case _:
                return None

    def __and__(self, other: object) -> dict[str, Any]:
        if isinstance(other, TypedKwargs):
            return {k: v for k, v in self.mapped.items() if k in other.keys()}
        if (raw := self._unwrap(other)) is not None:
            return {k: v for k, v in raw.items() if k in self.keys()}
        return NotImplemented

    def __rand__(self, other: object) -> dict[str, Any]:
        return self.__and__(other)

    def __sub__(self, other: object) -> dict[str, TypedVar]:
        if (keys := self._keys(other)) is None:
            return NotImplemented
        return {k: v for k, v in self.mapped.items() if k not in keys}

    def __rsub__(self, other: object) -> dict[str, Any]:
        if (raw := self._unwrap(other)) is None:
            return NotImplemented
        return {k: v for k, v in raw.items() if k not in self.keys()}

    def __or__(self, other: object) -> dict[str, TypedVar]:
        if not isinstance(other, TypedKwargs):
            return NotImplemented
        return {**self.mapped, **other.mapped}

    def __contains__(self, item: object) -> bool:
        if isinstance(item, str):
            return item in self.keys()
        if (raw := self._unwrap(item)) is None:
            return False
        return self.required <= raw.keys() and (
            not self.is_strictly_closed or raw.keys() <= self.keys()
        )


TypedKwargs.cache = CacheGate(owner=TypedKwargs)
