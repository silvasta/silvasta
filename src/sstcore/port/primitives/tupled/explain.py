"""
ExplainedTuple

Info: after splitting this to _catalog and _mixins again everything assembled here
- no benefit of centralized ExplainedBase or ExplainedMixin
- so far once used for derivation, full features here are needed/desired for that
-> just derive like: ExplainedTest(ExplainedTuple):... and fine

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:X]
"""

from pathlib import Path

__all__: list[str] = [
    "ExplainedTuple",
]

# NEXT: set all private!
from collections.abc import Iterable, Mapping
from typing import Any, ClassVar, Self, reveal_type

# NEXT: set all private!
from .._field import UnitField
from ..format import EXPLAIN_GATE, FormatGate, FormatSpec, format_explain_body
from ._base import TupleBase
from ._zero import TupleKeyError, TupleValueError
from .catalog import ExplainedData


class ExplainedTuple[T: Any = Any](ExplainedData[T], TupleBase):
    """Hold explanation data and formatting rules for an origin object or Enum/IntFlag."""

    __slots__ = ()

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

    @classmethod
    def table(cls, *items: Self) -> dict[T, Self]:
        """Build an origin -> ExplainedTuple mapping, rejecting duplicate keys."""
        out: dict[T, Self] = {}
        for item in items:
            if item.origin in out:
                raise TupleValueError.duplicated(item.origin)
            out[item.origin] = item
        return out

    @classmethod
    def resolve(cls, flag: T) -> ExplainedTuple[T]:
        # TODO: explain, and write ErrorMsg
        explain: Any = getattr(flag, "explain", None)
        if isinstance(explain, cls):
            return explain
        for attr in vars(type(flag)).values():
            if type(attr).__name__ == "EnumField":
                val: Any = getattr(flag, attr.public_name, None)
                if isinstance(val, cls):
                    return val
        raise TupleKeyError.missing(flag)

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


if __name__ == "__main__":
    from rich import print

    tup = ExplainedTuple(
        UnitField, "The Field for Tuples", "\n".join("bla,..." * 5)
    )
    print(tup)
    reveal_type(tup.json)
    reveal_type(type(tup).json)

    type(tup).json.write(Path.cwd() / "tup.json", tup)  # ty:ignore FIX:
