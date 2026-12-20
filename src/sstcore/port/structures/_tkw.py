"""
Define the TypedKwargs Handler for TypedDicts

                     DependencyLevel.sstcore.port.structures[0.1:2]
"""

__all__: list[str] = [
    "TypedVar",
    "TypedKwargs",
]

import collections.abc as _cabc
import typing as _t
from annotationlib import Format, get_annotations
from collections.abc import Iterator, KeysView, Mapping
from dataclasses import dataclass, field
from typing import Any, Self

from typing_extensions import TypedDict

from .._types import Types as _T  # noqa:N814
from ..empty import VOID, MayNot
from ..primitives import Kwargs, TupleBase, UnitField, fmt, frozendict
from ._dataclass import CachedDataclassMeta


class TypedDicting(_t.Protocol):
    """Show the Attributes of a TypedDict"""

    __required_keys__: frozenset[str]
    __optional_keys__: frozenset[str]
    __readonly_keys__: frozenset[str]
    __mutable_keys__: frozenset[str]
    __closed__: MayNot[bool]
    __extra_items__: Any


def is_typeddict(target: object, /) -> _t.TypeIs[TypedDicting]:
    """Is the Target a TypedDict? Then Assign custom Protocol"""
    return _t.is_typeddict(target)


class _TypedVar(_t.NamedTuple):
    name: str
    annotation: Any = VOID
    required: bool = True
    readonly: bool = False


class TypedVar(_TypedVar, TupleBase):
    """Represent one TypedDict Item"""

    icon = UnitField[str]("κ")
    sep = UnitField[str](": ")

    @property  # CHECK: actually needed?
    def is_optional(self) -> bool:
        return not self.required

    @property  # CHECK: actually needed?
    def is_mutable(self) -> bool:
        return not self.readonly

    @property
    def typename(self) -> str:
        return (
            self.annotation.__name__
            if isinstance(self.annotation, type)
            else f"{self.annotation}"
        )

    def __str__(self) -> str:
        read_only: str = "" if self.readonly else ""
        optional: str = "?" if self.is_optional else ""
        _optional_idea = "󰟢"
        # FIX: compare with _format, this rebuilds it somehow
        return f"{self.name}{optional}{read_only}: {self.typename}"

    @classmethod
    def extract(cls, tdcls):
        pass

    def evolve(  # CHECK: this is basically TupleBase.create...
        self,
        *,
        name: str | None = None,
        annotation: Any = VOID,  # NOTE: maybe differs here
        required: bool | None = None,
        readonly: bool | None = None,
    ) -> Self:
        return type(self)(
            name=self.name if name is None else name,
            annotation=self.annotation if annotation is VOID else annotation,
            required=self.required if required is None else required,
            readonly=self.readonly if readonly is None else readonly,
        )


def computed_property_field():  # MOVE: close to CachedDataClassMeta?
    """Predefine Parameter for Immutable Computed DataClass Field"""
    return field(init=False, repr=False, compare=False)


def _iter_annotations(cls: type, /) -> Iterator[tuple[str, Any]]:
    """Evaluate every Annotation immediatly and yield Name,Type"""
    yield from get_annotations(cls, format=Format.FORWARDREF).items()


class CachedTypedKwargsMeta(CachedDataclassMeta, type):
    """Derive to Type the Constructor and add Coercion"""

    def __call__[C: Any, TD: TypedDicting](cls: type[C], tdcls: TD, /) -> C:
        return super().__call__(tdcls)


@dataclass(frozen=True, slots=True)
@fmt(icon="   ", sep=", ")  # LATER: compare with primitives._format
class TypedKwargs[TD](metaclass=CachedTypedKwargsMeta):
    """Mirror one TypedDict and allow for Comparison and Casting"""

    tdcls: type[TD]

    items: tuple[TypedVar, ...] = computed_property_field()
    closed: bool = computed_property_field()
    extra_items: Any = computed_property_field()

    mapped: frozendict[str, TypedVar] = computed_property_field()
    names: frozenset[str] = computed_property_field()
    required: frozenset[str] = computed_property_field()
    optional: frozenset[str] = computed_property_field()
    readonly: frozenset[str] = computed_property_field()
    mutable: frozenset[str] = computed_property_field()

    def __post_init__(self) -> None:
        if not is_typeddict(self.tdcls):
            raise TypeError(f"Expected TypedDict class, got {self.tdcls!r}")
        items: _T.Tuple[TypedVar] = tuple(
            TypedVar(
                name,
                annotation=annotation,
                required=name in (required := self.tdcls.__required_keys__),
                readonly=name in (readonly := self.tdcls.__readonly_keys__),
            )
            for name, annotation in _iter_annotations(self.tdcls)
        )
        if not items:
            raise ValueError(f"{self} has no items... {self.tdcls=}")
        _settr = object.__setattr__
        _settr(self, "items", items)
        _settr(self, "closed", bool(self.tdcls.__closed__))
        _settr(self, "extra_items", self.tdcls.__extra_items__)
        _settr(self, "mapped", frozendict({v.name: v for v in items}))
        _settr(self, "names", frozenset(self.mapped.keys()))
        _settr(self, "required", required)
        _settr(self, "optional", self.names - self.required)
        _settr(self, "readonly", readonly)
        _settr(self, "mutable", self.names - self.readonly)

    # --- Iteration / Lookup / FormatMixin ---

    def cast(self, tkw: _T.StrMap, /, *, strict: bool = True) -> TD:
        """Check if the inserted Map fulfills the Typed Dict"""
        if missing_keys := sorted(self.required - tkw.keys()):
            if strict:
                raise LookupError(f"{missing_keys=} for {self:v} and {tkw=}")
        if extra_keys := sorted(tkw.keys() - self.names):
            if self.closed and strict:
                raise LookupError(f"{extra_keys=} for {self:v} and {tkw=}")
            # CHECK: remove too much keys here?
        return tkw  # ty:ignore

    def split(
        self, data: _T.StrMap | Kwargs, /, strict: bool = True
    ) -> tuple[TD, _T.StrDict]:
        """Separate data into (confirmed TypedDict, leftover keys)"""
        return self.cast(self & data, strict=strict), data - self

    def keys(self) -> KeysView[str]:
        return self.mapped.keys()

    def joins(self) -> Iterator[Any]:
        yield from self.items

    def __getitem__(self, key: str) -> TypedVar:
        return self.mapped[key]

    def __iter__(self) -> Iterator[TypedVar]:
        yield from self.items

    def __len__(self) -> int:
        return len(self.items)

    @staticmethod
    def _keys(other: object, /) -> MayNot[_cabc.Set]:
        match other:
            case TypedKwargs():
                return other.keys()
            case _ if (raw := TypedKwargs._unwrap(other)) is not None:
                return raw.keys()
            case _cabc.Set():
                return other

    @staticmethod
    def _unwrap(other: object) -> MayNot[_T.StrMap]:
        match other:
            case Kwargs():
                return other.data
            case Mapping():
                return other

    def __and__(self, other: object) -> dict[str, Any]:
        return (
            {k: v for k, v in self.mapped.items() if k in other.keys()}
            if isinstance(other, TypedKwargs)
            else {k: v for k, v in raw.items() if k in self.keys()}
            if (raw := self._unwrap(other)) is not None
            else NotImplemented
        )

    def __rand__(self, other: object) -> dict[str, Any]:
        return self.__and__(other)

    def __sub__(self, other: object) -> dict[str, TypedVar]:
        return (
            NotImplemented
            if (keys := self._keys(other)) is None
            else {k: v for k, v in self.mapped.items() if k not in keys}
        )

    def __rsub__(self, other: object) -> dict[str, Any]:
        return (
            NotImplemented
            if (raw := self._unwrap(other)) is None
            else {k: v for k, v in raw.items() if k not in self.keys()}
        )

    def __or__(self, other: object) -> dict[str, TypedVar]:
        return (
            NotImplemented
            if not isinstance(other, TypedKwargs)
            else {**self.mapped, **other.mapped}
        )

    def __contains__(self, item: object) -> bool:
        return (
            item in self.keys()
            if isinstance(item, str)
            else (raw := self._unwrap(item)) is not None
            and (
                self.required <= raw.keys()
                and (not self.closed or raw.keys() <= self.keys())
            )
        )


if __name__ == "__main__":
    # from typing import reveal_type

    class _Test(TypedDict):
        param: int

    class _TestPlus(_Test, TypedDict):
        new: bool

    def _testing(**tkw: _t.Unpack[_TestPlus]):
        TypedKwargs(
            # AI: view in IDE:
            # class TypedKwargs(tdcls: TypedDicting, /)
            # Mirror one TypedDict and allow for Comparison and Casting
            _Test
        )
        _ = tkw
        _test: TypedKwargs[_Test] = TypedKwargs(_Test)

        TypedKwargs(_TypedVar)  # ty:ignore -
        # reveal_type(_test)
        # reveal_type(TypedKwargs.__call__)
        #
        # reveal_type(tkw["new"])
        # y = _test.cast(tkw)
        # reveal_type(y["param"])
        # reveal_type(y["new"])
