"""
Assemble the Components ready to plug-in

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:X]
"""

__all__: list[str] = [
    "CaptureMixin",
    "KeyFormatMixin",
    "FeedMixin",
    "AnnotatedVarMixin",
]

import json
from functools import partial
from pathlib import Path
from typing import Any, ClassVar, Self, overload

from ...._types import _T
from ....empty import VOID, MayNot
from ..._field import UnitField
from ..._frozen import frozendict
from .._engine import (
    AttrView,
    KeyFormatting,
    SlotView,
    VarsView,
    default_keyformat,
    resolve_keyformat,
    tupled_from_json,
    tupled_to_json,
)
from .._zero import (
    JsonTypeError,
    Tupled,
    Variadics,
    is_plain_seq,
    is_string_map,
)


class JsonMixin(Tupled):  # AI: final try didn't worked at all...
    """In-memory JSON conversion and batch file I/O for Tupled classes."""

    __slots__ = ()

    def to_json(self) -> list[str]:
        return tupled_to_json(self)  # ty:ignore FIX:

    @classmethod
    def from_json(cls, data: _T.StrMap, /) -> Self:
        return tupled_from_json(cls, data)  # ty:ignore FIX:

    @classmethod
    def load_json(cls, path: Path, /) -> list[Self]:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise JsonTypeError.expected(cls, raw, what="Array")
        return [tupled_from_json(cls, item) for item in raw]  # ty:ignore FIX:

    @classmethod
    def save_json(
        cls, path: Path, items: _T.Iter[Self], /, *, indent: int = 2
    ) -> list[dict[str, Any]]:
        batch = (items,) if isinstance(items, cls) else items
        payload = [tupled_to_json(item) for item in batch]  # ty:ignore FIX:
        path.write_text(json.dumps(payload, indent=indent), encoding="utf-8")
        return payload  # ty:ignore FIX:


class KeyFormatMixin:
    """Uniform class- and instance-level string key formatting via UnitField."""

    __slots__ = ()

    keyformat = UnitField[KeyFormatting](default_keyformat)

    @classmethod
    def format_key(cls, target: object, /) -> str:
        return (
            target
            if isinstance(target, str)
            else resolve_keyformat(cls)(target)
        )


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


type _Params[T = Any, S = Any] = Any  # REMOVE:


class FeedMixin:  # NEXT: parametrization
    """Uniform callable feeding, currying (.bind), and `@` composition."""

    __slots__ = ()
    _variadics_cls: ClassVar[type[Any]]  # CHECK: _Params? (for the type hint)

    type RawFeedable = _T.Seq | _T.StrMap
    type Feedable = FeedMixin | RawFeedable

    def parts(self) -> Variadics:
        """Return `(positional_tuple, keyword_mapping)` for invoke or compose."""
        raise NotImplementedError(type(self))

    def feed[R](self, func: _T.Call[..., R], /) -> R:
        """Invoke callable with unpacked positional and keyword parts."""
        args, kwargs = self.parts()
        return func(*args, **kwargs)

    def bind[R](self, func: _T.Call[..., R], /) -> partial[R]:
        """Partially bind positional and keyword parts onto callable."""
        args, kwargs = self.parts()
        return partial(func, *args, **kwargs)

    @classmethod
    def merge(cls, left: Variadics, right: Variadics, /) -> _Params[Any, Any]:
        (_a1, _k1), (_a2, _k2) = left, right
        return cls._variadics_cls((*_a1, *_a2), {**_k1, **_k2})

    @staticmethod
    def coerce(target: object, /) -> MayNot[Variadics]:
        """Find `(args_tuple, kwargs_map)` from FeedMixin, Mapping, or Sequence."""
        if isinstance(target, FeedMixin):
            return target.parts()
        if is_string_map(target):
            return (), target
        if is_plain_seq(target):
            return tuple(target), {}
        return None

    @overload
    def __matmul__(self, other: Feedable, /) -> _Params[Any, Any]: ...
    @overload
    def __matmul__[R](self, other: _T.Call[..., R], /) -> R: ...
    def __matmul__(self, other: Any, /) -> Any:
        """Multiply 'args @ kwargs @ params' or apply 'params @ func'"""
        return (
            self.merge(self.parts(), rhs)
            if (rhs := self.coerce(other)) is not None
            else self.feed(other)
            if callable(other)
            else NotImplemented
        )

    def __rmatmul__(self, other: RawFeedable, /) -> _Params[Any, Any]:
        return (
            NotImplemented
            if (lhs := self.coerce(other)) is None
            else self.merge(lhs, self.parts())
        )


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
        """Default merges slots + vars; _Params overrides to split args vs kwargs."""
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
