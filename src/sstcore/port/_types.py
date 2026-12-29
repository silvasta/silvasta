"""
Group TypeDefs as Classes and Merge them to Modules

- bundle loose type definitions for the different port modules
- belongs to their corresponding port module, import from there, not from here!

Import like: (replace sstcore by ...relative dots)
    from sstcore.port._types import Types as _T # noqa:N814

                             DependencyLevel.sstcore.port.link[0:0]
"""

__all__: list[str] = [
    "Types",
    "RegistryTypes",
    "StackTypes",
    "StubTypes",
]

import collections.abc as _cabc
import typing as _typing
from typing import Any, Literal

from .empty import VOID, MayBe


class _LockedClsMeta(type):
    """
    Disable Mutation and Instantiation for NameSpace Only Classes

    Currently Exposed at:
        from sstcore.primitives import LockedClsMeta
    """

    _name: str = "Locked"

    def _show(cls, name: str = "") -> str:
        return f"{cls._name}[{cls.__name__}{f'.{name}' if name else ''}]"

    def __call__(cls, *_, **__) -> _typing.Never:
        raise TypeError(f"{cls._show()} is Not available as Instance!")

    def __setattr__(cls, name: str, _value: Any) -> _typing.Never:
        raise AttributeError(f"{cls._show(name)} is read-only")

    def __delattr__(cls, name: str) -> _typing.Never:
        raise AttributeError(f"{cls._show(name)} cannot be deleted")


class Types(metaclass=_LockedClsMeta):
    """Collect Types.. for Types: Meta, Mixin, Composite Stuff"""

    # IDEA: Mount VOID,May|Be|Not here?

    # sequence
    type Tuple[T = Any] = tuple[T, ...]
    type StrTuple = Tuple[str]
    type Seq[T = Any] = _cabc.Sequence[T]
    type StrSeq = Seq[str]
    # mapping
    type StrDict[V = Any] = dict[str, V]
    type Map[K = Any, V = Any] = _cabc.Mapping[K, V]
    type StrMap[V = Any] = Map[str, V]
    type MutMap[K = Any, V = Any] = _cabc.MutableMapping[K, V]
    type MutStrMap[V = Any] = MutMap[str, V]
    # collect
    type Set[T] = set[T] | frozenset[T]
    type StrSet = Set[str]
    # iteration
    type Iter[T = Any] = _cabc.Iterable[T]
    type StrIter = Iter[str]
    type Yield[T = Any] = _cabc.Iterator[T]
    type YieldVar[V] = _cabc.Iterator[tuple[str, V]]
    # callable
    type Call[**P, R = Any] = _cabc.Callable[P, R]
    type Void[**P] = Call[P, None]  # CHECK: or return Any?
    type StrCall[T = Any] = Call[[str], T]
    type Predicate[**P] = Call[P, bool]
    type Bool[**P] = Call[P, bool]  # CHECK: if that makes sense
    type Factory[T = Any] = Call[..., T]
    type Loader[T = Any] = Call[[], T]

    # mixing, composition, meta
    type Proto = type
    type Mixin = type
    type Bases[Unit = Any] = Tuple[type[Unit]]
    type NameSpace = dict[str, Any]

    type Errors[E: BaseException = Exception] = Tuple[type[E]]  # CHECK: ._error

    # experimental
    type _Intersect[T, S] = type[T & S]  # ty:ignore
    type _NoIntersect[T, S] = type[T]


#  LINE: -- Collected Definitions of: type ... = ... -- -- - -- -- - -- -- - --


class RegistryTypes(metaclass=_LockedClsMeta):
    """
    Collect all Types for the Registry:

    - Definition: port.register
    - Production: brick.vault
    - Manufacture: forge.registry (not already exists)
    """

    # REMOVE: replace usage by Types, use _T.* for general, _RT.* for Registry
    type Tuple[T] = tuple[T, ...]
    type Map[K, T] = _cabc.Mapping[K, T]
    type Dict[K, T] = dict[K, T]

    type Key = str
    type Index = int | slice
    type Selector[T] = (
        RegistryTypes.Key
        | RegistryTypes.Index
        | RegistryTypes.Predicate[T]
        | tuple[Any, ...]
        | _cabc.Hashable
    )
    type Predicate[T] = _cabc.Callable[[T], bool]  # REMOVE: on _T now
    type Vaulting = slice | RegistryTypes.Predicate | RegistryTypes.Tuple

    type Vault = _cabc.Sequence | _cabc.Mapping
    type TypedVault[T] = (
        list[T] | RegistryTypes.Tuple[T] | RegistryTypes.Dict[Any, T]
    )


_T = Types


class StackTypes(metaclass=_LockedClsMeta):
    # MOVE: port.stacking @StackingCore cleanup
    """Types for Stacking Pipeline"""

    type Map[ValueT] = _cabc.Mapping[str, ValueT]
    type StackData[ValueT] = ValueT | _cabc.Callable[..., ValueT]
    type LayerData[ValueT] = StackTypes.Map[StackTypes.StackData[ValueT]]

    type Accumulated[ValueT] = dict[str, list[ValueT]]


class StubTypes(metaclass=_LockedClsMeta):
    # MOVE: port.annotate @StubWriter cleanup
    type ProtoType = type
    type AttrName = str
    type RawObject = object
    type PublicMember = tuple[AttrName, RawObject, AttrKind]

    type AttrKind = Literal["property", "method", "attribute"]
    type TypeHints = dict[str, Any]
    type OverLoads = _cabc.Sequence[_cabc.Callable[..., Any]]


class CallingTypes(metaclass=_LockedClsMeta):
    # MOVE: maybe port.represent? @Reflect|ArgCast cleanup
    type CastPlan = dict[str, _ArgCasting]
    type CastRegistry = dict[Any, _ArgCasting]
    type Castable = _cabc.Callable[..., Any] | type[Any]  # REMOVE:
    type Data = _cabc.MutableMapping[str, Any]


@_typing.runtime_checkable
class _ArgCasting[T = Any](_typing.Protocol):
    # MOVE: maybe port.represent? @ArgCast cleanup
    """Cast, Coerce, Resolve and/or Validate Function Input"""

    def __call__(self, target: Any, /, *, default: MayBe[T] = VOID) -> T:
        """Validate Target in ArgCast-Pipeline"""


#  LINE: -- Protocols (needed internally before public expose) -- -- - -- -- - -- -- - -- -- - -- -- - -- --
#  -> check port.represent for complete collection


@_typing.runtime_checkable
class _Stringable(_typing.Protocol):
    def __str__(self) -> str: ...


type _Stringables = _cabc.Iterable[_Stringable]


@_typing.runtime_checkable
class _DataClass(_typing.Protocol):
    """Define the minimal Shape for typing a DataClass"""

    __dataclass_fields__: _typing.ClassVar[dict[str, Any]]


class _CliSerial(_typing.Protocol):
    def __cabcli__(self):
        """Ignore the CliDTO_cabcovariant return value"""


@_typing.runtime_checkable
class _LogStringable(_typing.Protocol):
    def __repr__(self) -> str:
        """Concate the Event info directly into a (usually very) long String"""


@_typing.runtime_checkable
class _RichView(_typing.Protocol):
    def __rich__(self): ...


@_typing.runtime_checkable
class _RichConsolable(_typing.Protocol):
    def __rich_console__(self, console, options):
        """Just extend the Renderable type"""
