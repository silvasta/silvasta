"""
Render the Output with Lazy Loaded external Libraries

- rich.(Console.)print: direct feedback inside active terminal session
- run_loguru: when it needs to be retained for longer than just one window

                           DependencyLevel.sstcore.port.link[0.4.1]
"""

__all__: list[str] = [
    "run_loguru",
    "run_rich",
    "NoopPrinter",
    "NOOP_PRINTER",
    "load_printer",
    "ensure_loguru_sink",
]


from functools import lru_cache
from pathlib import Path
from typing import Any, Unpack
from weakref import WeakSet

from .._types import _RichView
from ..primitives import Args, Kwargs, Params
from ._data import Doc, LinkRegistry
from ._define import PortPrinter, RenderTheme, SortedDocs

_LOGURU_READY: bool = False


def ensure_loguru_sink(*, active: bool) -> None:
    if not active:
        return
    global _LOGURU_READY
    if _LOGURU_READY:
        return
    from loguru import logger

    logger.remove()
    logger.add(sink=Path.cwd() / "tap.log", level="DEBUG")
    _LOGURU_READY = True


def run_loguru(*args: Any, sender: str = "", **kwargs: Any) -> None:
    from loguru import logger

    message = f"{f'{Args(args):bv}'} ({f'{Kwargs(kwargs):bv}'})"
    print(f"{message}=")
    logger.opt(depth=3).debug(f"{f'[{sender}] ' if sender else ''}{message}")


def run_rich(sender: Any = None, /, *args: Any, **kwargs: Any) -> None:
    from rich import print as rprint
    from rich.markup import escape

    match sender:
        case None:
            _sender = "..."
        case _RichView():
            _sender = sender._run_rich__()
        case _:
            _sender = escape(str(sender))

    prefix: str = f"[bold cyan]{_sender}[/] [dim]│[/]" if _sender else ""
    try:
        rprint(f"[dim]⚡[/]{prefix}", *args, **kwargs)
    except Exception:
        print(f"⚡{sender} │", *args, **kwargs)


class NoopPrinter:
    """Zero-cost printer sink when rendering is disabled."""

    def __call__(self, *args, **kwargs): ...
    def line(self, *args, **kwargs): ...
    def panel(self, *args, **kwargs): ...
    def table(self, *args, **kwargs): ...
    def show_sort_result(self, *args, **kwargs): ...
    def overview(self, *args, **kwargs): ...


NOOP_PRINTER: PortPrinter = NoopPrinter()


@lru_cache(maxsize=2)
def load_printer(use_printer: bool = True) -> PortPrinter:
    """Prepare Empty- or PortPrinter"""

    if not use_printer:
        return NOOP_PRINTER

    from rich.console import Console
    from rich.errors import NotRenderableError
    from rich.panel import Panel
    from rich.table import Table

    def _rich_panel(
        *content: Any, title: Any = None, color: str = "cyan"
    ) -> Panel:
        body: str = (
            "\n".join(_format_cell(c) for c in content)
            if content
            else "[dim]Empty[/]"
        )
        panel = Panel(
            renderable=body,
            title=f"[bold white]{title}[/]" if title else None,
            title_align="right",
            border_style=color,
        )
        return panel

    def _rich_table(
        target: dict,
        /,
        show_key_type: bool = False,
        # TODO: DictTableType(NamedTuple) (bool,bool) or bool
        show_value_type: bool = False,
        color: str = "green",
    ) -> Table:
        """Render colorful Debug Dict, optional with Key or Value Type"""

        table = Table(style=color)

        table.add_column("Key", justify="left", style="green")
        if show_key_type:
            table.add_column("Type Key", justify="center", style="magenta")

        table.add_column("Value", style="blue", justify="left")
        if show_value_type:
            table.add_column("Type Value", style="magenta")

        for key, value in target.items():
            row: list[str] = [
                str(key),
                *([type(key).__name__] if show_key_type else []),
                str(value),
                *([type(value).__name__] if show_value_type else []),
            ]
            table.add_row(*row)
        return table

    def _format_cell(val: Any) -> str:
        """Format types, WeakSets, and Docs cleanly for Rich panels and tables."""
        if isinstance(val, type):
            return val.__name__
        if isinstance(val, WeakSet):
            return ", ".join(c.__name__ for c in val) or "∅"
        if isinstance(val, Doc):
            attr_suffix: str = f".{val.attr}" if val.attr else ""
            return f"[bold]{val.source.__name__}{attr_suffix}[/]: {val.text!r}"
        return str(val)

    def _show_sort_result(
        self,
        docs: SortedDocs,
        level=2,
        stat="cyan",
        fail="orange_red1",
        port="purple",
        plug="green",
    ):
        if level < 1:
            return

        if not docs:
            self.panel("Nothing to print...", color="blue")
            return

        self.panel(f"[{stat}]Statistics[/] {docs!r}", title=docs, color=stat)

        if level < 2:
            return

        self.panel(f"[{fail}]Failed[/]", color=fail, title=repr(docs))
        self.panel(*docs.fail, color=fail, title=f"[{fail}]Fails[/]")

        if level < 3:
            return

        self.panel(f"[{port}]PortDocs[/]", color=port, title=repr(docs))
        self.panel(*docs.port, color=port, title=f"[{port}]Protocol[/]")

        self.panel(f"[{plug}]PlugDocs[/]", color=plug, title=repr(docs))
        self.panel(*docs.plug, color=plug, title=f"[{plug}]Implementation[/]")

    class MiniPrinter:
        console = Console()

        def __call__(self, *args, **kwargs):
            try:
                self.console.print(*args, **kwargs)
            except NotRenderableError as error:
                param: Params = Params.absorb(*args, **kwargs)
                self.panel(f"{param}", title=f"{error}", color="red")

        def line(self, *target, color: str = "yellow"):
            self("\n".join(str(i) for i in target), style=color)

        def panel(self, *content: Any, title: Any = None, color: str = "cyan"):
            self(_rich_panel(*content, title, color))

        def table(
            self,
            target: dict,
            /,
            show_key_type: bool = False,
            show_value_type: bool = False,
            color: str = "green",
        ) -> None:
            """Render colorful Debug Dict, optional with Key or Value Type"""
            self(_rich_table(target, show_key_type, show_value_type, color))

        def show_sort_result(
            self, docs: SortedDocs, level=2, **tkw: Unpack[RenderTheme]
        ):
            _show_sort_result(self, docs, level, tkw)

        def overview(self, portlink: Any, registry: LinkRegistry, /):
            self.panel(f"{portlink}::{registry}")
            self.table(dict(registry._by_port))
            self.table(dict(registry._by_plug))

    return MiniPrinter()
