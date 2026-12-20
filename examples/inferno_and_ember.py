"""
Preset for fire.Fire

---
"""

from typing import Unpack

from sstcore import printer
from sstcore.console.cli import Ember, FireTypes, Inferno

MODE = 2


def main():
    """Launch the assembled app"""
    printer.title(f"Start of {MODE=}")
    match MODE:
        case 1:
            _assemble()
        case 2:
            _construct()


def _construct():
    class Flame(Ember):
        @Inferno.command
        def task4(self):
            """Empty Function"""
            printer.title("Task-4")

        @Inferno.command
        def task5(self):
            """Empty Function"""
            printer.title("Task-5")

        def task6(self):
            """Empty Function"""
            printer.title("Task-6")

        @Inferno.command
        def task7(self):
            """Empty Function"""
            printer.title("Task-7")

        @Inferno.ignore
        def task8(self):
            """Empty Function"""
            printer.title("Task-8")

    Flame.fire()


def _assemble():
    Ember(
        task1,
        task2,
        task3,
        task4,
        task5,
        task6,
        task7,
        task8,
    ).fire()


def task1(arg1, kwarg1: str = "hello"):
    """Show Positional and Keyword Params"""
    printer.line("Task-1: Show Params", f"{arg1}", f"{kwarg1=}")


def task2(**tkw: Unpack[FireTypes.CliInput]):
    """Show the rendered TypedDict Signature"""
    printer.title("Task-2: Show TypedKwargs", color="purple")
    printer.table.map(tkw)


def task3(arg: str, **tkw: Unpack[FireTypes.CliInput]):
    """Show Arg and Kwargs"""
    printer.success(f"Task-3: Show {arg=}")
    printer.table.map(tkw)


def task4():
    """Empty Function"""
    printer.title("Task-4")


def task5():
    """Empty Function"""
    printer.title("Task-5")


def task6():
    """Empty Function"""
    printer.title("Task-6")


def task7():
    """Empty Function"""
    printer.title("Task-7")


def task8():
    """Empty Function"""
    printer.title("Task-8")


if __name__ == "__main__":
    main()
