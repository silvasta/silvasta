"""
ExplainedTuple

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:5]
"""

__all__: list[str] = [
    "ExplainedTuple",
]

from collections.abc import Iterable, Mapping
from typing import Any, Self

from ._base import TupleBase
from ._catalog import ExplainedData
from ._core import TupleKeyError, TupleValueError


class ExplainedTuple[T: Any = Any](ExplainedData[T], TupleBase):
    """Hold explanation data and formatting rules for an origin object or Enum/IntFlag."""

    @classmethod
    def table(cls, *items: Self) -> dict[T, Self]:
        """Build an origin -> ExplainedTuple mapping, rejecting duplicate keys."""
        out: dict[T, Self] = {}
        for item in items:
            if item.origin in out:
                raise TupleValueError(
                    f"Duplicate ExplainedTuple origin: {item.origin!r}"
                )
            out[item.origin] = item
        return out

    @classmethod
    def resolve(cls, flag: T) -> ExplainedTuple[T]:
        explain: Any = getattr(flag, "explain", None)
        if isinstance(explain, cls):
            return explain
        for attr in vars(type(flag)).values():
            if type(attr).__name__ == "EnumField":
                val: Any = getattr(flag, attr.public_name, None)
                if isinstance(val, cls):
                    return val
        raise TupleKeyError(flag)

    @classmethod
    def combine(
        cls,
        member: T,
        table: Mapping[T, ExplainedTuple[T]] | None = None,
    ) -> Self:
        """
        Synthesize a composite ExplainedTuple for a combined Flag/IntFlag member

        - Work both as a 1-arg LazyMap fallback and as a 2-arg explicit combiner

        """
        flags: tuple[T, ...] = (
            tuple(member) if isinstance(member, Iterable) else ()
        )
        if not flags or (len(flags) == 1 and flags[0] == member):
            raise TupleKeyError(member)

        parts: list[ExplainedTuple[T]] = (
            [cls.resolve(flag) for flag in flags]
            if table is None
            else [table[flag] for flag in flags]
        )

        return cls(
            origin=member,
            title="\n".join(f"[{r.origin.value}] {r.title}" for r in parts),
            detail="\n".join(
                f"[{r.origin.value}] {r.detail}" for r in parts if r.detail
            ),
        )
