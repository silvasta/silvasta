"""
...

---
"""

__all__: list[str] = [
    "Ember",
]

from collections.abc import Callable, Iterator
from typing import Any, Unpack

from ....brick import reflect
from ....console.select import selector
from ....util.print import printer
from ._data import FireDTO
from ._data import FireTypes as _FT  # noqa:N814
from ._meta import Inferno


def todo(target, **tkw: Unpack[_FT.Input]):  # NEXT:
    reflect.typehint.iter(target)


class Ember(metaclass=Inferno):
    """Assemble the Selection and Execute the Mini-App"""

    def __init__(self, safe: bool | None = None) -> None:
        # TASK: handle default init, accept ClassKwarg(TypedDict)
        """Prepare all Tasks"""
        printer.dip("Launching", f"{self}", f"{safe=}")

    #  LINE: -- cli methods -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def pick(self) -> None:
        """Select Examples to run in TUI"""
        for task in selector.multi_linear(self, formatter=lambda t: t.label):
            self.run(task)

    def all(self) -> None:
        """Run all Examples"""
        for task in self:
            self.run(task)

    def safe(self) -> None:
        """Run all Examples in Safe Environment"""
        type(self).spec.safe = True  # AI: no per-instance/cls state desired!
        self.all()

    #  LINE: -- helper -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @Inferno.ignore  # ty:ignore FIX:
    def run(self, *tasks: Callable) -> None:
        """Execute all given Functions"""
        for task in tasks:
            self.execute(task)

    @Inferno.ignore  # ty:ignore FIX:
    def execute(self, task: Callable) -> None:
        """Execute one Function with or without Catch"""
        topic: str = reflect.funcname(task, default="Current Task")
        try:
            result: Any = task()  # WARN: args, bind?
            printer.dip.green("Success!", f"{result!r}", topic=topic)
        except Exception as error:
            if not type(self).spec.safe:
                raise
            printer.dip.red("Fail", f"{error!r}", topic=topic)

    #  LINE: -- dunders -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __len__(self) -> int:
        """How many Cls Task are runnable?"""
        return sum(1 for task in type(self) if task.is_runnable)

    def __iter__(self) -> Iterator[FireDTO]:
        # CHECK: what about task.is_NOT_runnable??
        """Provide all runnable FireDTOs"""
        for task in type(self):
            if task.is_runnable:
                yield task

    def __str__(self):
        return f"{type(self).__name__}[{len(self)}/{len(type(self))}]"

    def __repr__(self):  # LATER: port.primitive._format: some __format__
        tasks: str = "\n".join(f"{' ' * 4}{task}" for task in self)
        return f"{self}[{f'\n{tasks}\n' or '...'}]"
