"""
...

---
"""

__all__: list[str] = [
    "Ember",
]

from collections.abc import Callable, Iterator
from typing import Any
from typing import Unpack as _U  # noqa:N814

from ....brick import reflect
from ....console.select import selector
from ....port._types import Types as _T  # noqa:N814
from ....port.link import portlink
from ....util.print import printer
from ._data import FireDTO
from ._data import FireTypes as _FT  # noqa:N814
from ._engine import Inferno


@portlink.tap.trace(methods=("pick", "run", "execute"))
class Ember(metaclass=Inferno):
    """Assemble the Selection and Execute the Mini-App"""

    def __init__(self, **tkw: _U[_FT.CliInput]):
        """Prepare all Tasks"""
        safe: bool = tkw.get("safe", type(self).spec.safe)
        self._safe: bool = safe
        printer.dip.yellow("Launching", f"{self}", f"{safe=}")

        portlink.tap("--- ember.Ember.__init__")
        portlink.tap(f"{type(self).tasks=}")
        portlink.tap(f"{type(self).ignore=}")
        portlink.tap(f"{type(self).command=}")

    def __str__(self) -> str:
        return f"{type(self).__name__}[{len(self)}/{len(type(self))}]"

    def __repr__(self):  # LATER: port.primitives._format: __format__
        tasks: str = "\n".join(f"{' ' * 4}{task}" for task in self)
        return f"{self}[{f'\n{tasks}\n' if tasks else '...'}]"

    def __dir__(self) -> list[str]:
        """Show Values for CLI Menu"""
        return sorted(type(self)._visible_names())

    def __len__(self) -> int:
        """How many Cls Tasks are runnable?"""
        return sum(1 for task in type(self) if task.is_runnable)

    def __iter__(self) -> Iterator[FireDTO]:
        """Provide all runnable FireDTOs"""
        for task in type(self):
            if task.is_runnable:
                yield task

    @Inferno.command
    def pick(self) -> None:
        """Select Examples to run in TUI"""
        for task in selector.multi_linear(self, formatter=lambda t: t.label()):
            self.run(task)

    @Inferno.command
    def all(self) -> None:
        """Run all Examples"""
        for task in self:
            self.run(task)

    @Inferno.command
    def safe(self) -> None:
        """Run all Examples in Safe Environment"""
        self._safe = True  # CHECK: type(self).spec.safe = True
        self.all()

    @Inferno.ignore
    def run(self, *tasks: FireDTO | Callable[..., Any]) -> None:
        """Execute all given Functions"""
        for task in tasks:
            self.execute(task)

    @Inferno.ignore
    def execute(self, task: FireDTO | _T.Call) -> None:
        """Execute one Function with or without Catch"""
        printer.dip.purple("Launching", f"{self}", f"{task=}")
        topic: str = (
            task.name
            if isinstance(task, FireDTO)
            else reflect.funcname(task, default="Current Task")
        )
        try:
            result: Any = (
                task.invoke(self) if isinstance(task, FireDTO) else task()
            )
            printer.dip.green("Success!", f"{result!r}", topic=topic)
        except Exception as error:
            if not self._safe:
                raise
            printer.dip.red("Fail", f"{error!r}", topic=topic)
