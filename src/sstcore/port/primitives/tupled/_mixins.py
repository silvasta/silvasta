"""
Level-0 Reusable Mixins and Object Attribute Capture Views

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:1]
"""

__all__: list[str] = [
    "AttrView",
    "SlotView",
    "VarsView",
    # mixins
    "CaptureMixin",
    "KeyFormatMixin",
    "FeedMixin",
    "AnnotatedVarMixin",
]

import typing as _typing
from enum import StrEnum, auto
from functools import partial
from typing import Any, ClassVar, Literal, Self, overload

from ..._types import _T
from ...empty import VOID, MayNot
from .._field import UnitField
from .._frozen import frozendict
from ..flow import SlotWalker
from . import _core
from ._core import KeyFormatting, Variadics, default_keyformat
from ._error import TupleViewError

if _typing.TYPE_CHECKING:
    from ._params import Params


class AttrView(StrEnum):
    """Shared memberless StrEnum base for attribute capture views."""

    type Vars = Literal["dict", "frozen", "live"]
    type Slot = Literal["dict", "frozen"]

    def apply(self, data: _T.StrMap, /) -> _T.StrMap:
        """Bring the extrated Data into the Member View form"""
        match self.value:
            case "live":
                return data
            case "dict":
                return dict(data)
            case "frozen":
                return frozendict(data)
            case _:
                raise TupleViewError.invalid_view(self, type(self))

    @staticmethod
    def project(view: AttrView.Vars) -> AttrView.Slot:
        """Reduce Dimensionality from Vars Members to Slot Members"""
        return "dict" if view == "live" else view

    @classmethod
    def coerce(cls, view: Any, /) -> Self:
        """Validate and Transform Value into Valid AttrView (Subclass)"""
        try:
            return cls(view)
        except ValueError as error:
            raise TupleViewError.invalid_view(view, cls) from error

    @classmethod
    def snap(cls, data: _T.Map, /, *, view: Any) -> _T.StrMap:
        """Transform the Captured Data into the corresponding View form"""
        mode: Self = cls.coerce(view)
        return mode.apply(data)


class SlotView(AttrView):
    """Capture modes valid for synthesized __slots__ mappings (no live __dict__)"""

    DICT = auto()
    FROZEN = auto()

    type Id = SlotView | AttrView.Slot

    @classmethod  # coerce: Callable[[SlotViewId], Self]
    def coerce(cls, view: Id, /) -> Self:
        return super().coerce(view)

    @classmethod
    def snap(cls, target: object, /, *, view: Id = "dict") -> _T.StrMap:
        """Extract initialized __slots__ across MRO via SlotWalker"""
        data: dict[str, Any] = dict(SlotWalker(target).items())
        return super().snap(data, view=view)


class VarsView(AttrView):
    """Capture modes valid for __dict__ mappings (including live alias)"""

    LIVE = auto()
    DICT = auto()
    FROZEN = auto()

    type Id = VarsView | AttrView.Vars

    @classmethod
    def coerce(cls, view: Id, /) -> Self:
        return super().coerce(view)

    @classmethod
    def snap(cls, target: object, /, *, view: Id = "dict") -> _T.StrMap:
        """Extract __dict__ from target if available (or {})"""
        data: dict[str, Any] = getattr(target, "__dict__", {})
        return super().snap(data, view=view)


#  LINE: -- Behavioral Mixins -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class CaptureMixin:
    """Uniform object-introspection constructors (.vars, .slots, .inspect)."""

    __slots__ = ()

    @classmethod
    def _from_capture(cls, data: _T.StrMap, /) -> Self:
        raise NotImplementedError(cls, data)

    @classmethod
    def _from_slots(cls, data: _T.StrMap, /) -> Self:
        return cls._from_capture(data)

    @classmethod
    def _from_inspect(cls, slots: _T.StrMap, attrs: _T.StrMap, /) -> Self:
        """Default merges slots + vars; Params overrides to split args vs kwargs."""
        data: dict[str, Any] = {**slots, **attrs}
        freeze: bool = isinstance(attrs, frozendict)
        return cls._from_capture(frozendict(data) if freeze else data)

    @classmethod
    def vars(cls, target: object, /, *, view: VarsView.Id = "dict") -> Self:
        return cls._from_capture(VarsView.snap(target, view=view))

    @classmethod
    def slots(cls, target: object, /, *, view: SlotView.Id = "dict") -> Self:
        return cls._from_slots(SlotView.snap(target, view=view))

    @classmethod
    def inspect(
        cls, target: object, /, *, view: AttrView.Vars = "dict"
    ) -> Self:
        return cls._from_inspect(
            SlotView.snap(target, view=AttrView.project(view)),
            VarsView.snap(target, view=view),
        )


class KeyFormatMixin:
    """Uniform class- and instance-level string key formatting via UnitField."""

    __slots__ = ()

    keyformat = UnitField[KeyFormatting](default_keyformat)

    @classmethod
    def format_key(cls, target: object, /) -> str:
        return (
            target
            if isinstance(target, str)
            else _core.resolve_keyformat(cls)(target)
        )


class FeedMixin:
    """Uniform callable feeding, currying (.bind), and `@` composition."""

    __slots__ = ()
    _variadics_cls: ClassVar[type[Any]]  # CHECK: Params?

    type RawFeedable = _T.Seq | _T.StrMap
    type Feedable = FeedMixin | RawFeedable

    def feed[R](self, func: _T.Call[..., R], /) -> R:
        """Invoke callable with unpacked positional and keyword parts."""
        _args, _kwargs = self._feed_parts()
        return func(*_args, **_kwargs)

    def bind[R](self, func: _T.Call[..., R], /) -> partial[R]:
        """Partially bind positional and keyword parts onto callable."""
        _args, _kwargs = self._feed_parts()
        return partial(func, *_args, **_kwargs)

    @overload
    def __matmul__(self, other: Feedable, /) -> Params[Any, Any]: ...
    @overload
    def __matmul__[R](self, other: _T.Call[..., R], /) -> R: ...
    def __matmul__(self, other: Any, /) -> Any:
        """Multiply 'args @ kwargs @ params' or apply 'params @ func'"""
        return (
            self._merge_parts(self._feed_parts(), rhs)
            if (rhs := _coerce_feed_parts(other)) is not None
            else self.feed(other)
            if callable(other)
            else NotImplemented
        )

    def __rmatmul__(self, other: RawFeedable, /) -> Params[Any, Any]:
        return (
            NotImplemented
            if (lhs := _coerce_feed_parts(other)) is None
            else self._merge_parts(lhs, self._feed_parts())
        )

    # TASK: think about exposing:

    def _feed_parts(self) -> Variadics:  # NEXT: what to make public/private?
        """Return (positional_tuple, keyword_mapping) for invocation or composition."""
        raise NotImplementedError(type(self))

    @classmethod  # NEXT: what to make public/private?
    def _merge_parts(
        cls, left: Variadics, right: Variadics, /
    ) -> Params[Any, Any]:  # CHECK:
        (_a1, _k1), (_a2, _k2) = left, right
        return cls._variadics_cls((*_a1, *_a2), {**_k1, **_k2})


# NEXT: what to make public/private? this as FeedMixin.coerce?
def _coerce_feed_parts(target: object, /) -> MayNot[Variadics]:
    """Find (args_tuple, kwargs_map) from FeedMixin, Mapping, or Sequence"""

    if isinstance(target, FeedMixin):
        return target._feed_parts()

    if _core.is_string_map(target):
        return (), target

    if _core.is_plain_seq(target):
        return tuple(target), {}


#  LINE: -- Data-Shape Mixins -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class AnnotatedVarMixin:
    """Shared annotation introspection for variable descriptors (SigVar, TypedVar)."""

    __slots__ = ()

    name: str
    annotation: Any

    @property
    def has_annotation(self) -> bool:
        return self.annotation is not VOID

    @property
    def typename(self) -> str:
        return (
            self.annotation.__name__
            if isinstance(self.annotation, type)
            else f"{self.annotation}"
        )
