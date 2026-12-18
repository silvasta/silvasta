"""
Preset for fire.Fire

---
"""

__all__: list[str] = [
    "Inferno",
    "Ember",
    "FireTypes",
    "FireDTO",
    "FireSpec",
]

from ._cls import Ember
from ._data import FireDTO, FireSpec, FireTypes
from ._meta import Inferno

if __name__ == "__main__":
    from typing import Unpack

    from ....util.print import printer

    def main():
        Ember.prepare(
            task1,
            task2,
            # ...
        ).fire()

    def task1(arg1, kwarg1: str = "hello"):
        printer.line("Task-1: Show Params", f"{arg1}", f"{kwarg1=}")

    def task2(**tkw: Unpack[FireTypes.Input]):
        """Show the rendered TypedDict Signature"""
        printer.title("Task-2: Show TypedKwargs")
        printer.table.map(tkw)

    main()
