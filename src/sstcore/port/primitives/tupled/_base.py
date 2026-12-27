"""
Most basic parts

- Keep Attr Definition
- Assign general methods and dunders

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:1]
"""

__all__: list[str] = [
    "TupleBase",
    "is_tuplebased",
]

import collections.abc as _cabc
import json
import typing as _typing
from pathlib import Path
from typing import Any, Self

from ..._types import Types as _T  # noqa:N814
from ...empty import VOID
from .._field import UnitField
from ..format import FormatMixin
from . import _forge


def is_tuplebased(target: object, /) -> _typing.TypeIs[TupleBase]:
    # IDEA: classmethod on TupleBase? TupleBase.is_member(...) or similar?
    return isinstance(target, TupleBase)


class TupleBase(FormatMixin, _forge.Tupled):
    """Inject Behaviour into NamedTuples"""

    __iter__: Any
    _fields: tuple[Any, ...]
    icon = UnitField[str]("◈")
    sep = UnitField[str](", ")

    def joins(self) -> _cabc.Iterator[Any]:
        """Stream the visual representation joins (independent of __iter__)."""
        yield from self

    def fields(self) -> _cabc.Iterator[tuple[str, Any]]:
        """Bypass custom __iter__ and yield all valid Member fields"""
        if not _forge.is_namedtuple(self):
            raise TypeError(f"Mix {type(self).__name__} into NamedTuple first!")
        return _forge.iter_tuplefields(self)

    def __reduce__(
        self,
    ) -> tuple[type, _T.Tuple] | tuple[type, _T.Tuple, _T.StrDict]:
        """Provide anchor for Pickling"""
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

        _fields, _defaults, _annotations = _forge.extract_tuple_schema(cls)

        if (n_a := len(args)) > (n_f := len(_fields)):
            # CHECK: TupleError?
            raise TypeError(f"{_fn(cls)} Got {n_a} *args but takes max: {n_f}")
        _tasks = _forge.TupleInputTasks.prepare(_fields, args, kwargs)
        _resolver = _tasks.create_field_resolver(cls, _defaults, _annotations)

        resolved: list[Any | VOID] = [_resolver(f) for f in _fields]

        _missing = [f for f, v in zip(_fields, resolved) if v is VOID]  # noqa:B905
        if _missing or _tasks.pending:
            # CHECK: TupleError?
            raise TypeError(f"{_fn(cls)} failed! {_missing=} [{_tasks}]")

        return cls(*resolved)

    @classmethod
    def write(cls, path: Path, *items: Self, indent: int = 2) -> list[Any]:
        """Serialize Variadic Sequence of instances to a JSON file"""
        serialized: list[Any] = _forge.named_tuple_to_json(items)
        json_data: str = json.dumps(serialized, indent=indent)
        path.write_text(json_data, encoding="utf-8")
        return serialized  # for inspection

    @classmethod
    def read(cls, path: Path, /) -> list[Self]:
        """Deserialize a list of instances from a JSON file."""
        raw: object = json.loads(s=path.read_text(encoding="utf-8"))
        return _forge.named_tuple_from_json(cls, raw)


def _fn(cls) -> str:
    # TASK: resolve (probably with TupleRaiser? or just TupleError as RaiserField needs params... maybe lightweight pre-Raiser?)
    return f" {cls.__name__}.create()"
