"""
ExplainedTuple

                           DependencyLevel.sstcore.port.link[0.1:3]
"""

__all__: list[str] = [
    "ExplainedTuple",
]

from collections.abc import Iterable, Mapping
from typing import Any, ClassVar, Self

from . import _format
from ._field import UnitField
from ._format import EXPLAIN_GATE, FormatGate, FormatSpec
from ._tupled import TupleBase, _ExplainBase


class ExplainedTuple[T: Any = Any](_ExplainBase[T], TupleBase):
    """Hold explanation data and formatting rules for an origin object or Enum/IntFlag."""

    format_gate: ClassVar[FormatGate] = EXPLAIN_GATE
    icon = UnitField[str]("ⓘ")
    sep = UnitField[str](" — ")
    # render = ClsField[Callable[[Any], Any] | None](None)

    def __call__(self, *, brief: bool = False) -> str:
        """Render human-readable explanation (brief title or multiline full)"""
        return self.__format__("t" if brief or not self.detail else "vn")

    def __rich__(self) -> Any:
        # if self.render is not None:
        #     return self.render(self)

        # def render(self) -> Any:
        from rich.console import Group
        from rich.panel import Panel

        _header = Panel(f"{self:t}")
        _body = Panel(f"{self:vn}")
        return Group(_header, _body)

    def format_body(self, spec: FormatSpec, /) -> str:
        return _format.explain_body(self, spec)

    @classmethod
    def table(cls, *items: Self) -> dict[T, Self]:
        """Build an origin -> ExplainedTuple mapping, rejecting duplicate keys."""
        out: dict[T, Self] = {}
        for item in items:
            if item.origin in out:
                raise ValueError(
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
        raise KeyError(flag)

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
            raise KeyError(member)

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
