"""
TupleBase: Formatting, Smart Factory, Immutable Evolution, and JSON I/O

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:3]
"""

__all__: list[str] = [
    "TupleBase",
    "is_tuplebased",
]

import json
import typing as _typing
from pathlib import Path
from typing import Any, Self

from ..._types import Types as _T  # noqa:N814
from .._field import UnitField
from ..format import FormatMixin
from . import _core
from ._core import Tupled
from ._error import TupleCreateError, TupleTypeError
from ._forge import extract_tuple_schema
from ._json import named_tuple_from_json, named_tuple_to_json


def is_tuplebased(target: object, /) -> _typing.TypeIs[TupleBase]:
    """Is the target a TupleBase instance?"""
    return isinstance(target, TupleBase)


class TupleBase(FormatMixin, Tupled):
    """Inject Formatting, Construction, Evolution, and JSON I/O into Tuples"""

    __iter__: Any
    _fields: _T.Tuple
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")

    def joins(self) -> _T.Iter:
        """Stream the visual representation joins (independent of __iter__)."""
        yield from self

    def fields(self) -> _T.Iter[tuple[str, Any]]:
        """Bypass custom __iter__ and yield all valid Member fields"""
        if not _core.is_namedtuple(self):
            raise TupleTypeError.unmixed_base(self)
        return _core.iter_tuplefields(self)

    def __reduce__(
        self,
    ) -> tuple[type, _T.Tuple] | tuple[type, _T.Tuple, _T.StrDict]:
        """Provide pickle reduction bypassing custom __iter__"""
        raw_fields: _T.Tuple = tuple(tuple.__iter__(self))  # ty:ignore
        if state := getattr(self, "__dict__", None):
            return type(self), raw_fields, state
        return type(self), raw_fields

    @classmethod
    def mix[T](cls, target: type[T], /) -> _T._NoIntersect[T, Self]:
        """Inject Behaviour into Named Tuples"""
        namespace: dict[str, Any] = {
            "__qualname__": target.__qualname__,
            "__module__": target.__module__,
            "__doc__": target.__doc__,
        }
        return type(target.__name__, (target, cls), namespace)  # ty:ignore

    @classmethod
    def create(cls, *args: Any, **kwargs: Any) -> Self:
        """
        Universal smart factory for any TupleBase NamedTuple.

        Supports:
          - None fallback to empty defaults / child .create()
          - Auto-coercion of raw Sequences/Mappings into child TupleBase types
          - Flattened prefix kwargs (e.g. text_args=..., error_kwargs=...)

        """
        if len(args) == 1 and not kwargs and isinstance(args[0], cls):
            return args[0]
        return cls(*extract_tuple_schema(cls).resolve(cls, args, kwargs))

    def evolve(self, **changes: Any) -> Self:  # TODO: how to type this?
        # TASK: figure out setup for typing TupleBase.evolve and TupleBase.create:
        # IDEAS: **`TupleBase.create` & `TupleBase.evolve` Standardization (`_forge.py` & `_base.py`, levels `1`–`3`)**:
        # - **Runtime**: `TupleSchema.resolve_evolve()` brings `evolve()` to full parity with `create()`: it supports direct field updates, child `TupleBase` coercion, and recursive flattened prefix updates (e.g., `rp.evolve(error_kwargs={"x": 1})` evolves `rp.error` in place without wiping `rp.error.args`).
        # - **Typing**: Two zero-overhead `ParamSpec` mechanisms eliminate duplicated `if TYPE_CHECKING:` blocks:
        #   - `@TupleBase.shaped(spec_fn)` — mixes `TupleBase` into a `NamedTuple` *and* binds `spec_fn`'s signature (including `**tkw: Unpack[TypedDict]`) to both `.create()` and `.evolve()`.
        #   - `create, evolve = TupleBase.typed_ops(spec_fn)` — 1-liner descriptor pair for explicit `TupleBase` subclasses that preserves `Self` polymorphism on subclasses.
        """Return a new instance with updated fields, routed through cls.__new__."""
        current: dict[str, Any] = dict(self.fields())
        if unknown := changes.keys() - current.keys():
            pending: _T.StrDict = {k: changes[k] for k in unknown}
            raise TupleCreateError(type(self), pending=pending)
        current.update(changes)
        return type(self)(*[current[field] for field in type(self)._fields])

    @classmethod  # TODO: version for self? maybe only for self?
    def write(cls, path: Path, *items: Self, indent: int = 2) -> list[Any]:
        """Serialize a variadic sequence of instances to a JSON file."""
        serialized: list[Any] = named_tuple_to_json(items)
        json_data: str = json.dumps(serialized, indent=indent)
        path.write_text(json_data, encoding="utf-8")
        return serialized

    # TASK: create setup with read_one/multi and write_one/multi with and without Path

    @classmethod
    def read(cls, path: Path, /) -> list[Self]:
        """Deserialize a list of instances from a JSON file."""
        raw: object = json.loads(s=path.read_text(encoding="utf-8"))
        return named_tuple_from_json(cls, raw)
