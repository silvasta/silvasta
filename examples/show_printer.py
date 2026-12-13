"""
Demonstrate Printer Methods

...
"""  # TODO: explain here, or in PrinterTests.__doc__?

import sys
from collections.abc import Callable
from typing import Any

import fire

from sstcore import printer
from sstcore.brick import reflect
from sstcore.brick.color.box import Colors
from sstcore.console.select import selector

c: Colors = Colors()

type Task = Callable[[], None]


def main() -> None:
    """Assemble the Selection and Execute the Mini-App"""
    app = PrinterTests(
        _show_project_info,
        _dip_example,
        # show_tree_graph,
        _show_headers,
        # show_colors,
        _experiment_t_string,
    )
    fire.Fire(app) if len(sys.argv) != 1 else app.pick()


class PrinterTests:
    """Assemble Printer Demonstrations for Mini-App"""

    def __init__(self, *tasks: Task):
        """Prepare all Tasks"""
        printer.title(f"Launching {type(self).__name__}")
        self._tasks: list[Task] = list(tasks)

    def all(self) -> None:
        """Run all Examples"""
        for task in self._tasks:
            task()

    def pick(self) -> None:
        """Select Examples to run in TUI"""
        for task in selector.multi_linear(self._tasks):
            task()

    def safe(self) -> None:
        """Run all Examples with in Safe Environment"""
        for task in self._tasks:
            try:
                task()
            except Exception as error:
                topic: str = reflect.funcname(task)
                printer.dip.red("Fail", f"{error!r}", topic=topic)

    def info(self) -> None:
        """Show ProjectInfo via str, repr, and Rich rendering"""
        _show_project_info()

    def dip(self) -> None:
        """Show 'dipped' Status Lines"""
        _dip_example()

    def headers(self, text: str = "Selected Models") -> None:
        """Show header and status presets"""
        _show_headers(text)

    def tstring(self) -> None:
        """EXPERIMENTAL: future t-string rendering"""
        _experiment_t_string()


def _show_project_info() -> None:
    printer.title("Start of ProjectInformation")
    printer(f"{printer.info!s}")
    printer(f"{printer.info!r}")
    printer.show_info()


def _dip_example() -> None:
    printer.title("Start of Dip")
    # printer.dip("Sachmis", "sent as the Eye", color="azure") # FIX: why does this fail?
    printer.dip.azure("Sachmis", "sent as the Eye")
    printer.dip.green("Completed", "everything cleared")
    printer.dip.yellow("Thunder", "is coming")
    printer.dip.red("Fire", "Moving Forward")


# LATER:
# TODO: def show_tree_graph():
#     printer.title("Print the SimpleTree", title="SimpleTree")
#     printer.tree_graph(example_trees)
#     printer.tree_graph(example_trees.big_tree())


def _show_headers(text="Selected Models") -> None:
    printer.title("Start of Headers")
    printer.title(text)
    printer.success(text)
    printer.danger(text)
    printer.warn(text)


# LATER:
# TODO: def show_colors() -> None:
#     colors: list[Callable[[Any], None]] = [
#         printer.blue,
#         printer.red,
#         printer.green,
#         printer.cyan,
#         printer.magenta,
#         printer.yellow,
#         printer.black,
#         printer.white,
#     ]
#     for color_print in colors:
#         printer(f"{color_print.__name__.capitalize():>7}", end=" ")
#         color_print("This is so Colorful")


# LATER:
def _experiment_t_string() -> None:
    name = "Alice"
    tmpl = t"Hello {name}!"

    # IDEA: use something like this to "de-"colorize strings that do go log

    for s, v in zip(tmpl.strings, tmpl.values, strict=False):
        print(s)
        print(v)
        s + str(v)

    items: zip[tuple[str, Any]] = zip(tmpl.strings, tmpl.values, strict=False)
    result: str = "".join(s + str(v) for s, v in items) + tmpl.strings[-1]

    printer(result)


if __name__ == "__main__":
    main()
