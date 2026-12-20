"""
Preset for fire.Fire

---
"""

__all__: list[str] = [
    "Inferno",
    "prepare_task",
    "Ember",
    "FireSpec",
    "FireDTO",
    "FireGate",
    "FireTag",
    "FireTypes",
]

from ._data import FireDTO, FireGate, FireSpec, FireTag, FireTypes
from ._ember import Ember
from ._engine import Inferno

if __name__ == "__main__":
    from typing import Unpack

    from ....util.print import printer

    def main():
        Ember(
            task1,
            task2,
        ).fire()

    def task1(arg1, kwarg1: str = "hello"):
        """Show Positional and Keyword Params"""
        printer.line("Task-1: Show Params", f"{arg1}", f"{kwarg1=}")

    def task2(**tkw: Unpack[FireTypes.CliInput]):
        """Show the rendered TypedDict Signature"""
        printer.title("Task-2: Show TypedKwargs")
        printer.table.map(tkw)

    main()
