"""
GetNames - provide names for testing

-
"""

import itertools
from collections.abc import Iterator, Sequence
from typing import ClassVar, Literal, Self


class GetNames:
    """Iterate over Names - Infinite Cyclic or one Finite repetition"""

    DEFAULTS: ClassVar[list[str]] = [
        "Alice",
        "Bobby",
        "Chris",
        "Diana",
        "Erica",
        "Fritz",
        "Garry",
        "Helen",
        "Irene",
        "James",
        "Karen",
        "Leony",
        "Maria",
        "Nancy",
        "Osman",
        "Peter",
        "Quark",
        "Roger",
        "Silva",
        "Tiana",
        "Ultra",
        "Vance",
        "Wayne",
        "Xerox",
        "Yandi",
        "Zhora",
    ]
    type Modes = Literal["cyclic", "finite"]

    def __init__(
        self,
        names: Sequence[str] | None = None,
        mode: GetNames.Modes = "finite",
        fallback: str | None = None,
    ):
        self.names: list[str] = list(names) if names else self.DEFAULTS
        self.mode: self.Modes = mode
        self.fallback: str | None = fallback
        self._count: int = 0
        self._iterator: Iterator[str] = self._setup_stream()

    @classmethod
    def cyclic(cls, names: list[str] | None = None) -> Self:
        return cls(names, mode="cyclic")

    def _setup_stream(self) -> Iterator[str]:
        match self.mode:
            case "finite":
                return iter(self.names)
            case "cyclic":
                return itertools.cycle(self.names)

    @property
    def _count_view(self) -> str:
        lap, count = divmod(self._count - 1, len(self))
        pre = f"{f'{lap}][' if lap else ''}{count + 1}" if self._count else "0"
        return f"{pre}/{len(self)}"

    @property
    def _rest_view(self) -> str:
        return f"[{-self.rest}]" if self.rest >= 0 else ""

    def __str__(self):
        name = f"Get{self.mode.capitalize()}Names"
        return f"{name}[{self._count_view}]{self._rest_view}"

    def __repr__(self):
        return f"{self}(mode={self.mode!r}, items={len(self.names)})"

    def __len__(self):
        return len(self.names)

    @property
    def rest(self) -> int:
        return len(self) - self._count

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> str:
        self._count += 1  # ignore fails on StopIteration
        return (
            next(self._iterator)
            if self.fallback is None
            else next(self._iterator, self.fallback)
        )

    def __call__(self) -> str:
        return self.__next__()

    def reset(self) -> None:
        self._count = 0
        self._iterator = self._setup_stream()

    def clone(self) -> Self:
        return type(self)(self.names, self.mode, self.fallback)


if __name__ == "__main__":
    from rich import print

    from .___script import boxed

    MAX = 10
    OVER = 4
    GetNames.DEFAULTS = GetNames.DEFAULTS[: MAX - OVER]

    with boxed(GetNames.cyclic()) as names:
        for _ in range(MAX):
            print(names, names())

    with boxed(GetNames(), "Over Exhaust") as names:
        for _ in range(MAX):
            print(names, names())

    with boxed(GetNames(), "Exactly Exhaust") as names:
        for name in names:
            print(names, name)

    with boxed(GetNames(fallback="EndOfNames"), safe=False) as names:
        for _ in range(MAX):
            print(names, names())
