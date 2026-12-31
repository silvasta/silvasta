"""
ExplainedTuple

Info: after splitting this to _catalog and _mixins again everything assembled here
- no benefit of centralized ExplainedBase or ExplainedMixin
- so far once used for derivation, full features here are needed/desired for that
-> just derive like: ExplainedTest(ExplainedTuple):... and fine

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:4]
"""

__all__: list[str] = [
    "ExplainedTuple",
]

import typing as _typing
from collections.abc import Iterable as _Iterable
from typing import Any as _Any
from typing import Self as _Self

from ...zero import _T
from .. import format as _format
from ..mount._field import UnitField as _UnitField
from . import _zero
from ._base import TupleBase as _TupleBase
from .catalog import ExplainedData as _Explained


class ExplainedTuple[T: _Any = _Any](_Explained[T], _TupleBase):
    """Hold explanation data and formatting rules for an origin object or Enum/IntFlag."""

    __slots__ = ()

    format_gate: _typing.ClassVar[_format.FormatGate] = _format.EXPLAIN_GATE
    icon = _UnitField[str]("ⓘ")
    sep = _UnitField[str](" — ")

    def __call__(self, *, brief: bool = False) -> str:
        """Render human-readable explanation (brief title or multiline full)."""
        return self.__format__("t" if brief or not self.detail else "vn")

    def __rich__(self) -> _Any:
        from rich.console import Group
        from rich.panel import Panel

        return Group(Panel(f"{self:t}"), Panel(f"{self:vn}"))

    def format_body(self, spec: _format.FormatSpec, /) -> str:
        return _format.format_explain_body(self, spec)

    @classmethod
    def table(cls, *items: _Self) -> dict[T, _Self]:
        """Build an origin -> ExplainedTuple mapping, rejecting duplicate keys."""
        out: dict[T, _Self] = {}
        for item in items:
            if item.origin in out:
                raise _zero.TupleValueError.duplicated(item.origin)
            out[item.origin] = item
        return out

    @classmethod
    def resolve(cls, flag: T) -> ExplainedTuple[T]:
        # TODO: explain, and write ErrorMsg
        explain: _Any = getattr(flag, "explain", None)
        if isinstance(explain, cls):
            return explain
        for attr in vars(type(flag)).values():
            if type(attr).__name__ == "EnumField":
                val: _Any = getattr(flag, attr.public_name, None)
                if isinstance(val, cls):
                    return val
        raise _zero.TupleKeyError.missing(flag)

    @classmethod
    def combine(
        cls,
        member: T,
        table: _T.Map[T, ExplainedTuple[T]] | None = None,
    ) -> _Self:
        """
        Synthesize a composite ExplainedTuple for a combined Flag/IntFlag member

        - Work both as a 1-arg LazyMap fallback and as a 2-arg explicit combiner

        """
        flags: tuple[T, ...] = (
            tuple(member) if isinstance(member, _Iterable) else ()
        )
        if not flags or (len(flags) == 1 and flags[0] == member):
            raise _zero.TupleKeyError(member)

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
    pass
    # # NOTE: serialize worked for json1 and json(2?) currently named _json.py
    #
    # from pathlib import Path
    #
    # from rich import print
    #
    # tup = ExplainedTuple(
    #     5,
    #     "The Field for Tuples",
    #     "\n".join("bla,..." * 5),
    # )
    # print(tup)
    # reveal_type(tup.json)
    # reveal_type(type(tup).json)
    #
    # # type(tup).json.write(Path.cwd() / "tup.json", tup)
    # data = type(tup).json.read(Path.cwd() / "tup.json")
    # print(data)
    # for d in data:
    #     print(d)
