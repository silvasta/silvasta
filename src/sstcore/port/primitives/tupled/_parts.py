"""
Tuples assembled to Params

            DependencyLevel.sstcore.port.primitives.tupled[0.1.2:2]
"""

__all__: list[str] = [
    "Var",
    "Args",
    "ARGS",
    "Kwargs",
    "KWARGS",
    # types & protocols
    "KeyFormatting",  # MOVE: but where?,
    "KeyFilter",  # MOVE: but where?
]

import builtins as _b
import collections.abc as _cabc
import typing as _typing
from collections.abc import Callable
from typing import Any, Literal, Self

from ..._types import Types as _T  # noqa:N814
from ...empty import VOID, MayNot
from .._field import EvalField, UnitField
from .._frozen import frozendict
from ..flow import SlotWalker
from ..format import _fmt
from . import _catalog as _cat
from . import _func
from ._base import TupleBase

# TODO: is_keyfilter(target:object)->bool|TypeIs (used for Params.__sub__ etc.)
type KeyFilter = _cabc.Set[str] | _cabc.Mapping[str, Any] | Kwargs[Any]


# MOVE: to general definitions
class KeyFormatting(_typing.Protocol):
    def __call__(self, target: object, /) -> str:
        """Render the Value to a valid Key"""


# MOVE: to _var?
class Var[T: Any = Any](_cat.NamedValue[T], _cat.FeedMixin, TupleBase):
    """Variable with Name and Value"""

    sep = UnitField[str]("=")
    keyformat = EvalField(lambda v: f"{v}")

    def __new__(cls, name: object, value: T, /) -> Self:
        if not isinstance(name, str):
            name = (
                f"{name}"  # FIX:
                # cls.keyformat(func=lambda name: f"{name}")(name)
                # if (formatter := cls.keyformat._default) is VOID
                # else formatter(name)
            )
        return super().__new__(cls, name, value)

    def __call__(self, *args, **kwargs) -> Any:
        """Invoke the Value if callable or provide its Representation"""
        return (
            self.value(*args, **kwargs)
            if callable(self.value)
            else f"Not Callable: {self}[{self.value!r}]"
        )

    def feed[R](self, func: Callable[..., R], /) -> R:
        return func(**{self.name: self.value})

    @classmethod
    def is_unit(cls, item: object) -> _typing.TypeIs[Self]:
        return isinstance(item, cls)

    @classmethod
    def named(cls, item: Self | T, /) -> Self:
        return item if cls.is_unit(item) else cls(item, item)

    @classmethod
    def gettr(cls, target: object, name: str, /) -> Self:
        """Hit the Target with the Name to get the Attr"""
        return cls(name, getattr(target, name))


#  LINE: -- Variadics -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# MOVE: to _args?
class Args[S: _cabc.Sequence = _T.Tuple](
    _cat.SingleTuple[S], _cat.FeedMixin, TupleBase
):
    """Capture and Visualize Positional Parameter"""

    sep = UnitField[str](", ")
    icon = UnitField[str]("*")
    keyformat = UnitField[KeyFormatting](lambda v: f"{v}")

    if _typing.TYPE_CHECKING:  # CHECK: still needed without TupleBase.mix?

        @classmethod
        def create[Seq: _T.Seq](
            cls, args: MayNot[Seq | Args[Seq]] = None
        ) -> Args[Seq]: ...

    @_typing.overload
    def __new__(cls) -> Args: ...
    @_typing.overload
    def __new__[Seq: _T.Seq](cls, data: Args[Seq], /) -> Args[Seq]: ...
    @_typing.overload
    def __new__[Seq: _T.Seq](cls, data: Seq, /) -> Args[Seq]: ...
    def __new__(cls, data=(), /):
        """Store one sequence in the single slot. Do not unpack it into slots."""
        match data:
            case _ if isinstance(data, cls):  # CHECK: case cls(): ??
                return data
            case _ if isinstance(data, (str, bytes, bytearray)):
                raise TypeError(
                    f"{cls.__name__}() expects a sequence, not {type(data).__name__}"
                )
            case _ if not isinstance(data, tuple):
                # LATER: make like a mode for tuple/list
                data: _T.Tuple = tuple(data)
            # AI_QUESTION: why not check with cls(),str(),bytearray(),tuple(),etc?
        return tuple.__new__(cls, (data,))

    @_typing.overload
    def __getitem__(self, index: _typing.SupportsIndex, /) -> Any: ...
    @_typing.overload
    def __getitem__(self, index: slice, /) -> tuple[Any, ...]: ...
    @_typing.overload
    def __getitem__(self, index: str, /) -> Any: ...
    def __getitem__(self, index: _typing.SupportsIndex | int | slice, /) -> Any:
        """Forward Index to inner Tuple"""
        return (
            self.data[index]
            if isinstance(index, (int, slice))
            else self.kwargs()[index]
        )

    def __add__(self, other: Self | _cabc.Sequence) -> Self:
        # IDEA: extract this like Kwargs._normalize, move to more general Seq/...->Argable (or something like this)
        match other:
            case _ if isinstance(other, type(self)):
                other_seq: _T.Seq = other.data
            case _ if _fmt.is_notext_seq(other):
                other_seq: _T.Seq = tuple(other)
            case _:
                return NotImplemented
        return type(self)((*self.data, *other_seq))

    def __radd__[Seq: _cabc.Sequence](self, other: Seq) -> Seq:
        return (
            _func.merge_into_sequence(other, self.data)  # ty:ignore FIX:
            if _fmt.is_notext_seq(other)
            else NotImplemented
        )

    def keys(self):
        return _cabc.KeysView({i: None for i, _ in enumerate(self)})

    def kwargs(self) -> Kwargs:
        # AI: if this is the only issue for the split I guess some def map(self)->Mapping:... might be better here
        # - or just create some SingleTuple.map|dict|...
        # - or just use the Params @ ... magic to transform this here as well
        """Transform Sequential Args into Mapped Kwargs (unwrapping Vars & deduplicating keys)."""
        out: dict[str, Any] = {}
        for item in self.data:
            name, val = (
                (self.keyformat(item), item)
                if not isinstance(item, Var)
                else item
            )
            out[_fmt.uniqued(name, out)] = val
        return Kwargs(**out)

    def feed[R](self, func: Callable[..., R], /) -> R:
        return func(*self)

    @classmethod
    def absorb(cls, *args) -> Self:
        return cls(args)

    @classmethod
    def slots(cls, target: object, /) -> Self:
        """Build from __slots__ of Target"""
        return cls(
            tuple(Var(name, val) for name, val in SlotWalker(target).items())
        )


ARGS: Args = Args()


# IDEA: split?


# MOVE: to _kwargs?
class Kwargs[M: _T.Map](_cat.SingleTuple[M], _cat.FeedMixin, TupleBase):
    """Capture and Visualize Keyword Parameter"""

    sep = UnitField[str](", ")
    icon = UnitField[str]("**")

    if _typing.TYPE_CHECKING:  # CHECK: still needed without TupleBase.mix?

        @classmethod
        def create(
            cls, kwargs: MayNot[_T.StrMap | Kwargs[Any]] = None
        ) -> Kwargs[Any]: ...

    @property
    def frozen(self):
        return frozendict(self.data)

    @property
    def dict(self):
        return _b.dict(self.data)

    @_typing.overload
    def __new__(cls) -> Kwargs[frozendict[str, Any]]: ...
    @_typing.overload
    def __new__[M2: _T.StrMap](cls, data: Kwargs[M2], /) -> Kwargs[M2]: ...
    @_typing.overload
    def __new__[M2: _T.StrMap](cls, data: M2, /) -> Kwargs[M2]: ...
    @_typing.overload
    def __new__(cls, /, **pairs: Any) -> Kwargs[_T.StrDict]: ...
    def __new__(cls, data: Any = VOID, /, **pairs: Any) -> Any:
        """Store one mapping in the single slot. Never iterate it into slots."""
        match data:
            case _ if data is VOID:
                return tuple.__new__(cls, (pairs or frozendict(),))
            case _ if pairs:
                raise TypeError(
                    f"{cls.__name__}() takes a mapping or keywords, not both"
                )
            case _ if isinstance(data, cls):
                return data
            # AI_QUESTION: why not check with cls(),Mapping(),..?
            case _ if not isinstance(data, _cabc.Mapping):
                raise TypeError(
                    f"{cls.__name__}() expected a mapping, got {type(data).__name__}"
                )
        return tuple.__new__(cls, (data,))

    @_typing.overload
    def _normalize(
        self, target: object, /, *, _set: Literal[False] = False
    ) -> _T.Map | VOID: ...
    @_typing.overload
    def _normalize(
        self, target: object, /, *, _set: Literal[True]
    ) -> _T.Map | _cabc.Set | VOID: ...
    def _normalize(
        self, target: object, /, *, _set: bool = False
    ) -> _T.Map | _cabc.Set | VOID:
        """Prepare Key or Map for Operator"""
        # IDEA: extract this from Kwargs, move to more general Map/...->Kwargable (or something like this)
        match target:
            case _ if isinstance(target, type(self)):
                return target.data
            case _ if isinstance(target, _cabc.Mapping):
                return target
            case _ if _set and isinstance(target, _cabc.Set):
                return target
            case _:
                return VOID

    def __or__(self, other: Self | _T.Map, /) -> Self:
        if (other_map := self._normalize(other)) is VOID:
            return NotImplemented
        _merged = _func.merge_into_mapping(self.data, other_map)
        if _merged is NotImplemented:
            _merged: _T.Map = {**self.data, **other_map}
        return type(self)(_merged)

    @_typing.overload
    def __ror__[K, V](
        self, other: _b.dict[K, V], /
    ) -> _b.dict[K | str, V | Any]: ...
    @_typing.overload
    def __ror__[T: _T.Map](self, other: T, /) -> T: ...
    def __ror__(self, other: _T.Map | object, /) -> Any:
        return (
            NotImplemented
            if not isinstance(other, _cabc.Mapping)
            else _func.merge_into_mapping(other, self.data)
        )

    def __and__(self, other: KeyFilter, /) -> Self:
        return (
            NotImplemented
            if (keys := self._normalize(other, _set=True)) is VOID
            else type(self)({k: v for k, v in self.data.items() if k in keys})
        )

    def __sub__(self, other: KeyFilter, /) -> Self:
        return (
            NotImplemented
            if (keys := self._normalize(other, _set=True)) is VOID
            else type(self)(
                {k: v for k, v in self.data.items() if k not in keys}
            )
        )

    def __iter__(self) -> _cabc.Iterator[Var]:  # ty:ignore
        for name, value in self.data.items():
            yield Var(name, value)

    @_typing.overload
    def __getitem__(self, key: _typing.SupportsIndex, /) -> Any: ...
    @_typing.overload
    def __getitem__(self, key: slice, /) -> tuple[Any, ...]: ...
    @_typing.overload
    def __getitem__(self, key: str, /) -> Any: ...
    def __getitem__(self, key: str | int) -> Any:
        return (
            self[tuple(self.keys())[key]]
            if isinstance(key, (int, slice))
            else self.data[key]
        )

    def keys(self) -> _cabc.KeysView[str]:
        return self.data.keys()

    def args(self) -> Args:
        # AI: if this is the only issue for the split I guess some def seq(self)->Mapping:... might be better here
        # - or just use the SingleTuple.list|tuple|set
        # - or just use the Params @ ... magic to transform this here as well
        """Transform Mapped Kwargs into Sequential Args of Vars."""
        return Args(tuple(self))

    def feed[R](self, func: Callable[..., R], /) -> R:
        return func(**self.data)

    @classmethod
    def absorb(cls, **kwargs) -> Self:
        return cls(kwargs)

    @classmethod
    def vars(cls, target, /, *, view: _cat.VarsView = "dict") -> Kwargs:
        """Build from vars of Target - direct reference with live_view"""
        match view:
            case "live":
                return cls(vars(target))
            case "dict":
                return cls(dict(vars(target)))
            case "frozen":
                return cls(frozendict(vars(target)))

    @classmethod
    def slots(cls, target: object, /, *, frozen: bool = False) -> Kwargs:
        """Build from __slots__ of Target as a Mapping."""
        data: _T.StrDict = dict(SlotWalker(target).items())
        return cls(frozendict(data) if frozen else data)


KWARGS: Kwargs = Kwargs()
