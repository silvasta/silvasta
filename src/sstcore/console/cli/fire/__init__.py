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

    # AI_FOCUS: this is the main idea
    # - simply adding functions that then get added to the existing methods on the class
    # - undesired public methods should be tracked to ignore them (maybe some field or __getattr__ trick)
    # - Ember is intended as well to be derived and filled with new class body methods
    def main():
        Ember(
            task1,
            task2,
            # ...
        ).fire()

    def task1(arg1, kwarg1: str = "hello"):
        printer.line("Task-1: Show Params", f"{arg1}", f"{kwarg1=}")

    def task2(**tkw: Unpack[FireTypes.CliInput]):
        # AI: sidetask, unwrapping TypedDicts such that the CLI can read them
        """Show the rendered TypedDict Signature"""
        printer.title("Task-2: Show TypedKwargs")
        printer.table.map(tkw)

    main()
