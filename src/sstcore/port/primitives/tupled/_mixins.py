"""
Level-0 Reusable Mixins and Object Attribute Capture Views

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:1]
"""

__all__: list[str] = [
    "MapView",
    "VarsView",
    "SlotView",
    "extract_vars",
    "extract_slots",
    "CaptureMixin",
    "FeedMixin",
    "ExplainedMixin",
    "AnnotatedVarMixin",
]

from collections.abc import Callable
from enum import StrEnum
from functools import partial
from typing import Any, ClassVar, Literal, Self

from ..._types import _T
from ...empty import VOID
from .._field import UnitField
from .._frozen import frozendict
from ..flow import SlotWalker
from ..format import EXPLAIN_GATE, FormatGate, FormatSpec, format_explain_body
from ._core import TupleViewError

type VarsView = Literal["live", "dict", "frozen"] | MapView
type SlotView = Literal["dict", "frozen"] | MapView  # FIX: invalid state added?


class MapView(StrEnum):
    # IDEA: some BaseView(StrEnum) -> VarsView|SlotView subclasses
    """Control mutability and aliasing of captured attribute mappings."""

    LIVE = "live"
    DICT = "dict"
    FROZEN = "frozen"

    @classmethod
    def parse(
        cls,
        view: str | MapView,
        /,
        *,
        allow_live: bool = True,  # REMOVE: worst fix ever...
    ) -> MapView:
        try:
            resolved: Self = view if isinstance(view, cls) else cls(view)
        except ValueError as error:
            valid: str = "live, dict, frozen" if allow_live else "dict, frozen"
            raise TupleViewError(view, valid=valid) from error
        if not allow_live and resolved is cls.LIVE:
            raise TupleViewError(view, valid="dict, frozen")
        return resolved

    def apply(self, mapping: _T.StrMap, /) -> _T.StrMap:
        match self:
            case MapView.LIVE:
                return mapping
            case MapView.DICT:
                return dict(mapping)
            case MapView.FROZEN:
                return frozendict(mapping)


def extract_vars(target: object, /, *, view: VarsView = "dict") -> _T.StrMap:
    """Safely extract __dict__ from target (empty mapping for pure-slot objects)."""
    mode: MapView = MapView.parse(view, allow_live=True)
    raw: dict[str, Any] | None = getattr(target, "__dict__", None)
    if raw is None:
        return frozendict() if mode is MapView.FROZEN else {}
    return mode.apply(raw)


def extract_slots(target: object, /, *, view: SlotView = "dict") -> _T.StrMap:
    """Extract initialized __slots__ across MRO via SlotWalker."""
    mode: MapView = MapView.parse(view, allow_live=False)
    data: dict[str, Any] = dict(SlotWalker(target).items())
    return mode.apply(data)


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
        """Default merges slots + vars; Variadics/Params overrides to split args vs kwargs."""
        merged: _T.StrMap = (
            frozendict({**slots, **attrs})
            if isinstance(attrs, frozendict)
            else {**slots, **attrs}
        )
        return cls._from_capture(merged)

    @classmethod
    def vars(cls, target: object, /, *, view: VarsView = "dict") -> Self:
        return cls._from_capture(extract_vars(target, view=view))

    @classmethod
    def slots(cls, target: object, /, *, view: SlotView = "dict") -> Self:
        return cls._from_slots(extract_slots(target, view=view))

    @classmethod
    def inspect(cls, target: object, /, *, view: VarsView = "dict") -> Self:
        mode: MapView = MapView.parse(view, allow_live=True)
        slot_view: MapView = (
            MapView.FROZEN if mode is MapView.FROZEN else MapView.DICT
        )
        return cls._from_inspect(
            extract_slots(target, view=slot_view),
            extract_vars(target, view=mode),
        )


class FeedMixin:
    """Uniform callable feeding, currying (.bind), and `@` composition."""

    __slots__ = ()

    _variadics_cls: ClassVar[type[Any]]

    def _feed_parts(self) -> tuple[_T.Tuple, _T.StrMap]:
        """Return (positional_tuple, keyword_mapping) for invocation or composition."""
        raise NotImplementedError(type(self))

    def feed[R](self, func: Callable[..., R], /) -> R:
        """Invoke callable with unpacked positional and keyword parts."""
        _args, _kwargs = self._feed_parts()
        return func(*_args, **_kwargs)

    def bind[R](self, func: Callable[..., R], /) -> partial[R]:
        """Partially bind positional and keyword parts onto callable."""
        _args, _kwargs = self._feed_parts()
        return partial(func, *_args, **_kwargs)

    # def __matmul__(self, other: Any, /) -> Any:
    #     if isinstance(other, FeedMixin):
    #         _a1, _k1 = self._feed_parts()
    #         _a2, _k2 = other._feed_parts()
    #         return self._variadics_cls((*_a1, *_a2), {**_k1, **_k2})
    #     if callable(other):
    #         return self.feed(other)
    #     return NotImplemented
    #
    # def __rmatmul__[R](self, func: Callable[..., R], /) -> R:
    #     # NEXT: what about seq/map?
    #     # NEXT: probably only allow V @ func, never func @ V ?
    #     return self.feed(func) if callable(func) else NotImplemented

    def __matmul__[R](self, other: Any | Callable[..., R], /) -> R:
        # IDEA: call from left->right: params @ func
        # - but stack from right->left: params1 @ params2 @ args @ kwargs
        return NotImplemented if callable(other) else self.feed(other)

    def _combine(self, other: FeedMixin) -> Any:
        _a1, _k1 = self._feed_parts()
        _a2, _k2 = other._feed_parts()
        return self._variadics_cls((*_a1, *_a2), {**_k1, **_k2})

    def __rmatmul__[V](self, other: V, /) -> V:
        # TASK: accept as well Argable|Kwargable? (without Args|Kwargs)
        return (
            self._combine(other)
            if isinstance(other, FeedMixin)
            else NotImplemented
        )


#  LINE: -- Data-Shape Mixins -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ExplainedMixin:  # CHECK: actually needed/useful?
    """Formatting gate, brief/full callability, and Rich panel rendering."""

    __slots__ = ()

    origin: Any
    title: str
    detail: Any

    format_gate: ClassVar[FormatGate] = EXPLAIN_GATE
    icon = UnitField[str]("ⓘ")
    sep = UnitField[str](" — ")

    def __call__(self, *, brief: bool = False) -> str:
        """Render human-readable explanation (brief title or multiline full)."""
        return self.__format__("t" if brief or not self.detail else "vn")

    def __rich__(self) -> Any:
        from rich.console import Group
        from rich.panel import Panel

        return Group(Panel(f"{self:t}"), Panel(f"{self:vn}"))

    def format_body(self, spec: FormatSpec, /) -> str:
        return format_explain_body(self, spec)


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
        if self.annotation is VOID:
            return "Any"
        return (
            self.annotation.__name__
            if isinstance(self.annotation, type)
            else f"{self.annotation}"
        )
