"""
Define a Skeleton to quickly launch Fire

- fire.Fire with Defaults and Selector

"""

__all__: list[str] = [
    "FireCLI",
]


import sys
from collections.abc import Callable
from typing import Self, TypedDict, Unpack

import fire

from sstcore import printer
from sstcore.brick import reflect
from sstcore.brick.color.box import Colors
from sstcore.console.select import selector

_c: Colors = Colors()


def main() -> None:
    """Assemble the Selection and Execute the Mini-App"""
    FireCLI.boot(
        task1,
        task2,
        # ...
    )


def task1(**kwargs):
    print("task1")
    print(kwargs)


def task2(arg1, kwarg1: str = "hello"):
    print("task2")
    print(arg1, kwarg1)


class Input(TypedDict):
    safe: bool


class FireCLI:
    """Assemble different Functions to Mini-App with Presets"""

    RESERVED: frozenset[str] = frozenset({"pick", "all", "safe", "boot"})

    type Task = Callable[..., None]  # FIX:

    def __init__(self, *tasks: Task):
        """Prepare all Tasks"""
        # AI_QUESTION: how to assign the tasks as methods here dynamically?
        printer.title(f"{_c.a('Launching')} {self}")
        self._tasks: list[self.Task] = list(tasks)

        # REMOVE: test prints
        print(f"STR_ {self!s}")
        print(f"REPR {self!r}")

    def task3(self, arg1: str, kwarg2: str = "bye", **tkw: Unpack[Input]):
        """Show behaviour when defined on class body"""
        print("task2")
        print(arg1, f"{tkw.get('safe')}", kwarg2)

    def pick(self) -> None:
        """Select Examples to run in TUI"""
        for task in selector.multi_linear(self._tasks):
            task()

    def all(self) -> None:  # TODO: filter duplicates?
        """Run all Examples"""
        for task in self._tasks:
            task()

    def safe(self) -> None:
        # TODO: make this TypedDict param for all functions?
        # class FireInput(TypedDict):
        #     safe:bool
        # **tkw:Unpack[FireInput]
        # AI_QUESTION: would this work with the CLI?
        """Run all Examples in Safe Environment"""
        for task in self._tasks:
            try:
                task()
            except Exception as error:  # CHECK: overwritable handler?
                topic: str = reflect.funcname(task)
                printer.dip.red("Fail", f"{error!r}", topic=topic)

    def __str__(self):
        """Just the ClsName"""
        return type(self).__name__

    def __repr__(self):
        """ClsName and all (injected) tasks"""
        tasks: str = "\n".join(
            f"    {self._format(task)}" for task in self._tasks
        )
        return f"{self}[{f'\n{tasks}\n' if tasks else '...'}]"

    @staticmethod
    def _format(task: Callable) -> str:
        funcname: str = reflect.objname(task)
        doc: str = reflect.attr.doc(task)
        return f"{funcname} - {doc}" if doc else funcname
        # TASK: send this down to ListSelector, colorized?

    @classmethod
    def boot(cls, *tasks: Task) -> None:
        # FIX: shows up in --help menu
        # - using _boot? somehow strange with _private_method
        # - using @property? instanciate with __init__, then: FireCLI(...).fire
        """Load Tasks and Launch Mini-App - pick for empty"""
        app: Self = cls(*tasks)
        fire.Fire(app) if len(sys.argv) != 1 else app.pick()

    def _register(self, injected: tuple[Task, ...]) -> list[Task]:
        """Collect subclass methods + injected callables into ONE list."""
        tasks: dict[str, self.Task] = {}
        for cls in reversed(type(self).__mro__):
            for name, member in vars(cls).items():
                if (
                    name.startswith("_")
                    or name in self.RESERVED
                    or not callable(member)
                ):
                    continue
                tasks[name] = member.__get__(self, cls)  # bound method
        for task in injected:
            name: str = reflect.objname(task)
            if name.startswith("_"):
                raise ValueError(f"task name must be public for fire: {name!r}")
            if name in tasks:
                raise ValueError(f"duplicate task name: {name!r}")
            setattr(self, name, task)  # fire now sees it as a command
            tasks[name] = task
        return list(tasks.values())


if __name__ == "__main__":
    main()
